# SPDX-License-Identifier: Apache-2.0
"""Read-only geometry check for one rectangular label grid and print offset."""

from decimal import Decimal, DecimalException
from functools import partial
from itertools import combinations
import json

from .approval import unique_object
from .state import Rejected, digest, identifier


CONTRACT = "sheet-layout-v1"
MAX_SPEC_BYTES = 16_000
MAX_LABELS = 256
MAX_MM = 10_000
MM_STEP = Decimal("0.001")
KEYS = {"schema_version", "sheet_size_mm", "label_size_mm", "rows", "columns", "pitch_mm",
        "margins_mm", "artwork_insets_mm", "printable_bbox_mm", "offset_mm"}


def _measurements(spec, key, count):
    values = spec[key]
    if not isinstance(values, list) or len(values) != count:
        raise ValueError(f"{key} requires {count} measurements in mm")
    integer_micrometres = []
    for item in values:
        if type(item) not in (int, Decimal):
            raise ValueError(f"{key} requires JSON numbers")
        number = Decimal(item)
        if not number.is_finite() or not -MAX_MM <= number <= MAX_MM:
            raise ValueError(f"{key} requires finite measurements within +/-{MAX_MM} mm")
        precise = number.quantize(MM_STEP)
        if number != precise:
            raise ValueError(f"{key} requires measurements in increments of 0.001 mm")
        integer_micrometres.append(int(precise * 1000))
    return integer_micrometres


def _mm(values):
    return [value / 1000 for value in values]


def _outside(box, region):
    x0, y0, x1, y1 = box
    left, top, right, bottom = region
    return [side for side, outside in zip(("left", "top", "right", "bottom"),
            (x0 < left, y0 < top, x1 > right, y1 > bottom)) if outside]


