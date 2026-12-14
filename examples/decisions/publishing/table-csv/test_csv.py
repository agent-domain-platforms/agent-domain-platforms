# SPDX-License-Identifier: Apache-2.0
"""Test the CSV bridge, the installed Alpha 9 CLI, and both exported PDFs."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pypdfium2


HERE = Path(__file__).resolve().parent
PROFILE = "catalog-table-a4@1"
VERSION = "0.1.0a5"
EXPECTED = [
    {"id": "Item-001", "name": "Cup, blue", "price": "001490", "spec": "250 ml"},
    {"id": "007", "name": "Moss tray", "price": "002690", "spec": 'Glaze "fern"'},
    {"id": "item_003", "name": "Field bowl", "price": "000325", "spec": "300 ml"},
]
UPDATED = [EXPECTED[0], {**EXPECTED[1], "price": "000790"}, EXPECTED[2]]
MARKER = "fixture-value-must-not-appear"


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_pdf(path, rows):
    """Read the actual PDF page and extract text in each fixed table cell."""
    mm = 72 / 25.4
    edges = (15, 43, 109, 139, 195)
    with pypdfium2.PdfDocument(path) as pdf:
        require(len(pdf) == 1, "unexpected number of PDF pages")
        with closing(pdf[0]) as page:
            width, height = page.get_size()
            require(abs(width - 210 * mm) < 0.01 and abs(height - 297 * mm) < 0.01, "PDF page is not A4")
            with closing(page.get_textpage()) as text:
                for index, expected in enumerate([("ID", "Name", "Price", "Spec"), *(tuple(row.values()) for row in rows)]):
                    top = 28 if index == 0 else 38 + (index - 1) * 20
                    bottom = top + (10 if index == 0 else 20)
                    found = tuple(text.get_text_bounded(left * mm, height - bottom * mm,
                                                       right * mm, height - top * mm).strip()
                                  for left, right in zip(edges, edges[1:]))
                    require(found == expected, f"PDF cell text differs on logical row {index}")
    return {"pages": 1, "a4": True, "headers": 4, "body_cells": len(rows) * 4,
            "row_ids": [row["id"] for row in rows], "prices": [row["price"] for row in rows]}


def exercise(out, cli, trace):
    tmp = out / "tmp"
    tmp.mkdir()
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONHOME", "PYTHONPATH"}}
    env.update(TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")

    def invoke(label, argv, request=None, exit_code=0):
        completed = subprocess.run(argv, input=json.dumps(request) if request is not None else "",
                                   cwd=out, env=env, encoding="utf-8", capture_output=True, shell=False, timeout=120)
        trace.append({"label": label, "argv": argv, "request": request, "exit": completed.returncode,
                      "stdout": completed.stdout, "stderr": completed.stderr})
        require(completed.returncode == exit_code and not completed.stderr, f"{label}: unexpected process result")
        return json.loads(completed.stdout)

    def convert(label, source, target, refusal=None):
        argv = [sys.executable, "-I", "-B", "-O", str(HERE / "csv_to_init.py"), "--input", str(source), "--output", str(target)]
        result = invoke(label, argv, exit_code=int(refusal is not None))
        wire = json.dumps(result)
        require(MARKER not in wire and json.dumps(str(out))[1:-1] not in wire, f"{label}: reported private input")
        if refusal:
            require(result["status"] == "blocked" and result["error"]["code"] == refusal, f"{label}: wrong refusal")
        else:
            require(result["status"] == "ready_for_init" and result["profile"] == PROFILE, f"{label}: wrong success")
        return result

    def catalog(label, state, command, *, request=None, from_file=None, exit_code=0):
        argv = [cli, "--state", str(state), command]
        if from_file is not None:
            argv += ["--request", str(from_file)]
        elif request is not None:
            argv += ["--request", "-"]
        return invoke(label, argv, request, exit_code)

    def export(label, state, revision):
        receipt = catalog(label, state, "export", request={"operation_id": label, "revision_id": revision["revision_id"]})
        path = Path(receipt["path"]).resolve(strict=True)
        require(path.is_relative_to(state / "exports") and sha256(path) == receipt["sha256"], "export bytes differ")
        return path, receipt

    require(invoke("version", [cli, "--version"])["version"] == VERSION, "expected installed public Alpha 9")
    source = HERE / "sample.csv"
    original = source.read_bytes()
    request_path = out / "sample-init.json"
    ready = convert("sample", source, request_path)
    expected = {"profile": PROFILE, "operation_id": "csv-init", "data": {"schema_version": 1, "rows": EXPECTED}}
    require(ready["row_count"] == 3 and json.loads(request_path.read_bytes()) == expected, "sample values changed")
    request_bytes = request_path.read_bytes()

    bom = out / "bom.csv"
    bom.write_bytes(b"\xef\xbb\xbf" + original.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    bom_target = out / "bom-init.json"
    convert("utf8-bom-crlf", bom, bom_target)
    require(bom_target.read_bytes() == request_bytes, "BOM or record separators changed the request")

    literal = out / "literal.csv"
    literal.write_bytes('id,name,price,spec\n001,"  Café  ",0007,"line one\nline two"\n'.encode("utf-8"))
    literal_output = out / "literal.json"
    convert("literal-whitespace", literal, literal_output)
    require(json.loads(literal_output.read_bytes())["data"]["rows"] ==
            [{"id": "001", "name": "  Café  ", "price": "0007", "spec": "line one\nline two"}],
            "the converter trimmed or rewrote literal values")

    header = b"id,name,price,spec\n"
    marker = MARKER.encode()
    failures = {
        "extra-photo-column": (b"id,name,price,spec,image\n", "INVALID_HEADER"),
        "duplicate-header": (b"id,name,price,price\n", "INVALID_HEADER"),
        "padded-header": (b"id, name,price,spec\n", "INVALID_HEADER"),
        "missing-column": (header + b"A,Sample,123\n", "WRONG_COLUMN_COUNT"),
        "extra-column": (header + b"A,Sample,123,250 ml,x\n", "WRONG_COLUMN_COUNT"),
        "empty-spec": (header + b"A,Sample,123, \n", "INVALID_TEXT"),
        "padded-id": (header + b" A,Sample,123,250 ml\n", "INVALID_ROW_ID"),
        "padded-price": (header + b"A,Sample, 0123,250 ml\n", "INVALID_PRICE"),
        "duplicate-id": (header + b"Private-01,Sample,123,250 ml\nPrivate-01," + marker + b",456,500 ml\n", "DUPLICATE_ROW_ID"),
        "invalid-encoding": (header + b"A," + marker + b"\xff,123,250 ml\n", "INVALID_UTF8"),
        "unclosed-quote": (header + b'A,"' + marker + b",123,250 ml\n", "MALFORMED_CSV"),
        "no-rows": (header, "ROW_COUNT_OUT_OF_RANGE"),
        "too-many-rows": (header + b"".join(f"X{i},Sample,1,250 ml\n".encode() for i in range(101)), "ROW_COUNT_OUT_OF_RANGE"),
        "oversize": (b"x" * (256 * 1024 + 1), "SOURCE_TOO_LARGE"),
    }
    rejected = {}
    for label, (raw, code) in failures.items():
        case = out / f"{label}.csv"
        target = out / f"{label}.json"
        case.write_bytes(raw)
        rejected[label] = convert(label, case, target, code)["error"]
        require(case.read_bytes() == raw and not target.exists(), f"{label}: source or output changed")
    rejected["output-collision"] = convert("output-collision", source, request_path, "OUTPUT_EXISTS")["error"]
    require(request_path.read_bytes() == request_bytes and source.read_bytes() == original, "existing file was changed")

    state = out / "catalog-state"
    initial = catalog("init-from-file", state, "init", from_file=request_path)
    require(initial["ok"] is True and initial["revision"] == 0 and initial["data"] == expected["data"], "init changed rows")
    before, before_receipt = export("export-before", state, initial)
    before_report = inspect_pdf(before, EXPECTED)
    ref = initial["reference"]
    require(ref["request_field"] == "base_revision_id" and ref["id"] == initial["revision_id"], "wrong edit reference")
    edit = {"operation_id": "csv-edit", ref["request_field"]: ref["id"], "row_id": "007", "changes": {"price": "000790"}}
    staged = catalog("edit-row", state, "edit-row", request=edit)
    require(catalog("inspect-before-commit", state, "inspect")["head_revision_id"] == initial["revision_id"],
            "candidate edit advanced the head")
    candidate_id = staged["candidate_id"]
    validated = catalog("validate", state, "validate", request={"operation_id": "csv-validate", "candidate_id": candidate_id})
    require(validated["passed"] is True and validated["candidate_id"] == candidate_id
            and validated["candidate_sha256"] == staged["candidate_sha256"], "candidate did not pass its bound validation")
    committed = catalog("commit", state, "commit", request={
        "operation_id": "csv-commit", "candidate_id": candidate_id, "validation_id": validated["validation_id"],
    })
    current = catalog("inspect-head", state, "inspect")
    require(committed["revision"] == 1 and current["head_revision_id"] == committed["revision_id"]
            and current["data"]["rows"] == UPDATED, "commit changed unrelated values")
    after, after_receipt = export("export-after", state, committed)
    require(after_receipt["artifact_id"] == committed["artifact_id"] == validated["artifact_id"]
            and after_receipt["sha256"] == validated["metrics"]["pdf_sha256"], "wrong PDF exported")
    after_report = inspect_pdf(after, UPDATED)
    require(sha256(before) == before_receipt["sha256"] and source.read_bytes() == original, "source or prior PDF changed")
    (out / "before.pdf").write_bytes(before.read_bytes())
    (out / "after.pdf").write_bytes(after.read_bytes())

    too_wide = out / "overflow.csv"
    too_wide.write_bytes(header + b"Wide-1,Sample,0012," + b"W" * 180 + b"\n")
    overflow_request = out / "overflow-init.json"
    require(convert("overflow-is-structural", too_wide, overflow_request)["row_count"] == 1, "structural fit result differs")
    rejected_state = out / "overflow-state"
    bad = catalog("overflow-init", rejected_state, "init", from_file=overflow_request, exit_code=1)
    error = bad["error"]
    require(error["code"] == "INITIAL_VALIDATION_FAILED" and
            "TABLE_TEXT_OVERFLOW" in {item["code"] for item in error["diagnostics"]}, "CLI did not reject intended overflow")
    empty = catalog("inspect-rejected-init", rejected_state, "inspect", exit_code=1)
    require(empty["error"]["code"] == "NOT_INITIALIZED", "a rejected init committed a revision")

    return {
        "domain": "publishing", "ok": True, "version": VERSION, "profile": PROFILE,
        "synthetic": True, "before": {"revision": 0, **before_report}, "after": {"revision": 1, **after_report},
        "checks": {"utf8_bom_crlf_equivalent": True, "quotes_commas_and_literal_whitespace_preserved": True,
                   "rejected_input_outputs_absent": True, "request_collision_preserved": True,
                   "csv_and_previous_pdf_unchanged": True, "candidate_did_not_advance_head": True,
                   "export_matches_validation": True, "independent_pdf_cells_match": True},
        "converter_rejections": rejected,
        "layout_gate": {"converter": "ready_for_init", "init": "INITIAL_VALIDATION_FAILED",
                        "diagnostic": "TABLE_TEXT_OVERFLOW", "inspect": "NOT_INITIALIZED"},
        "artifacts": {"before.pdf": before_receipt["sha256"], "after.pdf": after_receipt["sha256"]},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="adp-publishing")
    parser.add_argument("--out", type=Path, required=True, help="new evidence directory")
    parser.add_argument("--private-trace", action="store_true", help="save raw CLI responses for this synthetic run")
    args = parser.parse_args()
    cli = shutil.which(args.cli)
    if cli is None:
        parser.exit(1, "An installed adp-publishing CLI is required.\n")
    out = args.out.resolve()
    out.mkdir(exist_ok=False)
    trace = []
    try:
        print(json.dumps(exercise(out, str(Path(cli).resolve()), trace), indent=2))
    finally:
        if args.private_trace:
            (out / "private-trace.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
