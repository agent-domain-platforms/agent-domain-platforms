# SPDX-License-Identifier: Apache-2.0
"""Symmetric cut guides for one full-height vertical shared seam."""
from decimal import Decimal, InvalidOperation, localcontext

from .contract import ContractError


PROFILE = "straight-shared-seam-cut-guide-v1"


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
