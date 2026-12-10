"""Geometry and semantic text checks for the explicitly admitted SVG profile.

No OCR, production approval, color management, or arbitrary SVG interpretation.
All coordinates returned here are millimetres from the page's top left.
"""
from __future__ import annotations

import hashlib
import math
import re
import xml.etree.ElementTree as ET

NUMBER = r"[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?"
NS = "{http://www.w3.org/2000/svg}"
IDENTITY = (1., 0., 0., 1., 0., 0.)


def scalar(value):
    if not re.fullmatch(NUMBER, str(value).strip()):
        raise ValueError(f"Unsupported scalar: {value!r}; use one numeric SVG user unit")
    value = float(value)
    if not math.isfinite(value) or abs(value) > 1_000_000:
        raise ValueError("Nonfinite or excessive coordinate")
    return value


def matrix_mul(a, b):
    aa, ab, ac, ad, ae, af = a
    ba, bb, bc, bd, be, bf = b
    return (aa*ba+ac*bb, ab*ba+ad*bb, aa*bc+ac*bd, ab*bc+ad*bd,
            aa*be+ac*bf+ae, ab*be+ad*bf+af)


def matrix_for(value):
    matrix = IDENTITY
    matches = list(re.finditer(r"(translate|scale)\s*\(([^)]*)\)", value))
    previous = 0
    for match in matches:
        if value[previous:match.start()].strip():
            raise ValueError("Only translate and positive uniform scale transforms supported")
        args = match.group(2).replace(",", " ").split()
        if len(args) not in (1, 2):
            raise ValueError("Invalid transform argument count")
        nums = [scalar(arg) for arg in args]
        if match.group(1) == "translate":
            current = (1., 0., 0., 1., nums[0], nums[1] if len(nums) == 2 else 0.)
        else:
            sy = nums[1] if len(nums) == 2 else nums[0]
            if nums[0] <= 0 or abs(nums[0]-sy) > 1e-10:
                raise ValueError("Only positive uniform scaling is supported")
            current = (nums[0], 0., 0., sy, 0., 0.)
        matrix = matrix_mul(matrix, current)
        previous = match.end()
    if value[previous:].strip():
        raise ValueError("Only translate and positive uniform scale transforms supported")
    return matrix


def point(matrix, x, y):
    return [matrix[0]*x+matrix[2]*y+matrix[4], matrix[1]*x+matrix[3]*y+matrix[5]]


def bounds(points):
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def transformed_box(matrix, rect):
    return bounds([point(matrix, rect[0], rect[1]), point(matrix, rect[2], rect[1]),
                   point(matrix, rect[2], rect[3]), point(matrix, rect[0], rect[3])])


def document_nodes(root):
    width = scalar(root.attrib["width"][:-2])
    height = scalar(root.attrib["height"][:-2])
    vb = [scalar(v) for v in root.attrib["viewBox"].replace(",", " ").split()]
    if len(vb) != 4 or min(width, height, vb[2], vb[3]) <= 0:
        raise ValueError("Positive mm dimensions and four-number viewBox required")
    if abs(width/vb[2]-height/vb[3]) > 1e-9:
        raise ValueError("Only uniformly scaled viewBox is supported")
    base = (width/vb[2], 0., 0., height/vb[3], -vb[0]*width/vb[2], -vb[1]*height/vb[3])
    nodes = {}

    def walk(node, matrix, inherited):
        matrix = matrix_mul(matrix, matrix_for(node.get("transform", "")))
        if any(not math.isfinite(v) or abs(v)>1e9 for v in matrix) or min(matrix[0],matrix[3])<=0:
            raise ValueError("Composed transform is outside the supported numeric bounds")
        attrs = {**inherited, **node.attrib}
        if node.get("id"):
            if node.attrib["id"] in nodes:
                raise ValueError("Duplicate SVG id: " + node.attrib["id"])
            nodes[node.attrib["id"]] = (node, matrix, attrs)
        for child in node:
            walk(child, matrix, attrs)

    walk(root, base, {})
    return width, height, nodes


