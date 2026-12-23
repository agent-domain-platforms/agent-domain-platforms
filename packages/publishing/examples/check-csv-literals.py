"""Trace literal differences across two snapshots of a four-column CSV."""

import argparse
import csv
import io
import json
from pathlib import Path
import re


FIELDS = ("id", "name", "price", "spec")
ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}")
PRICE = re.compile(r"[0-9]{1,12}")
MAX_BYTES = 256 * 1024


class Refusal(Exception):
    def __init__(self, code, source, **details):
        self.error = {"code": code, "input": source, **details}


def read_snapshot(path, source):
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Refusal("CSV_TOO_LARGE", source)
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        raise Refusal("INVALID_UTF8", source) from None
    except OSError:
        raise Refusal("CSV_UNREADABLE", source) from None

    records = csv.reader(io.StringIO(text, newline=""), strict=True)
    by_id, format_issues = {}, []
    try:
        if tuple(next(records, ())) != FIELDS:
            raise Refusal("INVALID_HEADER", source, record=1)
        for record, columns in enumerate(records, 2):
            if len(by_id) >= 100:
                raise Refusal("CSV_ROW_LIMIT", source, record=record)
            if len(columns) != len(FIELDS):
                raise Refusal("WRONG_COLUMN_COUNT", source, record=record)
            row = dict(zip(FIELDS, columns))
            row_id = row["id"]
            if not ROW_ID.fullmatch(row_id):
                raise Refusal("INVALID_ROW_ID", source, record=record, field="id")
            if row_id in by_id:
                raise Refusal("DUPLICATE_ROW_ID", source, record=record, field="id")
            by_id[row_id] = (record, row)
            if not PRICE.fullmatch(row["price"]):
                format_issues.append({"code": "INVALID_PRICE_FORMAT", "input": source,
                                      "record": record, "field": "price"})
    except csv.Error:
        raise Refusal("MALFORMED_CSV", source) from None
    if not by_id:
        raise Refusal("EMPTY_CSV", source)
    return by_id, format_issues


def trace_literals(intermediate, reference=None):
    observed, issues = read_snapshot(intermediate, "intermediate")
    differences = []
    if reference is not None:
        expected, reference_issues = read_snapshot(reference, "reference")
        issues += reference_issues
        for row_id, (reference_record, original) in expected.items():
            if row_id not in observed:
                differences.append({"code": "REFERENCE_ID_MISSING", "reference_record": reference_record, "field": "id"})
                continue
            record, received = observed[row_id]
            for field in FIELDS[1:]:
                if received[field] != original[field]:
                    differences.append({"code": "LITERAL_CHANGED", "field": field, "reference_record": reference_record,
                                        "record": record})
        for row_id, (record, _) in observed.items():
            if row_id not in expected:
                differences.append({"code": "UNMATCHED_INTERMEDIATE_ID", "record": record, "field": "id"})

    if issues or differences:
        decision = "review_required"
    elif reference is None:
        decision = "reference_required"
    else:
        decision = "matches_reference"
    return {"ok": decision == "matches_reference", "decision": decision, "reference_supplied": reference is not None,
            "issues": issues, "differences": differences}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intermediate", type=Path)
    parser.add_argument("--reference", type=Path, help="independently retained original CSV for the same logical records")
    args = parser.parse_args()
    try:
        report = trace_literals(args.intermediate, args.reference)
    except Refusal as exc:
        report = {"ok": False, "decision": "stop", "error": exc.error}
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
