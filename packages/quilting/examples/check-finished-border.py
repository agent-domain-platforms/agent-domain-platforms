"""Calculate equal finished borders around a rectangular quilt top."""

import argparse
import json
from pathlib import Path
import sys


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON fields are ambiguous.")
    return result


def finished_border(document):
    if not isinstance(document, dict) or document.keys() != {"units", "basis", "orientation", "top", "target"}:
        raise ValueError("Specify units, basis, orientation, top and target.")
    if document["units"] != "eighth-inch" or document["basis"] != "finished":
        raise ValueError("Use explicit finished dimensions in integer eighth-inches.")
    if document["orientation"] != "fixed":
        raise ValueError("Measure both rectangles in the same fixed orientation.")

    for name in ("top", "target"):
        size = document[name]
        if not isinstance(size, dict) or size.keys() != {"width", "height"}:
            raise ValueError(f"{name} needs both finished width and height.")
        if any(type(value) is not int or not 0 < value <= 2**53 - 1 for value in size.values()):
            raise ValueError(f"{name} dimensions must be positive, JSON-safe integer ticks.")

    added = {}
    for axis in ("width", "height"):
        difference = document["target"][axis] - document["top"][axis]
        if difference < 0:
            raise ValueError(f"Target {axis} would require reducing the top.")
        if difference % 2:
            raise ValueError(f"Added {axis} cannot split equally in whole eighth-inch ticks.")
        added[axis] = difference
    horizontal = added["width"] // 2
    vertical = added["height"] // 2
    return {
        "status": "calculated",
        "units": document["units"],
        "basis": document["basis"],
        "added": added,
        "per_side": {"left": horizontal, "right": horizontal, "top": vertical, "bottom": vertical},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 finished-dimension JSON file")
    args = parser.parse_args()
    try:
        document = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        result = finished_border(document)
    except (ValueError, OSError) as error:
        print(json.dumps({"status": "review_required", "reason": str(error)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
