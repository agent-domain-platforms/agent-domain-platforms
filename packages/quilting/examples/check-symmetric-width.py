"""Check the minimum finished width for a wider, symmetric fixed-panel grid."""

import argparse
import json
from pathlib import Path
import sys

from adp_quilting import audit
from adp_quilting.contract import QuiltError, identifier, integer, parse_json, reject


def check_width(pattern, size_id, max_finished_width):
    identifier(size_id, "/size_id")
    integer(max_finished_width, "/max_finished_width")
    audited = audit(pattern)
    if not audited["valid"]:
        reject("/pattern", "Use a pattern that passes audit before checking a width cap.")
    size = next((size for size in pattern["sizes"] if size["id"] == size_id), None)
    if size is None:
        reject("/size_id", "No audited size has this ID.")

    # The audited grid has equal whole-block margins. Widening adds at least
    # one column to each side while the rectangular panel and rows stay fixed.
    columns = size["grid"]["columns"] + 2
    minimum = columns * pattern["block"]["width"]
    integer(minimum, "/minimum_finished_width")
    shortfall = max(0, minimum - max_finished_width)
    return {
        "status": "over_cap" if shortfall else "within_cap",
        "units": pattern["units"],
        "size_id": size_id,
        "max_finished_width": max_finished_width,
        "minimum_finished_width": minimum,
        "shortfall": shortfall,
        "minimum_wider_grid": {"columns": columns, "rows": size["grid"]["rows"]},
        "fixed_panel": pattern["panel"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pattern", type=Path, help="UTF-8 JSON accepted by quilting audit")
    parser.add_argument("size_id")
    parser.add_argument("max_finished_width", help="positive integer eighth-inch ticks")
    args = parser.parse_args()
    try:
        width = parse_json(args.max_finished_width)
        pattern = parse_json(args.pattern.read_text(encoding="utf-8-sig"))
        result = check_width(pattern, args.size_id, width)
    except QuiltError as error:
        print(json.dumps({"status": "invalid_input", "error": error.record}))
        return 2
    except (OSError, UnicodeError) as error:
        print(json.dumps({"status": "invalid_input", "error": {"detail": str(error)}}))
        return 2
    print(json.dumps(result))
    return 1 if result["status"] == "over_cap" else 0


if __name__ == "__main__":
    sys.exit(main())
