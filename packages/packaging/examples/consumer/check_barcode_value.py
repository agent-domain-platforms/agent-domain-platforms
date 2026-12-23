# SPDX-License-Identifier: Apache-2.0
"""Distinguish an approved, wrong, and unreadable EAN-13 on otherwise identical labels."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(output):
    fixture = Path(__file__).resolve().parent
    originals = {p: p.read_bytes() for p in (fixture / "input-label.svg", fixture / "approval.json")}
    encoder = runpy.run_path(str(fixture / "regenerate_input.py"))["barcode_path"]
    output = output.resolve()
    output.mkdir(exist_ok=False)
    approval = output / "approval.json"
    approval.write_bytes(originals[fixture / "approval.json"])
    approval_hash = sha256(approval.read_bytes()).hexdigest()
    spec = json.loads(approval.read_bytes())
    expected = spec["barcode"]["expected"]
    wrong = "2345678901241"

    def call(state, *args, reject=None):
        process = subprocess.run([sys.executable, "-B", "-m", "agent_domain_packaging", "--state", str(state), *args],
                                 capture_output=True, encoding="utf-8", timeout=60)
        response = json.loads(process.stdout)
        if reject:
            require(process.returncode == 2 and response.get("ok") is False and response["error"]["code"] == reject,
                    f"Expected {reject}: {response}")
            return response["error"]
        require(process.returncode == 0 and response.get("ok") is True, f"Command failed: {response}")
        return response["result"]

    results, digests = {}, {}
    control = None
    for name, number, verdict, issue_code in (
        ("approved", expected, "pass", None),
        ("wrong_value", wrong, "fail", "BARCODE_MISMATCH"),
        ("unreadable", None, "unknown", "BARCODE_UNREADABLE"),
    ):
        state = output / f"state-{name}"
        source = output / f"{name}.svg"
        label = ET.fromstring(originals[fixture / "input-label.svg"])
        nodes = {node.get("id"): node for node in label.iter()}
        nodes["product"].text = spec["copy"][0]["expected"]
        nodes["product"].set("font-size", "4.4")
        # The unreadable control occupies the same envelope and keeps the approved caption.
        bars = encoder(number) if number is not None else "M36.25 55 L83.75 55 L83.75 79.5 L36.25 79.5 Z"
        nodes["barcode_bars"].set("d", bars)
        nodes["barcode_hri"].text = number or expected
        source.write_bytes(ET.tostring(label, encoding="utf-8", xml_declaration=True))
        digests[source] = sha256(source.read_bytes()).hexdigest()
        job = call(state, "init", "--svg", str(source), "--spec", str(approval), "--operation-id", "import")
        revision = job["revision"]
        artifact = call(state, "export", "--revision", revision, "--operation-id", "export")
        pdf = Path(artifact["path"])
        digests[pdf] = sha256(pdf.read_bytes()).hexdigest()
        require(pdf.is_relative_to(state) and digests[pdf] == artifact["artifact_sha256"], "PDF digest disagreement")
        validate_args = ("validate", "--revision", revision, "--artifact", artifact["artifact"])
        report = call(state, *validate_args, "--operation-id", "validate")
        require(report["status"] == verdict and report["spec_sha256"] == job["spec_sha256"], f"Unexpected verdict: {report['issues']}")
        require(call(state, *validate_args, "--operation-id", "validate") == report, "Validation receipt changed on replay")
        decoded = [b for b in report["pdf"]["observations"]["barcode_decoding"]["decoded"] if b["valid"]]
        require([b["text"] for b in decoded] == ([] if number is None else [number]), "Unexpected rendered decode")
        issues = report["issues"]
        require([(i["code"], i["origin"]) for i in issues] == ([] if issue_code is None else [(issue_code, "pdf")]),
                f"Unexpected issue: {issues}")
        before = call(state, "status")
        commit = ("commit", "--revision", revision, "--validation", report["validation"], "--operation-id", "confirm")
        if issue_code is None:
            require(call(state, *commit)["confirmation"] == "validated", "Approved control was not confirmed")
            control = (state, revision, digests[pdf])
        else:
            error = call(state, *commit, reject="VALIDATION_FAILED")
            require(call(state, *commit, reject="VALIDATION_FAILED") == error and call(state, "status") == before,
                    "Rejected confirmation changed the state")
        if name == "wrong_value":
            issue = issues[0]
            require((issue["expected"], issue["observed"]) == (expected, wrong), "Mismatch lost either value")
            normal_bounds = results["approved"]["decoded"][0]["bbox_mm"]
            pixel_mm = 25.4 / spec["render_dpi"]
            require(all(abs(a - b) <= pixel_mm for a, b in zip(normal_bounds, decoded[0]["bbox_mm"], strict=True)),
                    "Barcode detector positions differ by more than one pixel")
        results[name] = {"status": verdict, "decoded": decoded, "issues": issues, "pdf": pdf.relative_to(output).as_posix(),
                         "pdf_sha256": digests[pdf], "spec_sha256": report["spec_sha256"], "validation_replay_equal": True,
                         "confirmation": "validated" if issue_code is None else "VALIDATION_FAILED"}

    state, revision, pdf_hash = control
    require(call(state, "status")["committed_revision"] == revision and results["approved"]["pdf_sha256"] == pdf_hash,
            "The approved revision changed")
    require(len({row["spec_sha256"] for row in results.values()}) == 1 and sha256(approval.read_bytes()).hexdigest() == approval_hash,
            "The approval changed between cases")
    require(all(sha256(p.read_bytes()).hexdigest() == digest for p, digest in digests.items()), "A synthetic SVG or exported PDF changed")
    require(all(p.read_bytes() == data for p, data in originals.items()), "The original fixture was changed")
    result = {"approved_ean13": expected, "approval_file_sha256": approval_hash,
              "barcode_region_mm": spec["barcode"]["region_mm"], "dpi": spec["render_dpi"], "cases": results,
              "inputs_and_confirmed_pdf_preserved": True}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New output directory for the three synthetic label jobs")
    print(json.dumps(run(parser.parse_args().out)))
