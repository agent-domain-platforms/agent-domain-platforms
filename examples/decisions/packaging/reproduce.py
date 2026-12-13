# SPDX-License-Identifier: Apache-2.0
"""Exercise approved-copy fitting and preservation with an installed packaging CLI."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import pymupdf
from PIL import Image, ImageDraw


FLOOR_MM = 4.25
TRIAL_MM = 5.0
TOO_SMALL_MM = 4.0
ANCHOR_MM = [33, 28]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outside_product_sha(path, region):
    with pymupdf.open(path) as doc:
        require(len(doc) == 1, "Expected one PDF page")
        raster = doc[0].get_pixmap(dpi=300, colorspace=pymupdf.csRGB, alpha=False)
        with Image.frombytes("RGB", (raster.width, raster.height), raster.samples) as image:
            ImageDraw.Draw(image).rectangle(tuple(round(coord * 300 / 25.4) for coord in region), fill="white")
            return hashlib.sha256(image.tobytes()).hexdigest()


def workflow(repo, cli, out, trace):
    fixture = repo / "packages/packaging/examples/consumer"
    input_svg, original_spec = fixture / "input-label.svg", fixture / "approval.json"
    original_hashes = (sha(input_svg), sha(original_spec))
    spec = json.loads(original_spec.read_text(encoding="utf-8"))
    product = next(field for field in spec["copy"] if field["id"] == "product")
    # The existing synthetic work order explicitly requires this floor.
    product["min_font_size_mm"] = FLOOR_MM
    local_spec = out / "approval-with-font-floor.json"
    local_spec.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    check_pdf = runpy.run_path(str(repo / "integrations/pymupdf-zxing-label/check.py"))["check_pdf"]
    scratch = out / "tmp"
    scratch.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
               TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    env.pop("PYTHONPATH", None)

    def call(name, *parameters, error=None):
        argv = [str(cli)]
        if name != "describe":
            argv.extend(["--state", str(out / "state")])
        argv.extend([name, *map(str, parameters)])
        proc = subprocess.run(argv, cwd=out, env=env, shell=False, capture_output=True,
                              encoding="utf-8", timeout=120)
        trace.append({"argv": argv, "exit_code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr})
        reply = json.loads(proc.stdout)
        if error:
            require(proc.returncode == 2 and reply["ok"] is False and reply["error"]["code"] == error,
                    f"Expected {error} from {name}: {reply}")
            return reply["error"]
        require(proc.returncode == 0 and reply["ok"] is True, f"Unexpected {name} result: {reply}")
        return reply["result"]

    def export(revision, suffix):
        item = call("export", "--revision", revision, "--operation-id", f"pdf-{suffix}")
        pdf = Path(item["path"])
        require(pdf.is_file() and sha(pdf) == item["artifact_sha256"], "PDF hash mismatch")
        return item, pdf

    def validate(revision, artifact, suffix):
        check = call("validate", "--revision", revision, "--artifact", artifact["artifact"],
                     "--operation-id", f"check-{suffix}")
        require(check["revision"] == revision and check["artifact_sha256"] == artifact["artifact_sha256"],
                "Validation does not bind the exact revision and PDF")
        return check

    def patch(revision, suffix, *edit):
        result = call("patch", "--base-revision", revision, "--field", "product",
                      *edit, "--operation-id", suffix)
        require(result["changed_objects"] == ["product"], "Unexpected modified objects")
        return result["revision"]

    def glyph(check):
        return next(field for field in check["pdf"]["observations"]["text"] if field["id"] == "product")

    card = call("describe")
    require(card["version"] == "0.1.0a4", "Expected the Alpha 9 packaging build 0.1.0a4")
    root = call("init", "--svg", input_svg, "--spec", local_spec, "--operation-id", "import")["revision"]
    _, initial_pdf = export(root, "input")
    start = call("inspect", "--revision", root)
    start_field = next(field for field in start["objects"]["copy_fields"] if field["id"] == "product")
    require([start_field["x_mm"], start_field["y_mm"]] == ANCHOR_MM and start_field["font_size_mm"] == TRIAL_MM,
            "Unexpected fixture anchor or starting font size")

    unresized = patch(root, "approved-copy", "--text", product["expected"])
    long_art, _ = export(unresized, "long")
    overflow = validate(unresized, long_art, "long")
    require(overflow["status"] == "fail" and
            any((issue["code"], issue["element_id"], issue["origin"]) == ("TEXT_UNSAFE", "product", "pdf")
                for issue in overflow["issues"]), "Expected the unresized PDF glyph safety failure")

    undersized = patch(unresized, "test-below-floor", "--font-size-mm", TOO_SMALL_MM)
    small_art, _ = export(undersized, "small")
    below = validate(undersized, small_art, "small")
    require(below["status"] == "fail" and
            {issue["origin"] for issue in below["issues"] if issue["code"] == "FONT_TOO_SMALL"} == {"svg", "pdf"},
            "Expected the approved lower bound to fail for both SVG and PDF")

    repaired = patch(undersized, "fit-copy", "--font-size-mm", FLOOR_MM)
    final_art, final_pdf = export(repaired, "fit")
    resolved = validate(repaired, final_art, "fit")
    require(resolved["status"] == "pass", "Expected the repaired output to pass")
    end = call("inspect", "--revision", repaired)
    end_field = next(field for field in end["objects"]["copy_fields"] if field["id"] == "product")
    require([end_field["x_mm"], end_field["y_mm"]] == ANCHOR_MM, "The edited anchor moved")
    reading = check_pdf(final_pdf, spec)
    require(reading["text_fields"]["product"]["origin_mm"] == ANCHOR_MM and
            reading["text_fields"]["product"]["size_mm"] == FLOOR_MM, "Independent PDF anchor or size mismatch")
    pixel_hash = outside_product_sha(final_pdf, product["region_mm"])
    require(pixel_hash == outside_product_sha(initial_pdf, product["region_mm"]),
            "Pixels outside the product field changed")
    old_final_hash = sha(final_pdf)
    committed = call("commit", "--revision", repaired, "--validation", resolved["validation"], "--operation-id", "confirm")
    require(committed["committed_revision"] == repaired, "The repaired output did not become the confirmed revision")

    # Reproduce overflow after a known passing proof has actually been confirmed.
    regression = patch(repaired, "try-original-size-again", "--font-size-mm", TRIAL_MM)
    rejected_art, _ = export(regression, "regression")
    rejected = validate(regression, rejected_art, "regression")
    require(rejected["status"] == "fail" and any(issue["code"] == "TEXT_UNSAFE" for issue in rejected["issues"]),
            "Expected overflow after restoring the original size")
    denied = call("commit", "--revision", regression, "--validation", rejected["validation"], "--operation-id",
                  "reject-regression", error="VALIDATION_FAILED")
    preserved = call("status")
    require(preserved["committed_revision"] == repaired and preserved["current_candidate"] == regression
            and sha(final_pdf) == old_final_hash, "The previous confirmed revision or PDF changed")
    call("discard", "--revision", regression, "--operation-id", "discard-regression")
    final_state = call("status")
    require(final_state["committed_revision"] == repaired and final_state["current_candidate"] is None,
            "The previously confirmed state did not remain active")
    require((sha(input_svg), sha(original_spec)) == original_hashes, "Original task files changed")

    return {
        "task_id": "alpha9-packaging-example",
        "release": "v0.1.0-alpha.9",
        "package_version": card["version"],
        "profile": card["profile"]["id"],
        "task_source": "packages/packaging/examples/consumer",
        "copy": product["expected"],
        "page_mm": spec["canvas_mm"],
        "anchor_mm": ANCHOR_MM,
        "safe_bbox_mm": resolved["pdf"]["observations"]["safe_bbox_mm"],
        "original_size_trial": {"size_mm": TRIAL_MM, "validation": overflow["status"],
                                "issue": "TEXT_UNSAFE", "pdf_glyph_bbox_mm": glyph(overflow)["bbox_mm"]},
        "below_floor_trial": {"size_mm": TOO_SMALL_MM, "minimum_mm": FLOOR_MM, "issue": "FONT_TOO_SMALL",
                              "origins": ["svg", "pdf"], "validation": below["status"]},
        "accepted": {"size_mm": FLOOR_MM, "validation": resolved["status"],
                     "pdf_glyph_bbox_mm": glyph(resolved)["bbox_mm"],
                     "pdf_observed_em_size_mm": glyph(resolved)["font_size_check"]["min_font_size_mm"],
                     "independent_pdf_readback": reading, "pdf_sha256": old_final_hash},
        "outside_product_pixels_unchanged_at_dpi": 300,
        "original_input_and_work_order_bytes_unchanged": True,
        "regression_commit_error": denied["code"],
        "prior_confirmed_revision_and_pdf_preserved": True,
        "approved_copy_size_selected_by_caller": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "cli", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()
    trace = []
    try:
        print(json.dumps(workflow(args.repo.resolve(), args.cli.resolve(), out, trace), indent=2))
    finally:
        (out / "command-trace.json").write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
