# SPDX-License-Identifier: Apache-2.0
"""Conservative digital quiet-zone measurement for the bounded PDF profile."""

import math

from .ean13 import modules

# Each dark/light module must have measurable interior pixels. Inspect only
# complete raster cells within a side strip; its two boundaries can each cost
# less than one pixel column. This is a digital check at the declared DPI.
MIN_PIXELS_PER_MODULE = 4
WHITE_MIN = 250
BLACK_MAX = 32


def measure(image, pixel_scale, decoded_bbox, orientation, paths, barcode):
    """Locate the bars with the final PDF vector bounds and verify in its raster."""
    region = barcode["region_mm"]
    box_tolerance = 2 / pixel_scale
    if orientation != 0 or decoded_bbox[0] >= decoded_bbox[2]:
        raise ValueError("An upright horizontal EAN-13 symbol is required")

    candidates = [
        rec["bbox_mm"] for rec in paths
        if rec["filled"] and not rec["stroked"] and max(rec["fill"]) == 0
        and all(abs(rec["bbox_mm"][i] - decoded_bbox[i]) <= box_tolerance for i in (0, 2))
        and region[1] <= rec["bbox_mm"][1] < rec["bbox_mm"][3] <= region[3]
        and rec["bbox_mm"][1] - box_tolerance <= decoded_bbox[1]
        and decoded_bbox[3] <= rec["bbox_mm"][3] + box_tolerance
    ]
    if len(candidates) != 1:
        raise ValueError("Cannot locate one matching black bar path in the final PDF")

    x0, y0, x1, y1 = candidates[0]
    if not (0 <= x0 < x1 <= image.width / pixel_scale and 0 <= y0 < y1 <= image.height / pixel_scale):
        raise ValueError("The matched bar path is outside the rendered page")
    module_mm = (x1 - x0) / 95
    module_pixels = module_mm * pixel_scale
    height_pixels = (y1 - y0) * pixel_scale
    if module_pixels < MIN_PIXELS_PER_MODULE or height_pixels < 12:
        raise ValueError("Rendered bars are too small to measure at the approved raster resolution")

    # The decoder supplies a location, not certified edges. Confirm the
    # physical PDF path against the actual contrast and module layout before
    # treating those coordinates as bar edges.
    expected = modules(barcode["expected"])
    for fraction in (0.2, 0.4, 0.6):
        row = math.floor((y0 + (y1 - y0) * fraction) * pixel_scale)
        for index, bit in enumerate(expected):
            column = math.floor(x0 * pixel_scale + (index + 0.5) * module_pixels)
            rgb = image.getpixel((column, row))
            if (bit == "1" and max(rgb) > BLACK_MAX) or (bit == "0" and min(rgb) < WHITE_MIN):
                raise ValueError("Black-on-white EAN-13 module geometry could not be verified in the rendered PDF")

    rule = barcode["quiet_zone"]
    zones = {
        "left": [x0 - rule["left_modules"] * module_mm, y0, x0, y1],
        "right": [x1, y0, x1 + rule["right_modules"] * module_mm, y1],
    }
    sides = {}
    for side, bounds in zones.items():
        if (bounds[0] < region[0] - 1e-5 or bounds[2] > region[2] + 1e-5
                or bounds[0] < 0 or bounds[2] * pixel_scale > image.width):
            raise ValueError(f"The declared barcode region does not contain the complete {side} quiet zone")
        px0, py0 = (math.ceil(v * pixel_scale) for v in bounds[:2])
        px1, py1 = (math.floor(v * pixel_scale) for v in bounds[2:])
        with image.crop((px0, py0, px1, py1)) as band:
            with band.point(lambda channel: 255 if channel < WHITE_MIN else 0) as mask:
                ink = mask.getbbox()
        sides[side] = {
            "required_modules": rule[f"{side}_modules"],
            "required_mm": rule[f"{side}_modules"] * module_mm,
            "required_bbox_mm": bounds,
            "intrusion_bbox_mm": ([((px0 if i % 2 == 0 else py0) + value) / pixel_scale
                                   for i, value in enumerate(ink)] if ink else None),
        }
    return {"bar_bbox_mm": [x0, y0, x1, y1], "module_width_mm": module_mm,
            "pixel_size_mm": 1 / pixel_scale, "sides": sides}
