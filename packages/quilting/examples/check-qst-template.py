"""Compare a measured paper template with a fixed-direction rectangular scrap."""

import argparse
import json
from pathlib import Path
import sys


DEMO = {
    "units": "eighth-inch",
    "layout": "3x3",
    "finished_block_side": 72,
    "finished_cell_side": 24,
    "orientation": "fixed",
    "template": {"width": 32, "height": 28, "seams_included": True, "extra_margin_included": True},
    "usable_scrap": {"width": 32, "height": 28},
}


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate input fields require review.")
    return result


def check(data):
    if not isinstance(data, dict) or data.keys() != DEMO.keys():
        raise ValueError("Use the complete input shown by --demo.")
    if data["units"] != "eighth-inch" or data["layout"] != "3x3":
        raise ValueError("Use a 3x3 layout and eighth-inch units.")
    if data["orientation"] != "fixed":
        raise ValueError("Confirm the fixed orientation before measuring both rectangles.")
    template, scrap = data["template"], data["usable_scrap"]
    for name in ("template", "usable_scrap"):
        if not isinstance(data[name], dict) or data[name].keys() != DEMO[name].keys():
            raise ValueError(f"Specify all measured fields for {name}.")
    if template["seams_included"] is not True or template["extra_margin_included"] is not True:
        raise ValueError("Confirm that the measured template includes seams and all required extra margin.")
    dimensions = (data["finished_block_side"], data["finished_cell_side"],
                  template["width"], template["height"], scrap["width"], scrap["height"])
    if any(type(value) is not int or not 1 <= value <= 2**53 - 1 for value in dimensions):
        raise ValueError("Use positive, JSON-safe integer eighth-inches for every dimension.")
    if data["finished_block_side"] != 3 * data["finished_cell_side"]:
        raise ValueError("Three finished cell sides must equal the finished block side.")

    fits = template["width"] <= scrap["width"] and template["height"] <= scrap["height"]
    turned = template["height"] <= scrap["width"] and template["width"] <= scrap["height"]
    return {
        "status": "dimensional_candidate" if fits else "review_required",
        "fits_as_measured": fits,
        "quarter_turn_only": not fits and turned,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="show a synthetic input and its result")
    source.add_argument("input", type=Path, nargs="?", help="UTF-8 JSON measurements")
    args = parser.parse_args()
    try:
        data = DEMO if args.demo else json.loads(args.input.read_text(encoding="utf-8-sig"),
                                               object_pairs_hook=unique_fields)
        report = check(data)
    except (ValueError, OSError) as error:
        print(json.dumps({"status": "review_required", "reason": str(error)}))
        return 2
    if args.demo:
        report["input"] = data
    print(json.dumps(report))
    return 0 if report["fits_as_measured"] else 2


if __name__ == "__main__":
    sys.exit(main())
