# SPDX-License-Identifier: Apache-2.0
"""Symmetric cut guides for full-height vertical shared seams."""
from decimal import Decimal, InvalidOperation, localcontext

from .contract import ContractError


PROFILE = "straight-shared-seam-cut-guide-v1"
STRIP_PROFILE = "three-strip-cut-guide-v1"


def normalize_gap(text):
    try:
        gap = Decimal(text)
    except InvalidOperation:
        gap = Decimal("NaN")
    if not gap.is_finite():
        raise ContractError("INVALID_CUT_GAP", "Supply a finite decimal total gap in mm.")
    if gap.is_zero():
        return "0"
    # Strip trailing zeros without rounding through a Decimal context or a float.
    sign, digits, exponent = gap.as_tuple()
    significant = "".join(map(str, digits)).rstrip("0")
    exponent += len(digits) - len(significant)
    return str(Decimal((sign, digits[:len(significant)], exponent)))


def _coordinate_precision(*numbers):
    # Allow aligned decimal places, an extra place for halving and carry digits.
    return max(value.adjusted() for value in numbers) - min(value.as_tuple().exponent for value in numbers) + 4


def plan(model, gap_mm):
    width, height = (Decimal(str(value)) for value in model["panel_size"])
    seam = model["shared_seams"][0]
    x = Decimal(str(seam["points_mm"][0][0]))
    gap = Decimal(gap_mm)
    with localcontext() as context:
        context.prec = _coordinate_precision(width, x)
        right_width = width - x
        maximum = 2 * min(x, right_width)
        if not 0 <= gap < maximum:
            raise ContractError(
                "INVALID_CUT_GAP", "The total gap must be nonnegative and leave both pieces with positive width.",
                gap_mm=gap_mm, max_gap_mm_exclusive=str(maximum),
                piece_widths_mm={seam["left_piece"]: str(x), seam["right_piece"]: str(right_width)},
            )
        rounding_error = ContractError(
            "CUT_GUIDE_PRECISION", "The requested gap or remaining width disappears at binary64 coordinate precision.",
            gap_mm=gap_mm,
        )
        if gap and not float(gap):
            raise rounding_error
        context.prec = _coordinate_precision(width, x, gap)
        half = gap / 2
        left_edge, right_edge = x - half, x + half

    # The SVG writes exact decimals, but binary64 readers must see positive widths
    # and both nonzero deductions. A match within a fixed tolerance is insufficient.
    left, center, right, outer = map(float, (left_edge, x, right_edge, width))
    if not 0 < left <= center <= right < outer or (gap and not left < center < right):
        raise rounding_error

    bounds = {seam["left_piece"]: (0, left_edge), seam["right_piece"]: (right_edge, width)}
    pieces = []
    for piece in model["pieces"]:
        x0, x1 = bounds[piece["id"]]
        pieces.append({"id": piece["id"], "material_id": piece["material_id"],
                       "outer": [(x0, 0), (x1, 0), (x1, height), (x0, height)]})
    return (width, height), pieces, str(half)


def plan_strips(model, gap_mm_by_seam):
    width, height = (Decimal(str(value)) for value in model["panel_size"])
    seams = model["shared_seams"]
    seam_ids = {seam["id"] for seam in seams}
    if gap_mm_by_seam.keys() != seam_ids:
        raise ContractError("INVALID_CUT_GAP", "Specify one total gap for each shared seam.",
                            expected_seam_ids=sorted(seam_ids), requested_seam_ids=sorted(gap_mm_by_seam))
    gaps = {sid: Decimal(value) for sid, value in gap_mm_by_seam.items()}
    centers = {seam["id"]: Decimal(str(seam["points_mm"][0][0])) for seam in seams}
    for sid, gap in gaps.items():
        if not 0 <= gap < 2 * width:
            raise ContractError("INVALID_CUT_GAP", "The total gap must be nonnegative and leave positive piece widths.",
                                seam_id=sid, gap_mm=gap_mm_by_seam[sid])
        if gap and not float(gap):
            raise ContractError("CUT_GUIDE_PRECISION", "The requested gap disappears at binary64 coordinate precision.",
                                seam_id=sid)
    bounds = {piece["id"]: [Decimal(0), width] for piece in model["pieces"]}
    deductions = {}
    with localcontext() as context:
        context.prec = _coordinate_precision(width, *centers.values(), *gaps.values())
        for seam in seams:
            sid = seam["id"]
            center, half = centers[sid], gaps[sid] / 2
            bounds[seam["left_piece"]][1] = center - half
            bounds[seam["right_piece"]][0] = center + half
            deductions[sid] = str(half)

    for pid, (x0, x1) in bounds.items():
        if x0 >= x1:
            raise ContractError("INVALID_CUT_GAP", "The requested gaps leave a strip with zero or negative width.",
                                piece_id=pid)
        if float(x0) >= float(x1):
            raise ContractError("CUT_GUIDE_PRECISION", "The remaining strip width disappears at binary64 coordinate precision.",
                                piece_id=pid)
    for seam in seams:
        sid = seam["id"]
        left, right = bounds[seam["left_piece"]][1], bounds[seam["right_piece"]][0]
        if gaps[sid] and not float(left) < float(centers[sid]) < float(right):
            raise ContractError("CUT_GUIDE_PRECISION", "The requested gap disappears at binary64 coordinate precision.",
                                seam_id=sid)
    pieces = []
    for piece in model["pieces"]:
        x0, x1 = bounds[piece["id"]]
        pieces.append({"id": piece["id"], "material_id": piece["material_id"],
                       "outer": [(x0, 0), (x1, 0), (x1, height), (x0, height)]})
    return (width, height), pieces, deductions
