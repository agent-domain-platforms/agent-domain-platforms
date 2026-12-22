# SPDX-License-Identifier: Apache-2.0
"""Demonstrate a passing font-size floor and a missing glyph on synthetic label PDFs."""

import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from agent_domain_packaging.profile import validate_pair


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(output):
    fixture = Path(__file__).resolve().parent
    source = fixture / "input-label.svg"
    approval = fixture / "approval.json"
    originals = {path: path.read_bytes() for path in (source, approval)}
    output = output.resolve()
    output.mkdir(exist_ok=False)
    state = output / "state"

    def call(*args, reject=None):
        process = subprocess.run([sys.executable, "-B", "-m", "agent_domain_packaging", "--state", str(state), *args],
                                 check=False, capture_output=True, encoding="utf-8", timeout=60)
        response = json.loads(process.stdout)
        if reject is not None:
            require(process.returncode == 2 and response.get("ok") is False and response["error"]["code"] == reject,
                    f"Expected {reject}: {response}")
            return response["error"]
        require(process.returncode == 0 and response.get("ok") is True, f"Command failed: {response}")
        return response["result"]

    def proof(revision, name):
        export = call("export", "--revision", revision, "--operation-id", f"export-{name}")
        validation = call("validate", "--revision", revision, "--artifact", export["artifact"],
                          "--operation-id", f"validate-{name}")
        pdf = Path(export["path"])
        require(pdf.is_relative_to(state) and sha256(pdf.read_bytes()).hexdigest() == validation["artifact_sha256"],
                "Exported PDF does not match the validation")
        return pdf, validation

    spec = json.loads(originals[approval])
    field = next(x for x in spec["copy"] if x["id"] == "product")
    field["min_font_size_mm"] = 4.25
    expected = field["expected"]
    missing = expected.replace("REFILL", "REILL")
    size = 4.4
    tree = ET.fromstring(originals[source])
    product = next(x for x in tree.iter() if x.get("id") == "product")
    product.text = expected
    product.set("font-size", str(size))
    label_svg = ET.tostring(tree, encoding="utf-8", xml_declaration=True)
    svg_path, spec_path = output / "approved.svg", output / "approval.json"
    svg_path.write_bytes(label_svg)
    spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    imported = call("init", "--svg", str(svg_path), "--spec", str(spec_path), "--operation-id", "import")
    good = imported["revision"]
    good_pdf, good_report = proof(good, "complete")
    require(good_report["status"] == "pass", "Complete 4.4 mm proof did not pass")
    call("commit", "--revision", good, "--validation", good_report["validation"], "--operation-id", "confirm-complete")
    good_hash = sha256(good_pdf.read_bytes()).hexdigest()

    input_errors = {}
    for name, text in (("non_ascii", "BOTANI\u010cAL HAND SOAP REFILL"), ("too_long", "A" * 1025)):
        error = call("patch", "--base-revision", good, "--field", "product", "--text", text,
                     "--operation-id", name, reject="INVALID_PATCH")
        require("1024 printable ASCII characters" in error["message"], "Missing copy admission guidance")
        input_errors[name] = error

    candidate = call("patch", "--base-revision", good, "--field", "product", "--text", missing,
                     "--operation-id", "omit-one-glyph")["revision"]
    bad_pdf, bad_report = proof(candidate, "missing-glyph")
    # This controlled pairing isolates the PDF error with the original good SVG and unchanged approval.
    # It calls the inspection core directly and cannot produce a state-bound validation receipt.
    isolated = validate_pair(label_svg, bad_pdf.read_bytes(), spec)
    for report in (bad_report, isolated):
        require(report["status"] == "fail" and any(
            issue["code"] == "COPY_MISMATCH" and issue["origin"] == "pdf" and issue["element_id"] == "product"
            and issue["expected"] == expected and issue["observed"] == missing for issue in report["issues"]),
            "Expected the PDF copy check to fail for the missing glyph")
    require(not isolated["svg"]["issues"], "The reference SVG must still match the approval")
    refusal = call("commit", "--revision", candidate, "--validation", bad_report["validation"],
                   "--operation-id", "try-confirm-missing", reject="VALIDATION_FAILED")
    job = call("status")
    require(job["committed_revision"] == good and job["current_candidate"] == candidate
            and good_hash == sha256(good_pdf.read_bytes()).hexdigest(), "Prior confirmed proof changed")
    require({path: path.read_bytes() for path in originals} == originals, "Source fixtures changed")

    def summarize(pdf, report, count):
        observations = report["pdf"]["observations"]
        row = next(x for x in observations["text"] if x["id"] == "product")
        glyphs = row["font_size_check"]
        require(glyphs["status"] == "pass" and glyphs["checked_glyph_count"] == count
                and isclose(glyphs["min_font_size_mm"], size, abs_tol=0.001), "Unexpected glyph size or count")
        decoded = [x for x in observations["barcode_decoding"]["decoded"] if x["valid"]]
        require(len(decoded) == 1 and decoded[0]["text"] == spec["barcode"]["expected"], "EAN-13 did not read as approved")
        return {"pdf": pdf.relative_to(output).as_posix(), "pdf_sha256": report["pdf_sha256"],
                "status": report["status"], "text": row["text"], "font_size_check": glyphs,
                "barcode": decoded[0], "issues": report["issues"]}

    complete = summarize(good_pdf, good_report, 23)
    omission = summarize(bad_pdf, isolated, 22)
    require(omission["barcode"] == complete["barcode"], "Barcode detector coordinates or value changed")
    result = {"approved_copy": expected, "approved_minimum_mm": field["min_font_size_mm"],
              "complete": complete, "pdf_only_omission": omission,
              "candidate_commit_rejected": refusal["code"], "confirmed_artifact_preserved": True,
              "rejected_source_inputs": input_errors}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the synthetic run")
    print(json.dumps(run(parser.parse_args().out)))
