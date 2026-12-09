# SPDX-License-Identifier: Apache-2.0
"""Input and report contracts for the initial two-rectangle profile."""
from hashlib import sha256
import json
import math
import re

from . import geometry_probe as geometry


PROFILE = "two-rectilinear-pieces-mm-v1"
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


def _shape(condition, message, **details):
    if not condition:
        raise ContractError("UNSUPPORTED_PROFILE", message, profile=PROFILE, **details)


def _point(value):
    return isinstance(value, list) and len(value) == 2 and all(finite(x) for x in value)


def require_profile(model):
    _shape(isinstance(model, dict), "A structured JSON object is required.")
    required = {"units", "panel_size", "pieces", "shared_seams"}
    _shape(required <= model.keys() <= required | {"panel_voids"}, "Unexpected or missing top-level model fields.")
    _shape(model["units"] == "mm", "Explicit mm units are required.")
    size = model["panel_size"]
    _shape(_point(size) and all(0 < value <= MAX_SIZE_MM for value in size), "Set positive finite panel dimensions up to 1,000,000 mm.")
    _shape(model.get("panel_voids", []) == [], "Panel voids are outside this profile.")
    width, height = size
    seams = model["shared_seams"]
    pieces = model["pieces"]
    _shape(isinstance(pieces, list) and len(pieces) == 2, "Exactly two pieces are required.")
    _shape(isinstance(seams, list) and len(seams) == 1, "Exactly one shared seam is required.")
    seam = seams[0]
    _shape(isinstance(seam, dict) and seam.keys() == {"id", "points_mm", "left_piece", "right_piece"}, "Expected one identified shared seam with incidences.")
    _shape(all(identifier(seam[key]) for key in ("id", "left_piece", "right_piece")) and seam["left_piece"] != seam["right_piece"], "Seam and incident IDs must be present and distinct by piece.")
    points = seam["points_mm"]
    _shape(isinstance(points, list) and len(points) == 2 and all(_point(point) for point in points), "A shared seam must have exactly two finite points.")
    seam_x = points[0][0]
    _shape(0 < seam_x < width and all(point[0] == seam_x for point in points) and {point[1] for point in points} == {0, height}, "The seam must be vertical and span the full panel height.")
    bounds = {seam["left_piece"]: (0, seam_x), seam["right_piece"]: (seam_x, width)}
    seen = set()
    for piece in pieces:
        fields = {"id", "material_id", "outer"}
        _shape(isinstance(piece, dict) and fields <= piece.keys() <= fields | {"holes"}, "Expected a numbered piece, material and outside ring.")
        pid = piece["id"]
        _shape(identifier(pid) and pid in bounds and pid not in seen and identifier(piece["material_id"]), "Piece IDs must be unique and match seam incidence. A material ID is required.")
        seen.add(pid)
        _shape(piece.get("holes", []) == [], "Holes are outside this profile.", piece_id=pid)
        ring = piece["outer"]
        _shape(isinstance(ring, list) and len(ring) == 4 and all(_point(point) for point in ring), "Expected four finite vertices and implicit straight ring closure.", piece_id=pid)
        x0, x1 = bounds[pid]
        _shape({tuple(point) for point in ring} == {(x0,0), (x1,0), (x1,height), (x0,height)}, "The pieces must tile the panel on either side of the seam.", piece_id=pid)


def geometry_report(model, material_max, *, material_ids=None):
    require_profile(model)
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
            "profile": PROFILE, "material_max_mm2": material_max}
