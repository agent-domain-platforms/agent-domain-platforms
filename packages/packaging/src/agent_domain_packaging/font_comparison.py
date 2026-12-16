# SPDX-License-Identifier: Apache-2.0
"""Evaluate caller-supplied font sizes without changing the label job."""

import json
import math

from . import profile
from .state import VALIDATOR, Rejected, canonical, digest, identifier


MAX_OPTIONS = 8
RESULT_FILE = "comparison.json"


def proof_path(directory, index):
    return directory / f"candidate-{index:02d}.pdf"


def replay(directory, request):
    receipt_path = directory / RESULT_FILE
    if not receipt_path.is_file() or receipt_path.is_symlink():
        raise Rejected("COMPARISON_OUTPUT_EXISTS", "Use a new directory or retry a completed comparison")
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if not isinstance(receipt, dict):
            raise ValueError("Expected a JSON object")
        receipt_sha = receipt.pop("receipt_sha256")
        if digest(canonical(receipt).encode("utf-8")) != receipt_sha:
            raise ValueError("Saved request or result differs from its checksum")
        stored_request, result = receipt["request"], receipt["result"]
        if stored_request != request or result["comparison_id"] != identifier("fontfit", request):
            raise Rejected("COMPARISON_OUTPUT_CONFLICT", "This directory belongs to another comparison request")
        if (result["output_directory"] != str(directory) or result["commit_eligible"] is not False
                or any(result[key] != value for key, value in request.items())):
            raise ValueError("Comparison metadata differs from the request")
        candidates = result["candidates"]
        if [row["font_size_mm"] for row in candidates] != request["font_sizes_mm"]:
            raise ValueError("Candidate sizes differ from the request")
        for index, row in enumerate(candidates, start=1):
            if row["status"] != "pass":
                if row["status"] not in ("fail", "unknown") or row["pdf"] is not None:
                    raise ValueError("Invalid candidate outcome")
                continue
            target = proof_path(directory, index)
            proof = row["pdf"]
            if (proof["path"] != str(target) or target.is_symlink() or not target.is_file()
                    or digest(target.read_bytes()) != proof["sha256"] or proof["sha256"] != row["pdf_sha256"]):
                raise Rejected("COMPARISON_PROOF_MISMATCH", "A saved comparison PDF is missing or changed",
                               candidate=index)
    except Rejected:
        raise
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as exc:
        raise Rejected("INVALID_COMPARISON_RECEIPT",
                       "The saved comparison receipt is invalid or failed its checksum. Use a fresh output directory") from exc
    return result


def compare_font_sizes(store, revision, field, sizes, directory):
    if (not 1 <= len(sizes) <= MAX_OPTIONS or any(not math.isfinite(size) or size <= 0 for size in sizes)
            or len(set(sizes)) != len(sizes)):
        raise Rejected("INVALID_ARGUMENT", f"Pass 1 to {MAX_OPTIONS} distinct, positive, finite sizes in mm")
    if directory.is_symlink() or directory.is_junction():
        raise Rejected("INVALID_ARGUMENT", "Choose a comparison output directory without a link at its final path")
    out = directory.resolve()
    if out.is_relative_to(store.directory) or store.directory.is_relative_to(out):
        raise Rejected("INVALID_ARGUMENT", "Use a comparison output directory separate from the label state")
    svg, svg_sha, spec, spec_sha = store.comparison_source(revision)
    request = {"contract": "font-size-comparison-v1", "revision": revision, "source_sha256": svg_sha,
               "spec_sha256": spec_sha, "validator": VALIDATOR, "field": field, "font_sizes_mm": sizes}
    if out.exists():
        return replay(out, request)

    objects = profile.admit(svg, spec)
    target = next((item for item in objects["copy_fields"] if item["id"] == field), None)
    if target is None or target["content_kind"] != "text":
        raise Rejected("INVALID_FIELD", "Choose a declared, editable copy field", field=field)

    candidates = []
    passing_pdfs = []
    for index, size in enumerate(sizes, start=1):
        candidate, pdf = evaluate(svg, spec, field, size)
        if candidate["status"] == "pass":
            path = proof_path(out, index)
            candidate["pdf"] = {"path": str(path), "sha256": candidate["pdf_sha256"]}
            passing_pdfs.append((path, pdf))
        candidates.append(candidate)

    result = {"comparison_id": identifier("fontfit", request), **request,
              "anchor_mm": [target["x_mm"], target["y_mm"]], "candidates": candidates,
              "commit_eligible": False, "output_directory": str(out)}
    try:
        out.mkdir()
    except FileExistsError:
        return replay(out, request)
    for path, pdf in passing_pdfs:
        with path.open("xb") as stream:
            stream.write(pdf)
    # Publish the receipt last so readers cannot replay a half-written comparison.
    receipt = {"request": request, "result": result}
    receipt["receipt_sha256"] = digest(canonical(receipt).encode("utf-8"))
    scratch = out / ".comparison.json.tmp"
    with scratch.open("x", encoding="utf-8") as stream:
        stream.write(canonical(receipt) + "\n")
    scratch.replace(out / RESULT_FILE)
    return result


def evaluate(svg, spec, field, size):
    candidate = {"font_size_mm": size, "status": "unknown", "pdf": None}
    try:
        resized = profile.patch_svg(svg, spec, field, font_size_mm=size)
    except ValueError as exc:
        candidate["issues"] = [{"code": "FONT_SIZE_UNVERIFIABLE", "severity": "unknown",
                                 "element_id": field, "origin": "svg", "observed": str(exc)}]
        return candidate, None
    try:
        pdf = profile.render_svg(resized)
        report = profile.validate_pair(resized, pdf, spec)
    except ValueError as exc:
        candidate["issues"] = [{"code": "PROOF_UNVERIFIABLE", "severity": "unknown",
                                 "element_id": field, "origin": "pdf", "observed": str(exc)}]
        return candidate, None
    return {**candidate, "status": report["status"], "issues": report["issues"],
            "candidate_svg_sha256": report["source_sha256"], "pdf_sha256": report["pdf_sha256"],
            "pdf_observations": report["pdf"]["observations"]}, pdf