def cut_path_geometry(path, matrix):
    """Accept exactly one axis-aligned, four-line/four-quarter-arc rectangle."""
    data = path.get("d", "")
    if re.sub(r"[MLAZ\s,]|"+NUMBER, "", data):
        raise ValueError("Cut path requires explicit absolute M/L/A/Z commands")
    tokens = re.findall(r"[MLAZ]|"+NUMBER, data)
    points, segments, radii, sweeps = [], [], [], []
    i = 0
    while i < len(tokens):
        command = tokens[i]
        i += 1
        if command not in ("M", "L", "A", "Z"):
            raise ValueError("Implicit cut path commands are unsupported")
        arity = {"M": 2, "L": 2, "A": 7, "Z": 0}[command]
        if i+arity > len(tokens):
            raise ValueError("Incomplete cut command")
        values = [scalar(v) for v in tokens[i:i+arity]]
        i += arity
        if command == "M":
            if points:
                raise ValueError("Multiple cut subpaths are unsupported")
            points.append(values)
        elif command == "L":
            if not points:
                raise ValueError("Cut path must start with M")
            points.append(values)
            segments.append("L")
        elif command == "A":
            if not points:
                raise ValueError("Cut path must start with M")
            rx, ry, rotation, large, sweep, x, y = values
            if rx <= 0 or abs(rx-ry) > 1e-7 or rotation != 0 or large != 0 or sweep not in (0, 1):
                raise ValueError("Only small circular quarter arcs are supported")
            if abs(abs(x-points[-1][0])-rx) > 1e-6 or abs(abs(y-points[-1][1])-rx) > 1e-6:
                raise ValueError("Cut arc must be a quarter circle")
            radii.append(rx)
            sweeps.append(sweep)
            points.append([x, y])
            segments.append("A")
        elif not points or math.dist(points[0], points[-1]) > 1e-6 or i != len(tokens):
            raise ValueError("Z must follow an explicitly closed cut contour")
    if len(points) != 9 or segments.count("L") != 4 or segments.count("A") != 4:
        raise ValueError("Cut must contain exactly four lines and four arcs")
    if math.dist(points[0], points[-1]) > 1e-6 or max(radii)-min(radii) > 1e-6:
        raise ValueError("Cut must be closed with equal corner radii")
    x0, y0, x1, y1 = bounds(points)
    radius = radii[0]
    if min(x1-x0, y1-y0) <= 2*radius:
        raise ValueError("Degenerate rounded rectangle")
    ring = [[x0+radius,y0],[x1-radius,y0],[x1,y0+radius],[x1,y1-radius],
            [x1-radius,y1],[x0+radius,y1],[x0,y1-radius],[x0,y0+radius]]
    matched = False
    for direction in (1, -1):
        for start in range(8):
            candidate = [ring[(start+direction*j) % 8] for j in range(9)]
            if all(math.dist(a,b) < 1e-5 for a,b in zip(points,candidate)):
                correct = ["L" if abs(a[0]-b[0]) < 1e-6 or abs(a[1]-b[1]) < 1e-6 else "A"
                           for a,b in zip(candidate,candidate[1:])]
                matched = segments == correct and all(s == (1 if direction == 1 else 0) for s in sweeps)
                if matched:
                    break
        if matched:
            break
    if not matched:
        raise ValueError("Cut contour does not trace one rounded rectangle")
    if matrix[0] <= 0 or abs(matrix[0]-matrix[3]) > 1e-7 or matrix[1] or matrix[2]:
        raise ValueError("Unsupported cut transform")
    return bounds([point(matrix,*p) for p in points]), radius*matrix[0]