def _overlaps(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def _check(spec):
    if not isinstance(spec, dict) or spec.keys() != KEYS or spec["schema_version"] != "1":
        raise ValueError("Sheet spec requires schema_version '1' and exactly the documented keys")
    rows, columns = spec["rows"], spec["columns"]
    if (type(rows) is not int or type(columns) is not int or rows < 1 or columns < 1
            or rows * columns > MAX_LABELS):
        raise ValueError(f"rows and columns require positive integers with at most {MAX_LABELS} labels")
    width, height = _measurements(spec, "sheet_size_mm", 2)
    label_w, label_h = _measurements(spec, "label_size_mm", 2)
    pitch_x, pitch_y = _measurements(spec, "pitch_mm", 2)
    left, top, right, bottom = _measurements(spec, "margins_mm", 4)
    inset_l, inset_t, inset_r, inset_b = _measurements(spec, "artwork_insets_mm", 4)
    print_box = _measurements(spec, "printable_bbox_mm", 4)
    offset_x, offset_y = _measurements(spec, "offset_mm", 2)
    if min(width, height, label_w, label_h, pitch_x, pitch_y) <= 0:
        raise ValueError("Sheet size, label size and pitch must be positive")
    if min(left, top, right, bottom) < 0 or left + right >= width or top + bottom >= height:
        raise ValueError("margins_mm must leave a positive rectangle inside the sheet")
    if min(inset_l, inset_t, inset_r, inset_b) < 0 or inset_l + inset_r >= label_w or inset_t + inset_b >= label_h:
        raise ValueError("artwork_insets_mm must leave a positive rectangle inside each label slot")
    p_left, p_top, p_right, p_bottom = print_box
    if not (0 <= p_left < p_right <= width and 0 <= p_top < p_bottom <= height):
        raise ValueError("printable_bbox_mm must be a positive rectangle inside the sheet")

    margin_box = [left, top, width - right, height - bottom]
    allowed = [max(left, p_left), max(top, p_top), min(width - right, p_right), min(height - bottom, p_bottom)]
    placements, boxes, slots = [], [], []
    for row in range(1, rows + 1):
        for column in range(1, columns + 1):
            x = left + (column - 1) * pitch_x
            y = top + (row - 1) * pitch_y
            slot = [x, y, x + label_w, y + label_h]
            box = [x + inset_l + offset_x, y + inset_t + offset_y,
                   x + label_w - inset_r + offset_x, y + label_h - inset_b + offset_y]
            slots.append(slot)
            boxes.append(box)
            placements.append({"id": f"r{row}c{column}", "row": row, "column": column,
                               "slot_bbox_mm": _mm(slot), "artwork_bbox_mm": _mm(box),
                               "printable_clip_sides": _outside(box, print_box), "slot_clip_sides": _outside(box, slot),
                               "margin_violation_sides": _outside(box, margin_box),
                               "slot_margin_violation_sides": _outside(slot, margin_box),
                               "artwork_overlap_with": [], "slot_overlap_with": []})
    for i, j in combinations(range(len(boxes)), 2):
        for neighbours, rectangles in (("artwork_overlap_with", boxes), ("slot_overlap_with", slots)):
            if _overlaps(rectangles[i], rectangles[j]):
                placements[i][neighbours].append(placements[j]["id"])
                placements[j][neighbours].append(placements[i]["id"])

    clipped = sum(bool(item["printable_clip_sides"]) for item in placements)
    slot_clipped = sum(bool(item["slot_clip_sides"]) for item in placements)
    outside_margins = sum(bool(item["margin_violation_sides"]) for item in placements)
    slots_outside_margins = sum(bool(item["slot_margin_violation_sides"]) for item in placements)
    overlapping = sum(bool(item["artwork_overlap_with"]) for item in placements)
    slots_overlapping = sum(bool(item["slot_overlap_with"]) for item in placements)
    x_min = max(allowed[0] - boxes[0][0], -inset_l - offset_x)
    y_min = max(allowed[1] - boxes[0][1], -inset_t - offset_y)
    x_max = min(allowed[2] - boxes[-1][2], inset_r - offset_x)
    y_max = min(allowed[3] - boxes[-1][3], inset_b - offset_y)
    reasons = []
    if x_min > x_max or y_min > y_max:
        reasons.append("GRID_EXCEEDS_SHEET_OR_SLOT_LIMITS")
    if overlapping:
        reasons.append("LABELS_OVERLAP")
    if slots_overlapping:
        reasons.append("SLOTS_OVERLAP")
    if slots_outside_margins:
        reasons.append("SLOTS_EXCEED_MARGINS")
    correction = {"possible": not reasons, "reason_codes": reasons, "delta_x_range_mm": None,
                  "delta_y_range_mm": None, "nearest_delta_mm": None}
    if not reasons:
        correction.update(delta_x_range_mm=_mm([x_min, x_max]), delta_y_range_mm=_mm([y_min, y_max]),
                          nearest_delta_mm=_mm([min(max(0, x_min), x_max), min(max(0, y_min), y_max)]))
    return {"status": "fail" if reasons or clipped or slot_clipped or outside_margins else "pass",
            "commit_eligible": False, "coordinate_system": "top-left-mm", "offset_mm": _mm([offset_x, offset_y]),
            "printable_bbox_mm": _mm(print_box), "margin_bbox_mm": _mm(margin_box),
            "allowed_bbox_mm": _mm(allowed) if allowed[0] < allowed[2] and allowed[1] < allowed[3] else None,
            "counts": {"labels": len(placements), "printable_clipped": clipped, "slot_clipped": slot_clipped,
                       "artwork_outside_margins": outside_margins, "slots_outside_margins": slots_outside_margins,
                       "overlapping_artworks": overlapping, "overlapping_slots": slots_overlapping},
            "placements": placements, "correction": correction}


def check_sheet_layout(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_SPEC_BYTES + 1)
    except OSError as exc:
        raise Rejected("SHEET_SPEC_READ_ERROR", "Cannot read the sheet layout specification") from exc
    if len(raw) > MAX_SPEC_BYTES:
        raise Rejected("UNSUPPORTED_INPUT", f"Sheet spec exceeds the {MAX_SPEC_BYTES}-byte input limit")
    try:
        spec = json.loads(raw, parse_float=Decimal, parse_constant=Decimal,
                          object_pairs_hook=partial(unique_object, document="sheet layout"))
        result = _check(spec)
    except (ValueError, DecimalException, RecursionError) as exc:
        raise Rejected("UNSUPPORTED_INPUT", f"Invalid sheet spec: {exc}") from exc
    spec_sha = digest(raw)
    return {"contract": CONTRACT, "sheet_check_id": identifier("sheet", CONTRACT, spec_sha),
            "sheet_spec_sha256": spec_sha, **result}
