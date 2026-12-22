# SPDX-License-Identifier: Apache-2.0
"""Compare material deficits and inspect proposed seam positions without committing."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="fresh project store")
    store = parser.parse_args().store
    if store.exists():
        parser.error("choose a fresh project store")

    def call(*args):
        command = [sys.executable, "-m", "adp_stained_glass.cli", "--store", str(store), *args]
        completed = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=30)
        require(completed.returncode == 0, completed.stdout or completed.stderr)
        response = json.loads(completed.stdout)
        require(response["ok"] is True, response)
        return response["result"]

    source = Path(__file__).with_name("seam-options-panel.json")
    base = call("init", "--model", str(source), "--operation-id", "init")["revision"]
    original = call("inspect", "--ref", base)
    unchanged = call("status")
    width, height = original["model"]["panel_size"]
    target_x = 76
    caps = {"amber": 3100, "blue": 2980}

    def cap_flags(limits):
        return [argument for material, maximum in limits.items()
                for argument in ("--material-max", f"{material}={maximum}")]

    def query(limits):
        report = call("seam-range", "--base", base, "--seam", "seam-1",
                      "--target-x", str(target_x), *cap_flags(limits))
        interval = report["nominal_range_mm"]
        suggestion = report["suggestion"]
        if interval is None:
            require(suggestion is None, "A suggestion cannot exist outside a nominal interval.")
            return {"decision": "empty_nominal_range", "nominal_range_mm": None, "suggestion": None}
        if suggestion is None:
            return {"decision": "no_tested_position", "nominal_range_mm": interval, "suggestion": None}
        return {"decision": "position_proposed", "nominal_range_mm": interval, "suggestion": suggestion}

    report = query(caps)
    interval = {"minimum": "302/5", "maximum": "62", "minimum_inclusive": True, "maximum_inclusive": True}
    require(report["decision"] == "position_proposed" and report["nominal_range_mm"] == interval, report)
    target = report["suggestion"]["x_mm"]
    require(target == 62, report)
    # One mm² short of the full panel, even if the seam moves.
    empty = query({"amber": 3100, "blue": 2899})
    require(empty["decision"] == "empty_nominal_range", empty)
    # A nominal interval next to the right edge, narrower than the editor permits.
    unprobed = query({"amber": 6000, "blue": "0.00000001"})
    require(unprobed["decision"] == "no_tested_position" and unprobed["nominal_range_mm"] == {
        "minimum": "599999999999/5000000000", "maximum": "120",
        "minimum_inclusive": True, "maximum_inclusive": False,
    }, unprobed)
    require(call("status") == unchanged, "The queries changed the committed state or artifacts.")

    def move(x, operation_id):
        return call("move-seam", "--base", base, "--seam", "seam-1", "--x", str(x),
                    "--operation-id", operation_id)["candidate"]

    def evaluate(candidate, x, assignments, operation_id):
        model = call("inspect", "--ref", candidate)["model"]
        require(model["panel_size"] == [width, height] and model["shared_seams"][0]["points_mm"] ==
                [[x, 0], [x, height]], "The candidate geometry differs from the expected panel and seam.")
        require({piece["id"]: piece["material_id"] for piece in model["pieces"]} == assignments,
                "The candidate material assignments differ.")
        expected_areas = dict.fromkeys(caps, 0)
        expected_areas[assignments["left"]] += x * height
        expected_areas[assignments["right"]] += (width - x) * height
        result = call("validate", "--candidate", candidate, *cap_flags(caps), "--operation-id", operation_id)
        areas = result["metrics"]["material_areas_mm2"]
        require(result["material_max_mm2"] == caps and areas == expected_areas, result)
        deficits = {material: max(areas[material] - maximum, 0) for material, maximum in caps.items()}
        violations = [{"code": "MATERIAL_AREA_LIMIT", "material_id": material,
                       "area_mm2": areas[material], "maximum_mm2": caps[material]}
                      for material, deficit in deficits.items() if deficit]
        require(result["violations"] == violations and result["valid"] is (not violations), result)
        return {"x_mm": x, "candidate": candidate, "validation": result["validation"],
                "areas_mm2": areas, "deficits_mm2": deficits, "valid": result["valid"]}

    assignments = {"left": "amber", "right": "blue"}
    fixed = move(target_x, "fixed-move")
    at_fixed_position = evaluate(fixed, target_x, assignments, "fixed-check")
    reassigned = call("reassign-material", "--base", fixed, "--piece", "left", "--material", "blue",
                      "--operation-id", "change-left")["candidate"]
    at_fixed_with_blue = evaluate(reassigned, target_x, {"left": "blue", "right": "blue"}, "blue-check")
    require(not at_fixed_position["valid"] and not at_fixed_with_blue["valid"], "A fixed branch passed.")
    require(call("status") == unchanged, "A rejected candidate changed the committed state or artifacts.")
    keeping_materials = evaluate(move(target, "range-move"), target, assignments, "range-check")
    require(keeping_materials["valid"], "The proposed seam failed validation under the original caps.")
    require(call("inspect", "--ref", base) == original, "The original revision changed.")
    require(call("status") == unchanged, "The approved baseline should stay current.")
    print(json.dumps({"panel_mm": [width, height], "original_x_mm": 61, "caps_mm2": caps,
                      "fixed_position": at_fixed_position, "fixed_position_all_blue": at_fixed_with_blue,
                      "keeping_materials": keeping_materials, "range": report, "empty_range": empty,
                      "range_without_tested_position": unprobed, "head_unchanged": True,
                      "committed": False}, indent=2))


if __name__ == "__main__":
    main()
