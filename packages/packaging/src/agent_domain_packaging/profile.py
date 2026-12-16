"""Admission, candidate editing, rendering and validation for one bounded profile.

Revision identity and artifact ownership belong to the caller's state layer.
These functions never read paths, fetch resources, or mutate committed state.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
import xml.etree.ElementTree as ET

from .ean13 import modules, path_data
from .inspect_svg import NS, NUMBER, scalar, document_nodes, cut_path_geometry, matrix_for, inspect_svg

MAX_SVG_BYTES = 2_000_000
MAX_PDF_BYTES = 20_000_000
MAX_ELEMENTS = 4096
MAX_RENDER_PIXELS = 25_000_000
COMMON = {"id","transform","fill","stroke","stroke-width","stroke-linejoin",
          "stroke-linecap","fill-rule","font-family","font-size","text-anchor","data-type"}
ATTRS = {
    "svg": COMMON | {"width","height","viewBox","version"},
    "g": COMMON,
    "path": COMMON | {"d"},
    "rect": COMMON | {"x","y","width","height","rx","ry"},
    "text": COMMON | {"x","y"},
    "desc": {"id"},
    "title": {"id"},
}


def _ascii(value, label):
    if not isinstance(value,str) or len(value)>1024 or any(ord(c)<32 or ord(c)>126 for c in value):
        raise ValueError(f"{label} requires at most 1024 printable ASCII characters")
    return value


def _number(value, label):
    message = f"{label} requires a finite number"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(message)
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(message) from exc
    if not math.isfinite(number):
        raise ValueError(message)
    return number


def _box(value, label, canvas):
    if not isinstance(value,list) or len(value)!=4:
        raise ValueError(f"{label} requires [x0,y0,x1,y1]")
    values = [_number(v,label) for v in value]
    if not (0<=values[0]<values[2]<=canvas[0] and 0<=values[1]<values[3]<=canvas[1]):
        raise ValueError(f"{label} must be a nonempty region within the canvas")
    return values


def check_spec(spec):
    """Validate the ApprovalSpec v1 profile independently of artwork."""
    try:
        if not isinstance(spec,dict) or spec.get("schema_version")!="1":
            raise ValueError("Only profile schema_version '1' is supported")
        _keys(spec,{"schema_version","synthetic","provenance_note","units","canvas_mm","cut",
                    "safe_inset_mm","copy","barcode","render_dpi","sku"},"profile")
        if "synthetic" in spec and not isinstance(spec["synthetic"],bool):
            raise ValueError("synthetic metadata must be boolean")
        if "provenance_note" in spec and not isinstance(spec["provenance_note"],str):
            raise ValueError("provenance_note metadata must be a string")
        if spec.get("units")!="mm":
            raise ValueError("Profile units must be mm")
        canvas = spec["canvas_mm"]
        if not isinstance(canvas,list) or len(canvas)!=2 or any(not 0<_number(x,"canvas")<=500 for x in canvas):
            raise ValueError("Profile canvas must have two positive dimensions <=500 mm")
        dpi = spec.get("render_dpi",600)
        if isinstance(dpi,bool) or not isinstance(dpi,int) or not 72<=dpi<=600:
            raise ValueError("render_dpi must be an integer from 72 to 600")
        if math.ceil(canvas[0]*dpi/25.4)*math.ceil(canvas[1]*dpi/25.4)>MAX_RENDER_PIXELS:
            raise ValueError("Profile exceeds the raster pixel budget")
        cut = spec["cut"]
        _keys(cut,{"svg_id","pdf_rgb","expected_bbox_mm","tolerance_mm","corner_radius_mm"},"cut")
        _box(cut["expected_bbox_mm"],"cut.expected_bbox_mm",canvas)
        tolerance = _number(cut["tolerance_mm"],"cut.tolerance_mm")
        radius = _number(cut["corner_radius_mm"],"cut.corner_radius_mm")
        inset = _number(spec["safe_inset_mm"],"safe_inset_mm")
        cb = cut["expected_bbox_mm"]
        if not 0<=tolerance<=1 or not 0<radius<=inset or 2*inset>=min(cb[2]-cb[0],cb[3]-cb[1]):
            raise ValueError("Profile requires a nonempty safe rectangle with inset >= positive corner radius")
        color = cut["pdf_rgb"]
        if not isinstance(color,list) or len(color)!=3 or any(not 0<=_number(v,"pdf_rgb")<=1 for v in color):
            raise ValueError("cut.pdf_rgb requires three RGB fractions")
        fields = spec["copy"]
        if not isinstance(fields,list) or not 1<=len(fields)<=16:
            raise ValueError("Profile requires 1..16 copy fields")
        identifiers = [cut["svg_id"]]
        regions = []
        for field in fields:
            _keys(field,{"id","expected","region_mm","min_font_size_mm"},"copy field")
            identifiers.append(field["id"])
            if not _ascii(field["expected"],"Approved copy").strip():
                raise ValueError("Approved copy cannot be empty")
            if "min_font_size_mm" in field:
                minimum = _number(field["min_font_size_mm"], "copy.min_font_size_mm")
                if minimum <= 0:
                    raise ValueError("copy.min_font_size_mm must be greater than zero")
            regions.append(_box(field["region_mm"],"Copy region",canvas))
        barcode = spec["barcode"]
        _keys(barcode,{"id","expected","symbology","region_mm","quiet_zone","template"},"barcode")
        identifiers.append(barcode["id"])
        if barcode["symbology"] != "EAN-13":
            raise ValueError("Only EAN-13 is supported")
        modules(barcode["expected"])
        barcode_region = _box(barcode["region_mm"],"Barcode region",canvas)
        regions.append(barcode_region)
        if "quiet_zone" in barcode:
            zone = barcode["quiet_zone"]
            _keys(zone, {"left_modules", "right_modules"}, "barcode.quiet_zone")
            for side, minimum in (("left", 11), ("right", 7)):
                value = zone[f"{side}_modules"]
                if type(value) is not int or not minimum <= value <= 64:
                    raise ValueError(f"barcode.quiet_zone.{side}_modules requires an integer {minimum}..64")
        if "sku" in spec:
            sku = spec["sku"]
            _keys(sku, {"id", "copy_id"}, "sku")
            if not isinstance(sku["id"], str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", sku["id"]):
                raise ValueError("SKU ID requires 1..32 uppercase alphanumeric, hyphen or underscore characters")
            if not any(field["id"] == sku["copy_id"] and field["expected"] == sku["id"] for field in fields):
                raise ValueError("SKU ID must match the expected text of its declared copy field")
        if "template" in barcode:
            template = barcode["template"]
            _keys(template, {"bars_id", "hri_id", "body_bbox_mm"}, "barcode.template")
            identifiers.extend((template["bars_id"], template["hri_id"]))
            x0, y0, x1, y1 = _box(template["body_bbox_mm"], "barcode.template.body_bbox_mm", canvas)
            if (x0 < barcode_region[0] or y0 < barcode_region[1] or x1 > barcode_region[2]
                    or y1 + (x1 - x0) * 5 / 95 > barcode_region[3]):
                raise ValueError("Declared bars and guard extension must fit the barcode region")
        if any(not isinstance(v,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,127}",v) for v in identifiers):
            raise ValueError("Profile object IDs must be simple ASCII identifiers")
        if len(set(identifiers))!=len(identifiers):
            raise ValueError("Profile object IDs must be unique")
        for i,a in enumerate(regions):
            for b in regions[i+1:]:
                if min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1]):
                    raise ValueError("Copy and barcode regions must not overlap")
    except (KeyError,TypeError,IndexError) as exc:
        raise ValueError(f"Incomplete or invalid label profile: {exc}") from exc


def _keys(value, allowed, name):
    if not isinstance(value,dict):
        raise ValueError(f"{name} must be an object")
    extra = set(value)-allowed
    if extra:
        raise ValueError(f"Unsupported {name} keys: "+", ".join(sorted(str(key) for key in extra)))


def _path_syntax(data):
    """Validate the admitted generic drawing path grammar before rendering."""
    if not data or len(data)>500_000 or re.sub(r"[MmLlHhVvCcSsQqTtAaZz\s,]|"+NUMBER,"",data):
        raise ValueError("Unsupported SVG path data")
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|"+NUMBER,data)
    if not tokens or tokens[0] not in ("M","m"):
        raise ValueError("Drawing path must begin with moveto")
    arities = {"M":2,"L":2,"H":1,"V":1,"C":6,"S":4,"Q":4,"T":2,"A":7}
    i,segments,command = 0,0,None
    while i<len(tokens):
        if tokens[i].isalpha():
            command=tokens[i]
            i+=1
            if command.upper()=="Z":
                command=None
                continue
        if command is None or command.upper() not in arities:
            raise ValueError("Invalid drawing path command")
        count=arities[command.upper()]
        if i+count>len(tokens):
            raise ValueError("Incomplete drawing path command")
        values=[scalar(v) for v in tokens[i:i+count]]
        if command.upper()=="A" and (values[0]<0 or values[1]<0 or values[3] not in (0,1) or values[4] not in (0,1)):
            raise ValueError("Invalid drawing arc radii or flags")
        i+=count
        segments+=1
        if segments>10_000:
            raise ValueError("Drawing path segment budget exceeded")
        if command.upper()=="M":
            command="L" if command=="M" else "l"


def _color(value):
    if value in ("black","white"):
        return (0.,0.,0.) if value=="black" else (1.,1.,1.)
    if re.fullmatch(r"#[0-9a-fA-F]{3}",value):
        value = "#"+"".join(c*2 for c in value[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}",value):
        raise ValueError("Only literal #RGB/#RRGGBB, black, white, or none colors are supported")
    return tuple(int(value[i:i+2],16)/255 for i in (1,3,5))


def _parse(svg_bytes):
    if not isinstance(svg_bytes,bytes) or not 0<len(svg_bytes)<=MAX_SVG_BYTES:
        raise ValueError("SVG must be nonempty bytes within the 2 MB limit")
    try:
        source = svg_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Only UTF-8 SVG is supported") from exc
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?(?!xml\s)",source,re.I):
        raise ValueError("DTD, entities and processing instructions are unsupported")
    try:
        root = ET.fromstring(svg_bytes)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML: {exc}") from exc
    if root.tag!=NS+"svg":
        raise ValueError("Expected an SVG-namespace root")
    elements = list(root.iter())
    if len(elements)>MAX_ELEMENTS:
        raise ValueError("SVG element budget exceeded")

    def walk(node, inherited, depth):
        if depth>32:
            raise ValueError("SVG nesting depth exceeded")
        tag = node.tag.removeprefix(NS)
        if not node.tag.startswith(NS) or tag not in ATTRS or (node is not root and tag=="svg"):
            raise ValueError(f"Unsupported SVG element: {node.tag}; no image, CSS, use, foreignObject, clipping or filters")
        extra = set(node.attrib)-ATTRS[tag]
        if extra:
            raise ValueError("Unsupported SVG attributes: "+", ".join(sorted(extra)))
        attrs = {**inherited,**node.attrib}
        matrix_for(node.get("transform",""))
        if tag in ("text","path","rect","desc","title") and len(node):
            raise ValueError("Leaf SVG objects cannot contain nested content")
        if tag not in ("text","desc","title") and node.text and node.text.strip():
            raise ValueError("Unexpected text outside a text element")
        if node.tail and node.tail.strip():
            raise ValueError("Unexpected text between SVG objects")
        for attr in ("fill","stroke"):
            if attr in node.attrib and node.attrib[attr]!="none":
                _color(node.attrib[attr])
        for attr in ("x","y","width","height","rx","ry","font-size","stroke-width"):
            if attr not in node.attrib or (node is root and attr in ("width","height")):
                continue
            val = scalar(node.attrib[attr])
            if attr in ("width","height","font-size") and val<=0:
                raise ValueError(f"{attr} must be positive")
            if attr in ("rx","ry","stroke-width") and val<0:
                raise ValueError(f"{attr} cannot be negative")
        if attrs.get("font-family","Helvetica") not in ("Helvetica","Helvetica, sans-serif"):
            raise ValueError("Only Helvetica is supported")
        if attrs.get("text-anchor","start") not in ("start","middle","end"):
            raise ValueError("Unsupported text anchor")
        if attrs.get("fill-rule","nonzero") not in ("nonzero","evenodd"):
            raise ValueError("Unsupported fill rule")
        if attrs.get("stroke-linejoin","miter") not in ("miter","round","bevel"):
            raise ValueError("Unsupported line join")
        if attrs.get("stroke-linecap","butt") not in ("butt","round","square"):
            raise ValueError("Unsupported line cap")
        if tag=="text":
            _ascii(node.text or "","SVG text")
            if "font-size" not in attrs:
                raise ValueError("Every text object requires an explicit or inherited font-size")
            if attrs.get("fill","black")=="none":
                raise ValueError("Invisible text with fill=none is outside the admitted profile")
            if attrs.get("stroke","none")!="none" and scalar(attrs.get("stroke-width","1"))>0:
                raise ValueError("Stroked text is outside the semantic text profile")
        if tag=="path":
            data = node.get("d","")
            _path_syntax(data)
        if tag=="rect" and ("width" not in node.attrib or "height" not in node.attrib):
            raise ValueError("Rectangles require width and height")
        for child in node:
            walk(child,attrs,depth+1)
    walk(root,{},0)
    if not root.get("width","").endswith("mm") or not root.get("height","").endswith("mm"):
        raise ValueError("SVG width/height must explicitly use mm")
    width,height,nodes = document_nodes(root)
    if min(width,height)<=0 or max(width,height)>500 or math.ceil(width*600/25.4)*math.ceil(height*600/25.4)>MAX_RENDER_PIXELS:
        raise ValueError("SVG page exceeds supported physical/raster bounds")
    return root,width,height,nodes


def admit(svg_bytes: bytes, spec: dict) -> dict:
    """Reject unsupported structures, while admitting content/position mistakes."""
    check_spec(spec)
    _,width,height,nodes = _parse(svg_bytes)
    cut_id = spec["cut"]["svg_id"]
    if cut_id not in nodes or nodes[cut_id][0].tag!=NS+"path":
        raise ValueError("Declared cut object must exist as one path")
    cut,matrix,attrs = nodes[cut_id]
    cb,radius = cut_path_geometry(cut,matrix)
    if attrs.get("fill","black")!="none" or scalar(attrs.get("stroke-width","1"))<=0:
        raise ValueError("Cut path requires no fill and a positive visible stroke")
    if attrs.get("stroke","none")=="none" or any(abs(a-b)>1e-5 for a,b in zip(_color(attrs["stroke"]),spec["cut"]["pdf_rgb"])):
        raise ValueError("Cut stroke does not match the explicit PDF role color")
    if radius>spec["safe_inset_mm"]+1e-6 or min(cb[2]-cb[0],cb[3]-cb[1])<=2*spec["safe_inset_mm"]:
        raise ValueError("Actual cut cannot support the declared rectangular safe inset")
    observed_copy = []
    for field in spec["copy"]:
        identifier=field["id"]
        if identifier not in nodes:
            observed_copy.append({"id":identifier,"content_kind":"missing","text":None})
            continue
        element,transform,inherited=nodes[identifier]
        if element.tag!=NS+"text":
            observed_copy.append({"id":identifier,"content_kind":"nonsemantic","text":None})
            continue
        anchor_x=scalar(element.get("x","0"))*transform[0]+transform[4]
        anchor_y=scalar(element.get("y","0"))*transform[3]+transform[5]
        observed_copy.append({"id":identifier,"content_kind":"text","text":element.text or "",
                              "x_mm":anchor_x,"y_mm":anchor_y,"anchor":inherited.get("text-anchor","start"),
                              "font_size_mm":scalar(inherited["font-size"])*transform[3]})
    inset=spec["safe_inset_mm"]
    return {"profile":"basic-label-v1","canvas_mm":[width,height],"object_ids":sorted(nodes),
            "copy_fields":observed_copy,"safe_bbox_mm":[cb[0]+inset,cb[1]+inset,cb[2]-inset,cb[3]-inset],
            "barcode_field":{"id":spec["barcode"]["id"],"region_mm":list(spec["barcode"]["region_mm"]),
                             "basis":"external profile declaration; not decoded observation"},
            "cut_bbox_mm":cb,"cut_corner_radius_mm":radius,"source_sha256":hashlib.sha256(svg_bytes).hexdigest()}


def patch_svg(svg_bytes: bytes, spec: dict, field: str, text=None, x=None, y=None,
              font_size_mm=None) -> bytes:
    """Edit one declared semantic field in page millimetres."""
    admit(svg_bytes,spec)
    if field not in {item["id"] for item in spec["copy"]}:
        raise ValueError("Only declared approved-copy fields may be patched")
    root,_,_,nodes = _parse(svg_bytes)
    if field not in nodes or nodes[field][0].tag!=NS+"text":
        raise ValueError("Target is missing or not simple semantic text; no implicit reconstruction")
    node,matrix,attrs = nodes[field]
    if all(value is None for value in (text, x, y, font_size_mm)):
        raise ValueError("Patch must change text, an anchor coordinate, or font size")
    if font_size_mm is not None:
        size = _number(font_size_mm, "font_size_mm")
        if size <= 0:
            raise ValueError("font_size_mm must be greater than zero")
        value = format(size / matrix[3], ".12g")
        local_size = scalar(value)
        if local_size <= 0:
            raise ValueError("font_size_mm is outside the supported SVG numeric range")
        # Override the target only, including when the previous size was inherited.
        if local_size != scalar(attrs["font-size"]):
            node.set("font-size", value)
        elif text is None and x is None and y is None:
            return svg_bytes
    if text is not None:
        node.text = _ascii(text,"Replacement text")
    if x is not None:
        node.set("x",format((_number(x,"x")-matrix[4])/matrix[0],".12g"))
    if y is not None:
        node.set("y",format((_number(y,"y")-matrix[5])/matrix[3],".12g"))
    candidate = _serialize(root)
    admit(candidate,spec)
    return candidate


def _serialize(root):
    ET.register_namespace("", NS[1:-1])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def derive_svg(svg_bytes, spec):
    """Replace only declared copy, a canonical bar path and its readable digits."""
    admit(svg_bytes, spec)
    barcode = spec["barcode"]
    if "sku" not in spec or "template" not in barcode:
        raise ValueError("SKU generation requires sku and barcode.template declarations")
    root, _, _, nodes = _parse(svg_bytes)
    template = barcode["template"]
    try:
        group = nodes[barcode["id"]][0]
        bars, matrix, attrs = nodes[template["bars_id"]]
        hri = nodes[template["hri_id"]][0]
        copy = [(nodes[field["id"]][0], field["expected"]) for field in spec["copy"]]
    except KeyError as exc:
        raise ValueError(f"Declared SKU template object is missing: {exc}") from exc
    if (group.tag != NS + "g" or list(group) != [bars, hri]
            or bars.tag != NS + "path" or hri.tag != NS + "text"
            or tuple(matrix) != (1, 0, 0, 1, 0, 0)
            or attrs.get("fill-rule", "nonzero") != "nonzero"
            or attrs.get("stroke", "none") != "none"
            or _color(attrs.get("fill", "black")) != (0, 0, 0)):
        raise ValueError("SKU template requires an untransformed solid black bar path and one text child")
    body = template["body_bbox_mm"]
    if bars.get("d") != path_data(hri.text or "", body):
        raise ValueError("Declared SKU bar path does not match canonical template geometry and readable digits")
    if any(node.tag != NS + "text" for node, _ in copy):
        raise ValueError("Every declared SKU copy node must be a simple editable text field")
    changed = []
    for node, expected in copy:
        if node.text != expected:
            node.text = expected
            changed.append(node.get("id"))
    if hri.text != barcode["expected"]:
        hri.text = barcode["expected"]
        bars.set("d", path_data(hri.text, body))
        changed.extend((bars.get("id"), hri.get("id")))
    if not changed:
        raise ValueError("The requested SKU does not change the template")
    candidate = _serialize(root)
    admit(candidate, spec)
    return candidate, changed


def render_svg(svg_bytes: bytes) -> bytes:
    """Render only the whitelisted self-contained input, with stable PDF metadata."""
    _parse(svg_bytes)
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPDF
    from reportlab.pdfgen.canvas import Canvas
    drawing = svg2rlg(io.BytesIO(svg_bytes))
    if drawing is None:
        raise ValueError("Renderer did not produce a drawing")
    stream = io.BytesIO()
    canvas = Canvas(stream,pagesize=(drawing.width,drawing.height),pageCompression=1,invariant=1,pdfVersion=(1,4))
    canvas.setTitle("Bounded label artifact")
    canvas.setAuthor("")
    canvas.setCreator("agent-domain-packaging")
    renderPDF.draw(drawing,canvas,0,0)
    canvas.showPage()
    canvas.save()
    return stream.getvalue()


def validate_pair(svg_bytes: bytes, pdf_bytes: bytes, spec: dict) -> dict:
    """Inspect source and actual PDF; state binding must be supplied by the caller."""
    admit(svg_bytes,spec)
    if not isinstance(pdf_bytes,bytes) or not 0<len(pdf_bytes)<=MAX_PDF_BYTES:
        raise ValueError("PDF must be nonempty bytes within the 20 MB limit")
    from .inspect_pdf import inspect_pdf
    from .visibility_gate import pdf_visibility
    source = inspect_svg(svg_bytes,spec)
    output = inspect_pdf(pdf_bytes,spec)
    visibility = pdf_visibility(pdf_bytes,spec["copy"],dpi=min(spec.get("render_dpi",600),300))
    issues = []
    for origin,report in (("svg",source),("pdf",output),("visibility",visibility)):
        issues.extend({**item,"origin":origin} for item in report["issues"])
    levels = {item["severity"] for item in issues}
    status = "fail" if "error" in levels else "unknown" if "unknown" in levels else "pass"
    return {"status":status,"issues":issues,"svg":source,"pdf":output,"visibility":visibility,
            "source_sha256":hashlib.sha256(svg_bytes).hexdigest(),"pdf_sha256":hashlib.sha256(pdf_bytes).hexdigest(),
            "binding":"Caller must bind these exact hashes to the candidate revision and profile",
            "limitations":["Limited SVG/PDF profile only","No physical print grade, PDF/X or color/ICC certification",
                           "Semantic text and conservative pixel visibility checks do not prove general visual legibility"]}
