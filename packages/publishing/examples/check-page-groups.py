"""Check whether every predicted catalog page has one approved group title."""

import argparse
import json
from pathlib import Path
import re


PROFILE = "catalog-table-a4@1"
ROWS_PER_PAGE = 11
ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}")


class Refusal(Exception):
    def __init__(self, code, **details):
        self.error = {"code": code, **details}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refusal("DUPLICATE_JSON_KEY", key=key)
        result[key] = value
    return result


def invalid_constant(_):
    raise Refusal("INVALID_JSON_INPUT")


def approved_pages(preflight, approved):
    if (not isinstance(approved, list) or not 1 <= len(approved) <= 100
            or any(not isinstance(row, str) or not ROW_ID.fullmatch(row) for row in approved)
            or len(set(approved)) != len(approved)):
        raise Refusal("INVALID_APPROVED_IDS")
    if not isinstance(preflight, dict) or type(preflight.get("ok")) is not bool:
        raise Refusal("INVALID_PREFLIGHT")
    if not preflight["ok"]:
        raise Refusal("PREFLIGHT_FAILED")
    digest = preflight.get("data_sha256")
    prediction = preflight.get("prediction")
    if (preflight.get("profile") != PROFILE or preflight.get("diagnostics") != []
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(prediction, dict)):
        raise Refusal("INVALID_PREFLIGHT")

    chunks = [approved[i:i + ROWS_PER_PAGE] for i in range(0, len(approved), ROWS_PER_PAGE)]
    pages = prediction.get("pages")
    expected = {"page_count": len(chunks), "record_count": len(approved), "expected_record_count": len(approved)}
    maximum = prediction.get("max_pages")
    if (any(type(prediction.get(key)) is not int for key in expected)
            or type(maximum) is not int or not isinstance(pages, list)):
        raise Refusal("INVALID_PREFLIGHT")
    if (any(prediction[key] != count for key, count in expected.items())
            or len(pages) != len(chunks) or maximum < len(chunks)):
        raise Refusal("PREDICTION_COUNT_MISMATCH")
    for number, (page, chunk) in enumerate(zip(pages, chunks), 1):
        if (not isinstance(page, dict) or type(page.get("page")) is not int
                or not isinstance(page.get("row_ids"), list)
                or any(not isinstance(row, str) for row in page["row_ids"])):
            raise Refusal("INVALID_PREFLIGHT", page=number)
        if page["page"] != number or page["row_ids"] != chunk:
            raise Refusal("PREDICTION_ORDER_MISMATCH", page=number)
    return chunks


def group_assignments(titles, assignments, approved):
    if (not isinstance(titles, dict) or not titles
            or any(not group.strip() or not isinstance(title, str) or not title.strip()
                   for group, title in titles.items())
            or not isinstance(assignments, list)):
        raise Refusal("INVALID_GROUP_MAPPING")
    allowed = set(approved)
    by_row = {}
    for index, entry in enumerate(assignments):
        if (not isinstance(entry, dict) or entry.keys() != {"row_id", "group_id"}
                or not isinstance(entry["row_id"], str) or not isinstance(entry["group_id"], str)):
            raise Refusal("INVALID_GROUP_MAPPING", index=index)
        row, group = entry["row_id"], entry["group_id"]
        if row in by_row:
            raise Refusal("DUPLICATE_GROUP_ASSIGNMENT", row_id=row)
        if row not in allowed:
            raise Refusal("UNKNOWN_ASSIGNED_ROW", row_id=row)
        if group not in titles:
            raise Refusal("UNKNOWN_GROUP", row_id=row, group_id=group)
        by_row[row] = group
    missing = [row for row in approved if row not in by_row]
    if missing:
        raise Refusal("MISSING_GROUP_ASSIGNMENT", row_ids=missing)
    return by_row


def check(document):
    if not isinstance(document, dict) or document.keys() != {"preflight", "expected_row_ids", "group_titles", "assignments"}:
        raise Refusal("INVALID_INPUT")
    approved = document["expected_row_ids"]
    pages = approved_pages(document["preflight"], approved)
    titles = document["group_titles"]
    by_row = group_assignments(titles, document["assignments"], approved)
    report = []
    for number, rows in enumerate(pages, 1):
        groups = list(dict.fromkeys(by_row[row] for row in rows))
        first = groups[0]
        report.append({"page": number, "group_ids": groups, "first_row_title_guess": titles[first],
                       "mislabeled_row_ids": [row for row in rows if by_row[row] != first]})
    if any(page["mislabeled_row_ids"] for page in report):
        return {"ok": False, "decision": "stop", "error": {"code": "MIXED_PAGE_GROUPS"}, "pages": report}
    return {"ok": True, "decision": "uniform_page_candidates", "pages": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="preflight response and independently approved group input JSON")
    args = parser.parse_args()
    try:
        document = json.loads(args.input.read_text(encoding="utf-8-sig"),
                              object_pairs_hook=unique_keys, parse_constant=invalid_constant)
        result = check(document)
    except Refusal as exc:
        result = {"ok": False, "decision": "stop", "error": exc.error}
    except (OSError, UnicodeError, ValueError, RecursionError):
        result = {"ok": False, "decision": "stop", "error": {"code": "INVALID_JSON_INPUT"}}
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
