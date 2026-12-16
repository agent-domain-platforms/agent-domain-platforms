# SPDX-License-Identifier: Apache-2.0
"""Restricted linear geometry exporters. Adapted from the earlier local probe.

SVG: explicit mm, 1:1 viewBox, own marker, straight closed M/L/Z contours.
DXF: R2010, INSUNITS=4, untransformed LWPOLYLINE and SGPROBE XDATA.
All file writes are exclusive. No source geometry is hidden in metadata.
"""
from pathlib import Path
import json
import math
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
APP = "SGPROBE"


def _fail(code, detail):
    raise ValueError(f"{code}: {detail}")


def _points(points):
    if not isinstance(points, list) or len(points) < 3:
        _fail("INVALID_RING", "at least three vertices required")
    for p in points:
        if len(p) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in p):
            _fail("INVALID_COORDINATE", "finite x/y values required")
    return points


def _validate(model):
    if model.get("units") != "mm":
        _fail("MISSING_OR_UNSUPPORTED_UNITS", "explicit mm required")
    size = model.get("panel_size", [])
    if len(size) != 2 or not all(isinstance(x, (float, int)) and math.isfinite(x) and x > 0 for x in size):
        _fail("INVALID_PANEL_SIZE", "two positive finite dimensions required")
    ids = set()
    for p in model.get("pieces", []):
        pid = p.get("id")
        if not isinstance(pid, str) or not pid or pid in ids:
            _fail("INVALID_PIECE_ID", "unique nonempty string IDs required")
        ids.add(pid)
        _points(p["outer"])
        for hole in p.get("holes", []):
            _points(hole)
    if not ids:
        _fail("EMPTY_MODEL", "at least one piece required")
    for hole in model.get("panel_voids", []):
        _points(hole)


def _float_text(value):
    # repr preserves the exact binary float on independent rereading.
    return repr(float(value))


def _path(ring, number):
    return "M " + " L ".join(f"{number(x)},{number(y)}" for x, y in ring) + " Z"


def _write_svg(size, pieces, path, *, marker, description, metadata, number):
    ET.register_namespace("", SVG_NS)
    width, height = map(number, size)
    root = ET.Element(f"{{{SVG_NS}}}svg", {"width": f"{width}mm", "height": f"{height}mm",
                      "viewBox": f"0 0 {width} {height}", marker: "1"})
    ET.SubElement(root, f"{{{SVG_NS}}}desc").text = description
    ET.SubElement(root, f"{{{SVG_NS}}}metadata").text = json.dumps(metadata, ensure_ascii=True)
    for piece in pieces:
        rings = [piece["outer"], *piece.get("holes", [])]
        ET.SubElement(root, f"{{{SVG_NS}}}path", {
            "id": piece["id"], "data-material-id": str(piece.get("material_id", "")),
            "d": " ".join(_path(ring, number) for ring in rings),
            "fill-rule": "evenodd", "fill": "none", "stroke": "black", "stroke-width": "0.1",
        })
    with Path(path).open("xb") as f:
        ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=True)
    return str(path)


def export_svg(model, path):
    _validate(model)
    return _write_svg(
        model["panel_size"], model["pieces"], path, marker="data-sg-probe", number=_float_text,
        description="Stained glass panel geometry in millimeters. Fabrication suitability requires separate assessment.",
        metadata={"schema": "sg-probe-1", "panel_voids": model.get("panel_voids", []),
                  "shared_seams": model.get("shared_seams", [])},
    )


def export_cut_guide_svg(size, pieces, provenance, path):
    description = "Derived cut outlines in millimeters. The source seam is recorded in metadata."
    if "source_seams" in provenance:
        description = "Derived cut outlines in millimeters. The source seams are recorded in metadata."
    return _write_svg(
        size, pieces, path, marker="data-sg-cut-guide", number=str,
        description=description, metadata=provenance,
    )


def _xdata(entity, data):
    s = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    entity.set_xdata(APP, [(1000, s[i:i+200]) for i in range(0, len(s), 200)])


def export_dxf(model, path):
    import ezdxf
    _validate(model)
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    doc.appids.new(APP)
    msp = doc.modelspace()
    for name in ("SG_PANEL", "SG_PANEL_VOID", "SG_PIECE_OUTER", "SG_PIECE_HOLE", "SG_SEAM"):
        doc.layers.new(name)
    def add(points, layer, data, closed=True):
        ent = msp.add_lwpolyline(points, format="xy", close=closed, dxfattribs={"layer": layer})
        _xdata(ent, data)
    w, h = model["panel_size"]
    add([[0,0],[w,0],[w,h],[0,h]], "SG_PANEL", {"role":"panel", "schema":"sg-probe-1", "panel_size":[w,h]})
    for index, ring in enumerate(model.get("panel_voids", [])):
        add(ring, "SG_PANEL_VOID", {"role":"panel_void", "ring_index":index})
    for order, p in enumerate(model["pieces"]):
        for index, ring in enumerate([p["outer"]]+p.get("holes", [])):
            role = "piece_outer" if index == 0 else "piece_hole"
            add(ring, "SG_PIECE_OUTER" if index == 0 else "SG_PIECE_HOLE", {"role":role,"piece_id":p["id"],"material_id":p.get("material_id", ""),"ring_index":index,"order":order})
    for seam in model.get("shared_seams", []):
        add(seam["points_mm"], "SG_SEAM", {"role":"shared_seam", **{k:v for k,v in seam.items() if k != "points_mm"}}, closed=False)
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        doc.write(f)
    return str(path)
