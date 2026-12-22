"""Check a trusted plan-table-edits response against an independent price batch."""

import argparse
import json
from pathlib import Path
import re


PROFILE = "catalog-table-a4@1"
ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}")
PRICE = re.compile(r"[0-9]{1,12}")


class Refusal(Exception):
    def __init__(self, code, **details):
        self.error = {"code": code, **details}


def unique_keys(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return value


def read_object(path, name):
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise Refusal("INVALID_JSON_INPUT", input=name) from None
    if not isinstance(value, dict):
        raise Refusal("INVALID_JSON_INPUT", input=name)
    return value


def price_pairs(rows, *, planned):
    kind, field = ("plan", "changes") if planned else ("approval", "price")
    if not isinstance(rows, list) or len(rows) > 100:
        raise Refusal("INVALID_PRICE_BATCH", input=kind)
    prices = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.keys() != {"row_id", field}:
            raise Refusal("INVALID_PRICE_ENTRY", input=kind, index=index)
        row_id, value = row["row_id"], row[field]
        if not isinstance(row_id, str) or not ROW_ID.fullmatch(row_id):
            raise Refusal("INVALID_PRICE_ENTRY", input=kind, index=index, field="row_id")
        if planned:
            if not isinstance(value, dict) or value.keys() != {"price"}:
                raise Refusal("NON_PRICE_EDIT", index=index, row_id=row_id)
            value = value["price"]
        if not isinstance(value, str) or not PRICE.fullmatch(value):
            raise Refusal("INVALID_PRICE_ENTRY", input=kind, index=index, field="price")
        if row_id in prices:
            raise Refusal("DUPLICATE_PRICE_ROW", input=kind, index=index, row_id=row_id)
        prices[row_id] = value
    return prices


def check(plan, approval, head):
    if plan.get("ok") is not True:
        diagnostic = plan.get("error")
        code = diagnostic.get("code") if isinstance(diagnostic, dict) else None
        raise Refusal("PLAN_REFUSED", planner_code=code if isinstance(code, str) else None)
    revision = head.get("head_revision_id")
    if (head.get("ok") is not True or head.get("active_profile") != PROFILE
            or not isinstance(revision, str) or not revision or head.get("revision_id") != revision):
        raise Refusal("INVALID_HEAD")
    reference = {"kind": "revision", "id": revision, "request_field": "base_revision_id"}
    if head.get("reference") != reference:
        raise Refusal("INVALID_HEAD")
    operation = plan.get("operation_id")
    if (plan.get("profile") != PROFILE or plan.get("base_revision_id") != revision
            or plan.get("reference") != reference or not isinstance(operation, str) or not operation):
        raise Refusal("PLAN_BASE_MISMATCH")
    if approval.keys() != {"base_revision_id", "prices"}:
        raise Refusal("INVALID_APPROVAL")
    if approval["base_revision_id"] != revision:
        raise Refusal("APPROVAL_BASE_MISMATCH")
    planned = price_pairs(plan.get("edits"), planned=True)
    approved = price_pairs(approval["prices"], planned=False)
    if type(plan.get("changed_cells")) is not int or plan["changed_cells"] != len(planned):
        raise Refusal("PLAN_COUNT_MISMATCH")
    if not planned:
        raise Refusal("EMPTY_PLAN", approved_rows=len(approved))
    if planned != approved:
        raise Refusal("APPROVAL_MISMATCH", unapproved_row_ids=[row for row in planned if row not in approved],
                      unused_approval_row_ids=[row for row in approved if row not in planned],
                      different_price_row_ids=[row for row in planned
                                               if row in approved and planned[row] != approved[row]])
    if list(planned) != list(approved):
        raise Refusal("APPROVAL_ORDER_MISMATCH")
    return {"ok": True, "decision": "ready_to_stage", "plan_operation_id": operation,
            "reference": reference, "edits": plan["edits"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path, help="saved plan-table-edits response")
    parser.add_argument("--approval", required=True, type=Path, help="approved revision and ordered prices")
    parser.add_argument("--head", required=True, type=Path, help="fresh bare inspect response for the same workspace")
    args = parser.parse_args()
    try:
        result = check(read_object(args.plan, "plan"), read_object(args.approval, "approval"), read_object(args.head, "head"))
    except Refusal as exc:
        print(json.dumps({"ok": False, "decision": "stop", "error": exc.error}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
