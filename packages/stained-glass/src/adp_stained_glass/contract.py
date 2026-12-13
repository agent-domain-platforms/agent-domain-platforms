# SPDX-License-Identifier: Apache-2.0
"""Input and report contracts for rectangular strip profiles."""
from functools import partial
from hashlib import sha256
import json
import math
import re

from . import geometry_probe as geometry


PROFILE = "two-rectilinear-pieces-mm-v1"
SPLIT_PROFILE = "three-vertical-rectangles-mm-v1"
ID = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}\Z")
MAX_SIZE_MM = 1_000_000.0
AREA_TOL = 1e-7


class ContractError(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.error = {"code": code, "message": message, "details": details}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode("ascii")).hexdigest()


def finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def identifier(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def _shape(condition, message, *, profile, **details):
    if not condition:
        raise ContractError("UNSUPPORTED_PROFILE", message, profile=profile, **details)


def _point(value):
    return isinstance(value, list) and len(value) == 2 and all(finite(x) for x in value)


def require_profile(model, profile=PROFILE):
    shape = partial(_shape, profile=profile)
    shape(profile in (PROFILE, SPLIT_PROFILE), "Unknown panel profile.")
    shape(isinstance(model, dict), "A structured JSON object is required.")
    required = {"units", "panel_size", "pieces", "shared_seams"}
    shape(required <= model.keys() <= required | {"panel_voids"}, "Unexpected or missing top-level model fields.")
    shape(model["units"] == "mm", "Explicit mm units are required.")
    size = model["panel_size"]
    shape(_point(size) and all(0 < value <= MAX_SIZE_MM for value in size), "Set positive finite panel dimensions up to 1,000,000 mm.")
    shape(model.get("panel_voids", []) == [], "Panel voids are outside this profile.")
    width, height = size
    seams = model["shared_seams"]
    pieces = model["pieces"]
    count = 2 if profile == PROFILE else 3
    shape(isinstance(pieces, list) and len(pieces) == count, f"Exactly {count} pieces are required.")
    shape(isinstance(seams, list) and len(seams) == count - 1, f"Exactly {count - 1} shared seams are required.")
    bounds = {}
    for piece in pieces:
        fields = {"id", "material_id", "outer"}
        shape(isinstance(piece, dict) and fields <= piece.keys() <= fields | {"holes"}, "Expected a numbered piece, material and outside ring.")
        pid = piece["id"]
        shape(identifier(pid) and pid not in bounds and identifier(piece["material_id"]),
              "Piece IDs must be unique and every piece requires a material ID.")
        shape(piece.get("holes", []) == [], "Holes are outside this profile.", piece_id=pid)
        ring = piece["outer"]
        shape(isinstance(ring, list) and len(ring) == 4 and all(_point(point) for point in ring),
              "Expected four finite vertices and implicit straight ring closure.", piece_id=pid)
        xs = [point[0] for point in ring]
        x0, x1 = min(xs), max(xs)
        shape(0 <= x0 < x1 <= width and {tuple(point) for point in ring} ==
              {(x0, 0), (x1, 0), (x1, height), (x0, height)},
              "Every piece must be a positive full-height rectangle inside the panel.", piece_id=pid)
        bounds[pid] = x0, x1

    left_to_right = sorted(bounds, key=bounds.__getitem__)
    expected_seams = set()
    shape(bounds[left_to_right[0]][0] == 0 and bounds[left_to_right[-1]][1] == width,
          "The rectangle strips must cover the panel width.")
    for left, right in zip(left_to_right, left_to_right[1:]):
        seam_x = bounds[left][1]
        shape(seam_x == bounds[right][0], "Adjacent strips must meet without a gap or overlap.")
        expected_seams.add((left, right, seam_x))
    seam_ids = set()
    for seam in seams:
        shape(isinstance(seam, dict) and seam.keys() == {"id", "points_mm", "left_piece", "right_piece"},
              "Expected an identified shared seam with incidences.")
        shape(all(identifier(seam[key]) for key in ("id", "left_piece", "right_piece")) and seam["id"] not in seam_ids,
              "Use unique seam IDs and valid incident IDs.")
        points = seam["points_mm"]
        shape(isinstance(points, list) and len(points) == 2 and all(_point(point) for point in points),
              "A shared seam must have exactly two finite points.")
        seam_x = points[0][0]
        match = seam["left_piece"], seam["right_piece"], seam_x
        shape(points[1][0] == seam_x and {point[1] for point in points} == {0, height} and match in expected_seams,
              "A shared seam must match the common full-height boundary of its incident strips.")
        expected_seams.remove(match)
        seam_ids.add(seam["id"])


def geometry_report(model, material_max, *, material_ids=None, profile=PROFILE):
    require_profile(model, profile)
    report = geometry.validate_model(model, {"coverage_mode": "panel"})
    violations = list(report["errors"])
    measured = report["metrics"]["material_areas_mm2"]
    assigned = {piece["material_id"] for piece in model["pieces"]}
    known = set(material_ids) if material_ids is not None else assigned
    for material in sorted(known - assigned):
        measured[material] = 0.0
    for material, maximum in sorted(material_max.items()):
        if material not in known:
            raise ContractError("UNKNOWN_MATERIAL", "The model does not contain the specified material.", material_id=material)
        if material in measured and measured[material] > maximum + AREA_TOL:
            violations.append({"code": "MATERIAL_AREA_LIMIT", "material_id": material,
                               "area_mm2": measured[material], "maximum_mm2": maximum})
    return {"valid": not violations, "violations": violations, "metrics": report["metrics"],
            "profile": profile, "material_max_mm2": material_max}
