# SPDX-License-Identifier: Apache-2.0
"""Nominal material bounds and a point probe for one full-height seam."""
from fractions import Fraction
from math import inf, nextafter

from . import geometry_probe as geometry
from .contract import ContractError, finite, geometry_report


def _rational(value):
    return Fraction(str(value))


def _nominal_bounds(width, height, left, right, caps):
    if left == right:
        if left in caps and width * height > _rational(caps[left]):
            return None
        return Fraction(0), width

    low = max(Fraction(0), width - _rational(caps[right]) / height) if right in caps else Fraction(0)
    high = min(width, _rational(caps[left]) / height) if left in caps else width
    if low > high or (low == high and low in (0, width)):
        return None
    return low, high


def _suggest_position(model, seam, target, width, bounds, caps, material_ids):
    low, high = bounds
    nearest = float(min(max(_rational(target), low), high))
    probes = (nearest, nextafter(nearest, -inf), nextafter(nearest, inf), float((low + high) / 2))
    for x in dict.fromkeys(probes):
        exact = _rational(x)
        if not (0 < exact < width and low <= exact <= high):
            continue
        try:
            moved = geometry.move_shared_vertical_seam(model, seam, x)
            checked = geometry_report(moved, caps, material_ids=material_ids)
        except ValueError:
            continue
        except ContractError as exc:
            if exc.error["code"] != "UNSUPPORTED_PROFILE":
                raise
            continue
        if checked["valid"]:
            return {"x_mm": x, "material_areas_mm2": checked["metrics"]["material_areas_mm2"]}
    return None


def analyze(model, seam, material_max, material_ids, target_x):
    """Use the assigned materials from the current revision without editing it."""
    unknown = sorted(material_max.keys() - set(material_ids))
    if unknown:
        raise ContractError("UNKNOWN_MATERIAL", "The model does not contain the specified material.",
                            material_id=unknown[0])
    width, height = map(_rational, model["panel_size"])
    current = seam["points_mm"][0][0]
    target = current if target_x is None else target_x
    if not finite(target) or not 0 < _rational(target) < width:
        raise ContractError("INVALID_REQUEST", "Set target x strictly inside the panel in mm.",
                            panel_width_mm=model["panel_size"][0])
    assignments = {piece["id"]: piece["material_id"] for piece in model["pieces"]}
    left, right = assignments[seam["left_piece"]], assignments[seam["right_piece"]]
    bounds = _nominal_bounds(width, height, left, right, material_max)
    interval, suggestion = None, None
    if bounds is not None:
        low, high = bounds
        interval = {"minimum": str(low), "maximum": str(high),
                    "minimum_inclusive": low > 0, "maximum_inclusive": high < width}
        suggestion = _suggest_position(model, seam["id"], target, width, bounds, material_max, material_ids)
    return {"current_x_mm": current, "target_x_mm": target, "material_max_mm2": material_max,
            "piece_material_ids": assignments, "nominal_range_mm": interval, "suggestion": suggestion}
