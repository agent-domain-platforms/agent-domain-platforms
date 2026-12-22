# SPDX-License-Identifier: Apache-2.0
"""Diagnose connections in extracted straight PDF paths without changing them."""
from collections import defaultdict
from math import dist, isfinite

from shapely import LineString, Point, STRtree, box

from .contract import MAX_SIZE_MM, ContractError
from .pdf_preflight import inspect_pdf


MAX_SEGMENTS = 512
MAX_FINDINGS = 1024


def _segments(report):
    segments = []
    for path in report["closed_outlines"] + report["open_paths"]:
        vertices = path["vertices_mm"]
        ends = vertices[1:] + (vertices[:1] if path["id"].startswith("closed-") else [])
        for ordinal, (start, end) in enumerate(zip(vertices, ends), start=1):
            if len(segments) >= MAX_SEGMENTS:
                raise ContractError("UNSUPPORTED_LINEWORK", "The region exceeds the supported linework segment budget.",
                                    max_segments=MAX_SEGMENTS)
            segments.append({"id": f'{path["id"]}.{ordinal}', "path_id": path["id"],
                             "operation_index": path["operation_index"], "subpath_index": path["subpath_index"],
                             "points_mm": (start, end), "length_mm": dist(start, end)})
    return segments


def _diagnose(segments, near_mm):
    findings = []

    def add(code, segment_ids, **geometry):
        if len(findings) >= MAX_FINDINGS:
            raise ContractError("UNSUPPORTED_LINEWORK", "The region exceeds the supported linework finding budget.",
                                max_findings=MAX_FINDINGS)
        findings.append({"code": code, "segment_ids": segment_ids, **geometry})

    groups = defaultdict(list)
    for row in segments:
        start, end = row["points_mm"]
        if start == end:
            add("ZERO_LENGTH_SEGMENT", [row["id"]], point_mm=start, length_mm=0)
        else:
            groups[tuple(sorted((start, end)))].append(row["id"])

    spans = list(groups)
    ids = list(groups.values())
    # Exact duplicates share a representative so retracing does not hide an open end.
    for span, group in zip(spans, ids):
        if len(group) > 1:
            add("DUPLICATE_SEGMENT", group, points_mm=span, length_mm=dist(*span))
    lines = [LineString(span) for span in spans]
    tree = STRtree(lines)
    incident = defaultdict(list)
    for i, line in enumerate(lines):
        for point in spans[i]:
            incident[point].append(i)
        for j in sorted(tree.query(line, predicate="intersects")):
            if j <= i:
                continue
            shared = line.intersection(lines[j])
            if shared.geom_type == "LineString" and shared.length > 0:
                add("PARTIAL_OVERLAP", ids[i] + ids[j], points_mm=tuple(sorted(shared.coords)),
                    length_mm=shared.length)
            elif shared.geom_type == "Point":
                position = shared.coords[0]
                if position not in spans[i] and position not in spans[j]:
                    add("INTERIOR_CROSSING", ids[i] + ids[j], point_mm=position)

    for position, owners in incident.items():
        if len(owners) != 1:
            continue
        i = owners[0]
        point = Point(position)
        if any(j != i for j in tree.query(point, predicate="intersects")):
            continue  # An endpoint on a segment interior is a connected T.
        x, y = position
        if near_mm > 0:
            search = box(x - near_mm, y - near_mm, x + near_mm, y + near_mm)
            nearest = min(((point.distance(lines[j]), int(j)) for j in tree.query(search) if j != i),
                          default=None)
            if nearest is not None and nearest[0] <= near_mm:
                distance, j = nearest
                projected = lines[j].interpolate(lines[j].project(point))
                add("NEAR_MISS", ids[i] + ids[j], point_mm=position, nearest_point_mm=projected.coords[0],
                    distance_mm=distance)
                continue
        add("DANGLING_ENDPOINT", ids[i], point_mm=position)
    return findings


def inspect_linework(pdf, page, region_mm, scale, near_mm):
    if not isfinite(near_mm) or not 0 <= near_mm <= MAX_SIZE_MM:
        raise ContractError("INVALID_REQUEST", "Set --near-mm to a finite distance from 0 to 1,000,000 mm.")
    if any(abs(value) > MAX_SIZE_MM for value in region_mm):
        raise ContractError("INVALID_REQUEST", "Keep the linework region coordinates within 1,000,000 mm.")
    report = inspect_pdf(pdf, page, region_mm, scale, outline=None, reference_mm=None)
    segments = _segments(report)
    findings = _diagnose(segments, near_mm)
    partial = (not any(row["length_mm"] > 0 for row in segments)
               or bool(report["findings"] or report["reader_warnings"]))
    assessment = "inconclusive" if partial else ("issues_found" if findings else "clear")
    context = {key: report[key] for key in (
        "document_sha256", "page", "units", "origin", "input_scale", "region_mm", "reader_warnings"
    )}
    return {**context, "profile": "straight-vector-pdf-linework-v1", "near_mm": near_mm,
            "coverage": "partial" if partial else "complete", "assessment": assessment,
            "segments": segments, "findings": findings, "source_findings": report["findings"]}
