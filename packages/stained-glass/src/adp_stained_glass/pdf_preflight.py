# SPDX-License-Identifier: Apache-2.0
"""Read straight, painted PDF vector contours without repairing or importing them."""
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
import logging
from math import isfinite

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .contract import PROFILE, ContractError


IDENTITY = (1, 0, 0, 1, 0, 0)
PT_TO_MM = 25.4 / 72
MAX_BYTES = 32 * 1024 * 1024
MAX_OPERATIONS = 100_000
PAINT = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"}
CLOSE_AND_PAINT = {b"s", b"b", b"b*"}
CONTINUATION_COORDINATES = {b"l": 2, b"c": 6, b"v": 4, b"y": 4}


class ReaderWarnings(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def _point(matrix, x, y):
    a, b, c, d, e, f = matrix
    return a*x + c*y + e, b*x + d*y + f


def _concat(ctm, matrix):
    a, b, c, d, e, f = matrix
    a0, b0, c0, d0, _, _ = ctm
    return (a0*a + c0*b, b0*a + d0*b, a0*c + c0*d, b0*c + d0*d, *_point(ctm, e, f))


def _bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _relation(bounds, region):
    x0, y0, x1, y1 = bounds
    rx0, ry0, rx1, ry1 = region
    if x1 < rx0 or y1 < ry0 or x0 > rx1 or y0 > ry1:
        return "outside"
    if rx0 <= x0 <= x1 <= rx1 and ry0 <= y0 <= y1 <= ry1:
        return "inside"
    return "crossing"


@dataclass
class Subpath:
    points: list = field(default_factory=list)
    closed: bool = False
    curved: bool = False


def _trace(page, origin, mm_per_unit, region):
    def millimeters(points):
        converted = [((x-origin[0])*mm_per_unit, (y-origin[1])*mm_per_unit) for x, y in points]
        if any(not all(map(isfinite, point)) for point in converted):
            raise ValueError("nonfinite transformed path coordinates")
        return converted

    matrix = IDENTITY
    stack = []
    clipped = pending_clip = False
    subpaths = []
    output = {"closed_outlines": [], "open_paths": [], "findings": [], "ignored_move_only_count": 0}
    resources = page.get("/Resources")
    resources = resources.get_object() if resources is not None else {}
    xobjects = resources.get("/XObject")
    xobjects = xobjects.get_object() if xobjects is not None else {}
    contents = page.get_contents()
    operations = contents.operations if contents is not None else ()
    if len(operations) > MAX_OPERATIONS:
        raise ContractError("UNSUPPORTED_PDF", "The page exceeds the supported operation budget.")

    for index, (operands, op) in enumerate(operations, start=1):
        if op == b"q":
            stack.append((matrix, clipped))
        elif op == b"Q":
            if not stack:
                raise ValueError("unbalanced graphics-state restore")
            matrix, clipped = stack.pop()
        elif op == b"cm":
            matrix = _concat(matrix, list(map(float, operands)))
        elif op == b"m":
            subpaths.append(Subpath([_point(matrix, *map(float, operands))]))
        elif op == b"re":
            x, y, w, h = map(float, operands)
            points = [(x, y), (x+w, y), (x+w, y+h), (x, y+h)]
            subpaths.append(Subpath([_point(matrix, *point) for point in points], closed=True))
        elif op in CONTINUATION_COORDINATES:
            if not subpaths or subpaths[-1].closed:
                raise ValueError("path continuation after no open subpath")
            values = list(map(float, operands))
            if len(values) != CONTINUATION_COORDINATES[op]:
                raise ValueError("path command has the wrong coordinate count")
            subpaths[-1].points.extend(_point(matrix, x, y) for x, y in zip(values[::2], values[1::2]))
            subpaths[-1].curved |= op != b"l"
        elif op == b"h":
            if not subpaths:
                raise ValueError("closepath without a current subpath")
            subpaths[-1].closed = True
        elif op in (b"W", b"W*"):
            pending_clip = True
        elif op == b"n" or op in PAINT:
            if op in CLOSE_AND_PAINT and subpaths:
                subpaths[-1].closed = True
            if op in PAINT:
                for ordinal, subpath in enumerate(subpaths, start=1):
                    points = millimeters(subpath.points)
                    bounds = _bounds(points)
                    relation = _relation(bounds, region)
                    if relation == "outside":
                        continue
                    source = {"operation_index": index, "subpath_index": ordinal}
                    if len(points) == 1:
                        output["ignored_move_only_count"] += 1
                        continue
                    if len(set(points)) == 1:
                        output["findings"].append({"code": "DEGENERATE_PATH", **source})
                        continue
                    if relation == "crossing" or subpath.curved or clipped:
                        code = ("PATH_CROSSES_REGION" if relation == "crossing" else
                                "CURVED_PATH" if subpath.curved else "CLIPPED_PATH")
                        output["findings"].append({"code": code, "bounds_mm": bounds, **source})
                        continue
                    closed = subpath.closed or points[0] == points[-1]
                    if closed and points[0] == points[-1]:
                        points = points[:-1]
                    if closed and len(set(points)) < 3:
                        output["findings"].append({"code": "DEGENERATE_OUTLINE", **source})
                        continue
                    label = "closed" if closed else "open"
                    rows = output["closed_outlines" if closed else "open_paths"]
                    rows.append({"id": f"{label}-{len(rows)+1}", "vertices_mm": points, "bounds_mm": bounds,
                                 "size_mm": [bounds[2]-bounds[0], bounds[3]-bounds[1]], **source})
            clipped |= pending_clip
            pending_clip = False
            subpaths = []
        elif op in (b"Do", b"INLINE IMAGE"):
            obj = xobjects.get(operands[0]) if op == b"Do" else None
            if op == b"INLINE IMAGE" or (obj is not None and obj.get_object().get("/Subtype") == "/Image"):
                bounds = _bounds(millimeters([_point(matrix, x, y) for x, y in ((0,0), (1,0), (1,1), (0,1))]))
                if _relation(bounds, region) != "outside":
                    output["findings"].append({"code": "IMAGE_IN_REGION", "operation_index": index,
                                               "bounds_mm": bounds})
            else:
                output["findings"].append({"code": "UNINSPECTED_XOBJECT", "operation_index": index})
        elif op == b"sh" or (op in (b"BDC", b"BMC") and operands and operands[0] == "/OC"):
            output["findings"].append({"code": "UNINSPECTED_GRAPHICS", "operation_index": index})
        # Text and graphics styling are outside the geometry report.
    if stack:
        raise ValueError("unbalanced graphics-state save")
    if subpaths:
        output["findings"].append({"code": "UNPAINTED_TRAILING_PATH"})
    return output


def _rectangle(outline):
    points = outline["vertices_mm"]
    x0, y0, x1, y1 = outline["bounds_mm"]
    return (x0 < x1 and y0 < y1 and len(points) == 4
            and set(points) == {(x0, y0), (x1, y0), (x1, y1), (x0, y1)}
            and all((a[0] == b[0]) != (a[1] == b[1]) for a, b in zip(points, points[1:] + points[:1])))


def _profile_fit(output):
    if output["findings"]:
        return "inconclusive"
    outlines = output["closed_outlines"]
    if output["open_paths"] or len(outlines) != 2 or not all(map(_rectangle, outlines)):
        return "outside_profile"
    left, right = sorted((row["bounds_mm"] for row in outlines))
    if left[2] == right[0] and left[1] == right[1] and left[3] == right[3]:
        return "requires_piece_and_material_mapping"
    return "outside_profile"


def inspect_pdf(pdf, page, region_mm, scale, outline, reference_mm):
    if page < 1 or not isfinite(scale) or scale <= 0:
        raise ContractError("INVALID_REQUEST", "Choose a one-based page and a positive finite scale.")
    x0, y0, x1, y1 = region_mm
    if not all(map(isfinite, region_mm)) or not (0 <= x0 < x1 and 0 <= y0 < y1):
        raise ContractError("INVALID_REQUEST", "Set a positive in-page region as X0 Y0 X1 Y1 in mm.")
    if bool(outline) != (reference_mm is not None) or (
        reference_mm is not None and not all(isfinite(n) and n > 0 for n in reference_mm)
    ):
        raise ContractError("INVALID_REQUEST", "Supply --outline and positive finite --reference-mm dimensions together.")
    try:
        if not pdf.is_file():
            raise ContractError("INPUT_READ_FAILED", "Choose a readable local PDF file.")
        with pdf.open("rb") as stream:
            payload = stream.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ContractError("INPUT_READ_FAILED", "The PDF could not be read.", reason=str(exc)) from exc
    if len(payload) > MAX_BYTES:
        raise ContractError("UNSUPPORTED_PDF", "The PDF exceeds the 32 MiB input budget.")
    logger = logging.getLogger("pypdf")
    warnings = ReaderWarnings()
    logger.addHandler(warnings)
    try:
        reader = PdfReader(BytesIO(payload), strict=True)
        if reader.is_encrypted:
            raise ContractError("UNSUPPORTED_PDF", "Encrypted PDFs are outside this profile.")
        if page > len(reader.pages):
            raise ContractError("INVALID_REQUEST", "The requested PDF page does not exist.", pages=len(reader.pages))
        selected = reader.pages[page - 1]
        media, crop = tuple(map(float, selected.mediabox)), tuple(map(float, selected.cropbox))
        if selected.rotation % 360 or crop != media:
            raise ContractError("UNSUPPORTED_PDF", "Use an unrotated page whose crop and media boxes agree.")
        user_unit = float(selected.user_unit)
        mm_per_unit = user_unit * PT_TO_MM * scale
        size = [(media[2]-media[0])*mm_per_unit, (media[3]-media[1])*mm_per_unit]
        if not isfinite(mm_per_unit) or mm_per_unit <= 0 or not all(isfinite(n) and n > 0 for n in size):
            raise ContractError("UNSUPPORTED_PDF", "Physical page dimensions and user-unit scale must be positive and finite.")
        if x1 > size[0] or y1 > size[1]:
            raise ContractError("INVALID_REQUEST", "The requested region extends beyond the selected page.",
                                page_size_mm=size)
        geometry = _trace(selected, media[:2], mm_per_unit, region_mm)
    except (PdfReadError, ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError, RecursionError) as exc:
        raise ContractError("PDF_READ_FAILED", "The selected PDF content could not be read in this profile.",
                            reason=str(exc)) from exc
    finally:
        logger.removeHandler(warnings)

    reference = None
    if outline:
        match = next((row for row in geometry["closed_outlines"] if row["id"] == outline), None)
        if match is None:
            raise ContractError("REFERENCE_NOT_FOUND", "Choose a closed outline ID from this page and region.",
                                available_outlines=[row["id"] for row in geometry["closed_outlines"]])
        reference = {"outline": outline, "reference_mm": reference_mm, "measured_mm": match["size_mm"],
                     "reference_minus_measured_mm": [a-b for a, b in zip(reference_mm, match["size_mm"])]}
    return {"profile": "straight-vector-pdf-preflight-v1", "document_sha256": sha256(payload).hexdigest(),
            "page": page, "units": "mm", "origin": "media_box_lower_left", "page_size_mm": size,
            "region_mm": region_mm, "input_scale": scale, "pdf_user_unit": user_unit, "mm_per_user_unit": mm_per_unit,
            **geometry, "reader_warnings": warnings.messages, "reference": reference,
            "target": {"profile": PROFILE, "fit": "inconclusive" if warnings.messages else _profile_fit(geometry)}}
