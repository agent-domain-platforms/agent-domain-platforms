"""Read-only reconciliation of two explicit text-PDF cutting table layouts."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import re
import zlib

from .audit import derive_tables
from .contract import QuiltError, digest, ref

MAX_PDF_BYTES = 8 * 1024 * 1024
MAX_PAGES = 32
ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}"
PIPE_HEADER = ["size", "piece", "fabric", "count", "width (in)", "length (in)"]
COLUMN_HEADER = ["piece", "fabric", "count", "width", "length"]


def _pipe_cells(text):
    return [cell.strip() for cell in text.split("|")]


def _column_cells(text):
    return re.split(r" {2,}", text.strip())


def _source(line, page, text):
    return {"page": page, "line": line, "text": text}


def _hold(source, code, **context):
    return {"status": "held", "code": code, "source": source, **context}


def _page_rows(text, number):
    lines = [_source(index, number, raw) for index, raw in enumerate(text.splitlines(), 1) if raw.strip()]
    if not lines:
        return [_hold({"page": number}, "no_text_layer")]

    first = lines[0]
    first_cells = [cell.casefold() for cell in _pipe_cells(first["text"])]
    if first_cells == PIPE_HEADER:
        layout, header, body, context = "pipe", lines[:1], lines[1:], None
    else:
        size = re.fullmatch(rf"Size:\s*({ID})", first["text"].strip(), re.IGNORECASE)
        if not size:
            code = "header_or_size_unresolved"
            if len(first_cells) == 6 and first_cells[:4] == PIPE_HEADER[:4]:
                code = "unit_unresolved"
            return [_hold(first, code)]
        if len(lines) < 2 or lines[1]["text"].strip().casefold() != "units: in":
            return [_hold(lines[1] if len(lines) >= 2 else first, "unit_unresolved")]
        if len(lines) < 3 or [cell.casefold() for cell in _column_cells(lines[2]["text"])] != COLUMN_HEADER:
            return [_hold(lines[2] if len(lines) >= 3 else first, "header_unresolved")]
        layout, header, body, context = "columns", lines[:3], lines[3:], size.group(1)
    if not body:
        return [_hold(header[-1], "no_cut_rows", header=header)]

    # A second section on the same page could silently change a later row's size
    # or units. Require the reviewer to handle that entire page manually.
    for source in body:
        raw = source["text"].strip().casefold()
        if (re.match(r"^(?:size|units)\s*:", raw)
                or re.match(r"^(?:size|piece)\s*(?:\|| {2,})", raw)):
            return [_hold(source, "multiple_or_ambiguous_headers", header=header)]

    result = []
    for source in body:
        cells = _pipe_cells(source["text"]) if layout == "pipe" else [context, *_column_cells(source["text"])]
        if len(cells) != 6 or not all(re.fullmatch(ID, value or "") for value in cells[:3]):
            result.append(_hold(source, "row_unresolved", header=header))
            continue
        result.append({"source": source, "header": header, "layout": layout, "cells": cells})
    return result


def _ticks(text):
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8}|/[0-9]{1,8}| [0-9]{1,8}/[0-9]{1,8})?", text):
        raise ValueError("Unrecognized inch measurement")
    ticks = sum(Fraction(part) for part in text.split()) * 8
    if ticks <= 0 or ticks.denominator != 1:
        raise ValueError("Measurements must be positive multiples of one eighth of an inch")
    return int(ticks)


def _compare(parsed, expected, duplicates):
    size, piece, fabric, count, width, length = parsed.pop("cells")
    key = (size, piece)
    identity = {"size_id": size, "piece": piece}
    if duplicates[key] > 1:
        return {**parsed, **identity, "status": "held", "code": "duplicate_row"}
    if key not in expected:
        code = "size_unresolved" if size not in {size_id for size_id, _ in expected} else "piece_unresolved"
        return {**parsed, **identity, "status": "held", "code": code}
    try:
        if not re.fullmatch(r"[0-9]{1,9}", count) or int(count) < 1:
            raise ValueError("Count must be a positive integer")
        observed = {"fabric_id": fabric, "count": int(count), "width": _ticks(width), "length": _ticks(length)}
    except (ValueError, ZeroDivisionError):
        return {**parsed, **identity, "status": "held", "code": "quantity_or_measurement_unresolved"}
    reference = expected[key]
    differences = [
        {"field": field, "expected": reference[field], "observed": observed[field]}
        for field in observed if observed[field] != reference[field]
    ]
    return {**parsed, **identity, "observed": observed,
            "status": "mismatch" if differences else "match", "differences": differences}


def review_pdf(data, pattern):
    """Compare extracted rows to the pattern's derived cuts without creating state."""
    if len(data) > MAX_PDF_BYTES or not data.startswith(b"%PDF-"):
        raise QuiltError("invalid_pdf", "Expected a PDF of at most 8 MiB.")
    derived = derive_tables(pattern)
    if not derived["valid"]:
        raise QuiltError("reference_unusable", "Reference geometry or fabric constraints failed.",
                         findings=derived["findings"])
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:
        raise QuiltError("pdf_dependency_missing", "Install agent-domain-quilting[pdf] to review PDF files.") from exc

    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise QuiltError("encrypted_pdf", "Review requires an unencrypted PDF.")
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise QuiltError("invalid_pdf", "Review requires 1–32 pages.")
        rows = []
        for number, page in enumerate(reader.pages, 1):
            if page.rotation % 360:
                rows.append(_hold({"page": number}, "rotated_page"))
                continue
            text = page.extract_text(extraction_mode="layout")
            rows.extend(_page_rows(text, number))
    except QuiltError:
        raise
    except (PdfReadError, ValueError, TypeError, KeyError, IndexError, RecursionError, zlib.error) as exc:
        raise QuiltError("invalid_pdf", "The PDF text could not be read.") from exc

    expected = {
        (table["size_id"], row["piece"]): row
        for table in derived["tables"]
        for row in table["cuts"]
    }
    duplicates = Counter(tuple(row["cells"][:2]) for row in rows if "cells" in row)
    results = [_compare(row, expected, duplicates) if "cells" in row else row for row in rows]
    reviewed = {(row["size_id"], row["piece"]) for row in results if row["status"] != "held"}
    report = {
        "pdf_sha256": sha256(data).hexdigest(),
        "pattern_sha256": digest(pattern),
        "units": pattern["units"],
        "rows": results,
        "missing_rows": [
            {"size_id": size, "piece": piece} for size, piece in sorted(expected.keys() - reviewed)
        ],
        "requires_review": True,
    }
    return {"review": ref("pdfreview", report), **report}