def inspect_svg(svg_bytes: bytes, spec: dict) -> dict:
    from reportlab.pdfbase import pdfmetrics

    result = {"format":"SVG", "input_sha256":hashlib.sha256(svg_bytes).hexdigest(),
              "status":"pass", "issues":[], "observations":{},
              "coordinate_system":"mm; top-left; bbox=[x0,y0,x1,y1]"}

    def issue(code, identifier, bbox, expected, observed, severity="error"):
        result["issues"].append({"code":code,"severity":severity,"element_id":identifier,
                                 "bbox_mm":bbox,"expected":expected,"observed":observed,
                                 "evidence":"SVG structure and explicit external profile"})
    try:
        root = ET.fromstring(svg_bytes)
        width, height, nodes = document_nodes(root)
        cut_id = spec["cut"]["svg_id"]
        cut, matrix, _ = nodes[cut_id]
        cb, radius = cut_path_geometry(cut, matrix)
        tol = spec["cut"]["tolerance_mm"]
        expected = spec["cut"]["expected_bbox_mm"]
        inset = spec["safe_inset_mm"]
        safe = [cb[0]+inset,cb[1]+inset,cb[2]-inset,cb[3]-inset]
        result["observations"].update({"page_bbox_mm":[0,0,width,height],"cut_bbox_mm":cb,
                                      "cut_corner_radius_mm":radius,"safe_bbox_mm":safe})
        if any(abs(a-b)>tol for a,b in zip(cb,expected)):
            issue("CUT_DIMENSIONS",cut_id,cb,expected,cb)
        if any(abs(a-b)>tol for a,b in zip([width,height],spec["canvas_mm"])):
            issue("PAGE_DIMENSIONS",None,[0,0,width,height],spec["canvas_mm"],[width,height])
        if abs(radius-spec["cut"]["corner_radius_mm"])>tol:
            issue("CUT_DIMENSIONS",cut_id,cb,{"corner_radius_mm":spec["cut"]["corner_radius_mm"]},{"corner_radius_mm":radius})
        for field in spec["copy"]:
            identifier = field["id"]
            if identifier not in nodes:
                issue("COPY_MISSING",identifier,field["region_mm"],field["expected"],None)
                continue
            node,matrix,attrs = nodes[identifier]
            if node.tag != NS+"text" or len(node):
                issue("CONTENT_UNVERIFIABLE",identifier,field["region_mm"],field["expected"],"No simple semantic text", "unknown")
                continue
            value = (node.text or "").strip()
            size = scalar(attrs["font-size"])
            effective_font_size_mm = size * matrix[3]
            x,y = scalar(node.get("x","0")),scalar(node.get("y","0"))
            advance = pdfmetrics.stringWidth(value,"Helvetica",size)
            ascent,descent = pdfmetrics.getAscentDescent("Helvetica",size)
            anchor = attrs.get("text-anchor","start")
            x -= advance/2 if anchor == "middle" else advance if anchor == "end" else 0
            box = transformed_box(matrix,[x,y-ascent,x+advance,y-descent])
            result["observations"].setdefault("text",[]).append({"id":identifier,"text":value,"bbox_mm":box,
                "font_size_mm":effective_font_size_mm,
                "geometry_basis":"Helvetica advance/ascent/descent, not optical glyph outlines"})
            if value != field["expected"]:
                issue("COPY_MISMATCH",identifier,box,field["expected"],value)
            if box[0]<safe[0]-tol or box[1]<safe[1]-tol or box[2]>safe[2]+tol or box[3]>safe[3]+tol:
                issue("TEXT_UNSAFE",identifier,box,{"inside_bbox_mm":safe},box)
            minimum = field.get("min_font_size_mm")
            if minimum is not None and effective_font_size_mm + 1e-9 < minimum:
                issue("FONT_TOO_SMALL", identifier, box, {"min_font_size_mm": minimum},
                      {"font_size_mm": effective_font_size_mm})
    except Exception as exc:
        issue("UNSUPPORTED_INPUT",None,None,"Admitted bounded SVG",str(exc),"unknown")
    levels = {item["severity"] for item in result["issues"]}
    result["status"] = "fail" if "error" in levels else "unknown" if "unknown" in levels else "pass"
    return result
