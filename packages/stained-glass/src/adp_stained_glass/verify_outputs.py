# SPDX-License-Identifier: Apache-2.0
"""Independent, stdlib-only re-reading of the released profile's SVG/DXF.

No Shapely, ezdxf, geometry_probe or io_probe imports. Expected geometry comes
from original/analytically derived model coordinates, never exporter metadata.
Supported output subset: explicit-mm SVG M/L/Z paths and closed, zero-bulge
DXF LWPOLYLINE entities. This verifies numeric serialization, not cuttability.
"""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import math
import json
import re
import xml.etree.ElementTree as ET

TOL = 1e-6
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
TOKEN = re.compile(r"[MLZmlz]|" + NUMBER)
GUIDE_POINT = rf"({NUMBER}),({NUMBER})"
GUIDE_PATH = re.compile(rf"M {GUIDE_POINT} L {GUIDE_POINT} L {GUIDE_POINT} L {GUIDE_POINT} Z", re.ASCII)
GUIDE_NUMBER = re.compile(NUMBER, re.ASCII)
DXF_INTEGER = re.compile(r"[+-]?[0-9]+")
SVG = "{http://www.w3.org/2000/svg}"

def _near(a,b):
    return math.isclose(float(a),float(b),rel_tol=0,abs_tol=TOL)

def _ring(points):
    p=[(float(x),float(y)) for x,y in points]
    # Tolerance is for comparison, not topology. A close vertex is still a vertex.
    if p and p[0] == p[-1]:
        p=p[:-1]
    if len(p)<3 or any(not math.isfinite(v) for q in p for v in q):
        raise ValueError('ring needs at least three finite coordinate pairs')
    return p

def _area(points):
    p=_ring(points)
    x,y=p[0]
    p=[(a-x,b-y) for a,b in p]
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1])))/2

def _same_ring(a,b, *, exact=False):
    a,b=_ring(a),_ring(b)
    if len(a)!=len(b): return False
    for candidate in (b,list(reversed(b))):
        for shift in range(len(candidate)):
            rotated = candidate[shift:] + candidate[:shift]
            if exact and a == rotated:
                return True
            if not exact and all(_near(p[0],q[0]) and _near(p[1],q[1]) for p,q in zip(a,rotated)):
                return True
    return False

def _bbox(rings):
    pts=[p for r in rings for p in r]
    if not pts: return None
    return [min(p[0] for p in pts),min(p[1] for p in pts),max(p[0] for p in pts),max(p[1] for p in pts)]

def _expected(model):
    if model.get('units')!='mm': raise ValueError('expected model lacks explicit mm units')
    rows=[]
    ids=[]
    for piece in model['pieces']:
        ids.append(str(piece['id']))
        rows.append({'piece_id':str(piece['id']),'material':piece.get('material_id'),'role':'outer','points':_ring(piece['outer'])})
        for i,hole in enumerate(piece.get('holes',[])):
            rows.append({'piece_id':str(piece['id']),'material':piece.get('material_id'),'role':'hole','hole_index':i,'points':_ring(hole)})
    if len(set(ids))!=len(ids): raise ValueError('expected model has duplicate piece IDs')
    return rows

def _match_rows(actual,expected,errors):
    unmatched=list(range(len(expected)))
    actual_net=0.0
    piece_areas={}
    material_areas={}
    for row in actual:
        # Round-trip coordinates distinguish neighboring rings that both fit
        # within tolerance. Fall back to tolerance only if no exact ring exists.
        matches=[i for i in unmatched if _same_ring(row['points'],expected[i]['points'],exact=True)]
        if not matches:
            matches=[i for i in unmatched if _same_ring(row['points'],expected[i]['points'])]
        if len(matches)!=1:
            errors.append('output contour does not uniquely match an expected coordinate ring')
            continue
        idx=matches[0]; unmatched.remove(idx); exp=expected[idx]
        signed=_area(row['points'])*(1 if exp['role']=='outer' else -1)
        actual_net+=signed
        piece_areas[exp['piece_id']]=piece_areas.get(exp['piece_id'],0.0)+signed
        material=row.get('material')
        if isinstance(material,str):
            material_areas[material]=material_areas.get(material,0.0)+signed
        if row.get('piece_id') is not None and str(row['piece_id'])!=exp['piece_id']:
            errors.append('piece ID does not agree with its contour coordinates')
        if row.get('role') is not None and row['role']!=exp['role']:
            errors.append('shell/hole role does not agree with its contour coordinates')
        if row.get('material') is not None and row['material']!=exp['material']:
            errors.append('material does not agree with its contour coordinates')
    if unmatched: errors.append(f'{len(unmatched)} expected contours missing')
    if len(actual)!=len(expected): errors.append('contour count differs')
    exp_net=sum(_area(r['points'])*(1 if r['role']=='outer' else -1) for r in expected)
    if not _near(actual_net,exp_net): errors.append('net area differs')
    actual_box=_bbox([r['points'] for r in actual])
    expected_box=_bbox([r['points'] for r in expected])
    if actual_box is None or not all(_near(a,b) for a,b in zip(actual_box,expected_box)):
        errors.append('geometry bounding box differs')
    return {'contour_count':len(actual),'expected_contour_count':len(expected),'net_area_mm2':actual_net,'expected_net_area_mm2':exp_net,'piece_areas_mm2':piece_areas,'material_areas_mm2':material_areas,'bbox_mm':actual_box,'expected_bbox_mm':expected_box,'coordinate_tolerance_mm':TOL}

def _parse_path(text):
    tokens=[]; pos=0
    for m in TOKEN.finditer(text):
        if text[pos:m.start()].strip(' ,\t\r\n'):
            raise ValueError('unsupported SVG path command or syntax')
        tokens.append(m.group()); pos=m.end()
    if text[pos:].strip(' ,\t\r\n'):
        raise ValueError('unsupported SVG path suffix')
    rings=[]; points=None; command=None; i=0
    while i<len(tokens):
        token=tokens[i]
        if token in 'MLZmlz':
            i+=1
            if token not in ('M','L','Z'): raise ValueError('relative SVG path commands unsupported')
            command=token
            if command=='Z':
                if points is None: raise ValueError('close without open contour')
                rings.append(_ring(points)); points=None; command=None
                continue
        if command not in ('M','L') or i+1>=len(tokens): raise ValueError('malformed SVG coordinate sequence')
        try: p=(float(tokens[i]),float(tokens[i+1]))
        except ValueError as e: raise ValueError('path command where coordinate expected') from e
        i+=2
        if command=='M':
            if points is not None: raise ValueError('unclosed SVG contour before move')
            points=[p]; command='L'
        else:
            if points is None: raise ValueError('line without move')
            points.append(p)
    if points is not None: raise ValueError('SVG contour is not explicitly closed')
    if not rings: raise ValueError('SVG path has no closed rings')
    return rings

def verify_svg(path,expected_model):
    errors=[]; metrics={}
    try:
        expected=_expected(expected_model)
        root=ET.parse(Path(path)).getroot()
        if root.tag!='{http://www.w3.org/2000/svg}svg': errors.append('not a namespace-qualified SVG root')
        dims=[]
        for key,value in zip(('width','height'),expected_model['panel_size']):
            match=re.fullmatch(r'\s*('+NUMBER+r')mm\s*',root.get(key,''))
            if not match:
                errors.append(f'{key} is not explicitly mm'); dims.append(None)
            else:
                dims.append(float(match.group(1)))
                if not _near(dims[-1],value): errors.append(f'{key} differs from expected physical dimension')
        view=[float(x) for x in re.split(r'[ ,]+',root.get('viewBox','').strip()) if x]
        if len(view)!=4 or not all(_near(a,b) for a,b in zip(view,[0,0,*expected_model['panel_size']])):
            errors.append('viewBox scale differs from expected one coordinate unit per mm')
        actual=[]; ids=[]
        for element in root.iter():
            local=element.tag.split('}')[-1]
            if 'transform' in element.attrib: errors.append('SVG transform unsupported by independent verifier')
            if local in ('rect','polygon','polyline','circle','ellipse','line','image','use','script','foreignObject'):
                errors.append('unexpected rendered SVG element '+local)
            if local!='path': continue
            pid=element.get('id'); ids.append(pid)
            if pid is None: errors.append('SVG piece path has no id')
            material=element.get('data-material-id',element.get('data-material'))
            if material is None: errors.append('SVG piece path has no material metadata')
            rings=_parse_path(element.get('d',''))
            for i,ring in enumerate(rings):
                actual.append({'points':ring,'piece_id':pid,'material':material,'role':'outer' if i==0 else 'hole'})
            if len(rings)>1 and element.get('fill-rule')!='evenodd':
                errors.append('multi-ring SVG path lacks evenodd hole semantics')
        if len(ids)!=len(set(ids)): errors.append('duplicate piece path IDs')
        if set(ids)!={r['piece_id'] for r in expected}: errors.append('piece path IDs differ from source model')
        metadata = root.findall('{http://www.w3.org/2000/svg}metadata')
        if len(metadata) != 1:
            errors.append('expected one SVG metadata element')
        else:
            recorded = json.loads(metadata[0].text or '{}')
            if recorded.get('schema') != 'sg-probe-1':
                errors.append('SVG metadata schema differs')
            for field in ('panel_voids', 'shared_seams'):
                if recorded.get(field) != expected_model.get(field, []):
                    errors.append('SVG metadata differs for ' + field)
        metrics=_match_rows(actual,expected,errors)
        metrics.update({'physical_dimensions_mm':dims,'viewBox':view,'piece_path_count':len(ids),'reader':'stdlib_XML_and_independent_MLZ_parser'})
    except Exception as e:
        errors.append(f'{type(e).__name__}: {e}')
    return {'ok':not errors,'errors':errors,'metrics':metrics}

def _cut_guide_bounds(path):
    match = GUIDE_PATH.fullmatch(path.get("d", ""))
    if match is None:
        raise ValueError("guide needs one explicitly closed, four-vertex M/L/Z contour per piece")
    coordinates = list(map(Fraction, match.groups()))
    points = list(zip(coordinates[::2], coordinates[1::2]))
    xs, ys = zip(*points)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if (x0 == x1 or y0 == y1
            or set(points) != {(x0, y0), (x0, y1), (x1, y0), (x1, y1)}
            or any((a[0] == b[0]) == (a[1] == b[1]) for a, b in zip(points, points[1:] + points[:1]))):
        raise ValueError("guide contour is not a positive axis-aligned rectangle")
    return x0, x1, y0, y1


def _read_cut_guide(path, width, height, materials):
    root = ET.parse(Path(path)).getroot()
    if root.tag != SVG + "svg" or root.get("data-sg-cut-guide") != "1":
        raise ValueError("missing cut-guide SVG root or marker")
    for name, expected in (("width", width), ("height", height)):
        match = re.fullmatch(rf"({NUMBER})mm", root.get(name, ""), flags=re.ASCII)
        if match is None or Fraction(match.group(1)) != expected:
            raise ValueError(f"guide {name} differs from the source dimension in mm")
    view = root.get("viewBox", "").split()
    if (len(view) != 4 or any(GUIDE_NUMBER.fullmatch(token) is None for token in view)
            or list(map(Fraction, view)) != [0, 0, width, height]):
        raise ValueError("guide viewBox differs from the source's 1:1 mm coordinates")
    children = list(root)
    expected_elements = {SVG + "desc": 1, SVG + "metadata": 1, SVG + "path": len(materials)}
    if (Counter(node.tag for node in children) != Counter(expected_elements)
            or any("transform" in node.attrib or "style" in node.attrib for node in root.iter())
            or any(len(node) for node in children)):
        raise ValueError("unexpected guide elements or presentation transforms")
    metadata = json.loads(root.findtext(SVG + "metadata"))
    if not isinstance(metadata, dict):
        raise ValueError("guide provenance must be a JSON object")
    bounds = {}
    for element in root.findall(SVG + "path"):
        piece_id = element.get("id")
        if piece_id in bounds or piece_id not in materials or element.get("data-material-id") != materials[piece_id]:
            raise ValueError("guide contour ID or material does not match the source")
        bounds[piece_id] = _cut_guide_bounds(element)
    return metadata, bounds


def _cut_guide_area_metrics(bounds, materials, expected_area, omitted_area):
    piece_areas = {pid: (x1 - x0) * (y1 - y0) for pid, (x0, x1, y0, y1) in bounds.items()}
    area = sum(piece_areas.values())
    if area != expected_area:
        raise ValueError("guide net area differs from source panel less the gap strip area")
    material_areas = Counter()
    for pid, value in piece_areas.items():
        material_areas[materials[pid]] += value
    return {
        "reader": "stdlib-xml-rational-cut-guide-v1",
        "piece_areas_mm2": {pid: float(value) for pid, value in piece_areas.items()},
        "material_areas_mm2": {mid: float(value) for mid, value in material_areas.items()},
        "net_area_mm2": float(area), "strip_area_mm2": float(omitted_area),
    }


def verify_cut_guide_svg(path, model, *, revision, model_hash, profile, gap_mm):
    """Match exact SVG decimals to the source and request using rational arithmetic."""
    try:
        width, height = (Fraction(str(n)) for n in model["panel_size"])
        seam = model["shared_seams"][0]
        center = Fraction(str(seam["points_mm"][0][0]))
        gap = Fraction(gap_mm)
        if model["units"] != "mm" or not 0 <= gap < 2 * min(center, width - center):
            raise ValueError("source or requested gap is outside the guide profile")
        left_id, right_id = seam["left_piece"], seam["right_piece"]
        materials = {piece["id"]: piece["material_id"] for piece in model["pieces"]}
        metadata, bounds = _read_cut_guide(path, width, height, materials)
        expected_metadata = {
            "artifact_kind": "cut_guide", "guide_profile": profile, "units": "mm",
            "revision": revision, "model_hash": model_hash, "parameters": {"gap_mm": gap_mm},
            "source_seam": seam, "piece_material_ids": materials,
        }
        deduction = metadata.pop("deduction_per_piece_mm")
        if (not isinstance(deduction, str) or GUIDE_NUMBER.fullmatch(deduction) is None
                or Fraction(deduction) != gap / 2):
            raise ValueError("guide deduction metadata differs from the request")
        if metadata != expected_metadata:
            raise ValueError("guide provenance does not match the source revision and requested gap")

        left_min, left_edge, left_bottom, left_top = bounds[left_id]
        right_edge, right_max, right_bottom, right_top = bounds[right_id]
        if (left_min, right_max, left_bottom, right_bottom, left_top, right_top) != (0, width, 0, 0, height, height):
            raise ValueError("guide contour does not preserve the source outer boundaries")
        measured_gap = right_edge - left_edge
        if measured_gap != gap or left_edge + right_edge != 2 * center:
            raise ValueError("guide coordinates do not yield the requested symmetric gap")
        left, middle, right, outer = map(float, (left_edge, center, right_edge, width))
        if not 0 < left <= middle <= right < outer or (gap and not left < middle < right):
            raise ValueError("serialized guide width or gap vanishes at binary64 precision")

        metrics = _cut_guide_area_metrics(bounds, materials, (width - gap) * height, measured_gap * height)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, ZeroDivisionError, ET.ParseError) as exc:
        return {"ok": False, "errors": [str(exc)], "metrics": {}}
    return {"ok": True, "errors": [], "metrics": metrics}


def verify_strip_cut_guide_svg(path, model, *, revision, model_hash, profile, gap_mm_by_seam):
    """Verify both gaps from the actual facing edges and independent source geometry."""
    try:
        width, height = (Fraction(str(n)) for n in model["panel_size"])
        seams = model["shared_seams"]
        if model["units"] != "mm" or len(model["pieces"]) != 3 or len(seams) != 2:
            raise ValueError("expected three source strips in mm")
        if gap_mm_by_seam.keys() != {seam["id"] for seam in seams}:
            raise ValueError("requested gaps must match source seam IDs")
        gaps = {sid: Fraction(value) for sid, value in gap_mm_by_seam.items()}
        materials = {piece["id"]: piece["material_id"] for piece in model["pieces"]}
        metadata, bounds = _read_cut_guide(path, width, height, materials)
        deductions = metadata.pop("deduction_per_side_mm_by_seam")
        if (not isinstance(deductions, dict) or deductions.keys() != gaps.keys()
                or any(not isinstance(value, str) or GUIDE_NUMBER.fullmatch(value) is None
                       or Fraction(value) != gaps[sid] / 2 for sid, value in deductions.items())):
            raise ValueError("guide deduction metadata differs from the requested gaps")
        if metadata != {
            "artifact_kind": "cut_guide", "guide_profile": profile, "units": "mm",
            "revision": revision, "model_hash": model_hash, "parameters": {"gap_mm_by_seam": gap_mm_by_seam},
            "source_seams": seams, "piece_material_ids": materials,
        }:
            raise ValueError("guide provenance does not match the source revision and requested gaps")

        left_incident = {seam["left_piece"] for seam in seams}
        right_incident = {seam["right_piece"] for seam in seams}
        for pid, (x0, x1, y0, y1) in bounds.items():
            if ((y0, y1) != (0, height) or not 0 <= x0 < x1 <= width
                    or (pid not in right_incident and x0 != 0) or (pid not in left_incident and x1 != width)):
                raise ValueError("guide contour does not preserve the source outer boundaries")
            if float(x0) >= float(x1):
                raise ValueError("serialized guide strip width vanishes at binary64 precision")
        measured = {}
        for seam in seams:
            sid = seam["id"]
            center = Fraction(str(seam["points_mm"][0][0]))
            left_edge, right_edge = bounds[seam["left_piece"]][1], bounds[seam["right_piece"]][0]
            gap = right_edge - left_edge
            if gap < 0 or gap != gaps[sid] or left_edge + right_edge != 2 * center:
                raise ValueError("guide coordinates do not yield the requested symmetric seam gaps")
            if gap and not float(left_edge) < float(center) < float(right_edge):
                raise ValueError("serialized guide gap vanishes at binary64 precision")
            measured[sid] = gap
        metrics = _cut_guide_area_metrics(bounds, materials, (width - sum(gaps.values())) * height,
                                          sum(measured.values()) * height)
        metrics["gap_mm_by_seam"] = {sid: float(gap) for sid, gap in measured.items()}
    except (OSError, ValueError, TypeError, KeyError, OverflowError, ZeroDivisionError, ET.ParseError) as exc:
        return {"ok": False, "errors": [str(exc)], "metrics": {}}
    return {"ok": True, "errors": [], "metrics": metrics}


def _dxf_pairs(path):
    text=Path(path).read_text(encoding='utf-8-sig')
    lines=text.splitlines()
    if len(lines)%2: raise ValueError('DXF has an odd number of group-code/value lines')
    pairs = []
    for i in range(0, len(lines), 2):
        tag = lines[i].strip()
        if not DXF_INTEGER.fullmatch(tag):
            raise ValueError('DXF group code must be an integer')
        pairs.append((int(tag), lines[i+1].strip()))
    return pairs

def verify_dxf(path,expected_model):
    errors=[]; metrics={}
    try:
        expected=_expected(expected_model); pairs=_dxf_pairs(path)
        section=None; entities=[]; current=None; insunits=None
        unit_declarations = []
        i=0
        while i<len(pairs):
            code,value=pairs[i]
            if code==0 and value=='SECTION':
                if i+1>=len(pairs) or pairs[i+1][0]!=2: raise ValueError('bad DXF section')
                section=pairs[i+1][1]; i+=2; continue
            if code==0 and value=='ENDSEC':
                if current is not None: entities.append(current); current=None
                section=None; i+=1; continue
            if section=='HEADER' and code==9 and value=='$INSUNITS':
                unit_declarations.append(pairs[i+1] if i+1<len(pairs) else None)
            if section=='ENTITIES':
                if code==0:
                    if current is not None: entities.append(current)
                    current={'type':value,'pairs':[]}
                elif current is not None: current['pairs'].append((code,value))
            i+=1
        if len(unit_declarations) != 1:
            errors.append('expected exactly one DXF HEADER $INSUNITS declaration')
        else:
            pair = unit_declarations[0]
            if pair is None or pair[0] != 70:
                errors.append('DXF $INSUNITS must use group code 70')
            elif not DXF_INTEGER.fullmatch(pair[1]):
                errors.append('DXF $INSUNITS value must be an integer')
            else:
                insunits = int(pair[1])
                if insunits != 4:
                    errors.append('DXF $INSUNITS is not explicitly millimeters (4)')
        actual=[]; panel_count=0; void_rows=[]; seam_ids=[]
        for entity in entities:
            if entity['type']!='LWPOLYLINE':
                errors.append('unsupported DXF entity '+entity['type']); continue
            ps=entity['pairs']; flags=int(next((v for c,v in ps if c==70),'0'))
            if any(c==42 and not _near(float(v),0) for c,v in ps): errors.append('nonzero DXF bulge unsupported')
            if any(c==38 and not _near(float(v),0) for c,v in ps): errors.append('nonzero DXF elevation unsupported')
            points=[]; x=None
            for c,v in ps:
                if c==10:
                    if x is not None: raise ValueError('DXF vertex missing y')
                    x=float(v)
                elif c==20:
                    if x is None: raise ValueError('DXF vertex missing x')
                    points.append((x,float(v))); x=None
            if x is not None: raise ValueError('DXF last vertex missing y')
            count=int(next((v for c,v in ps if c==90),'-1'))
            if count!=len(points): errors.append('DXF vertex count differs from coordinates')
            chunks=[]; in_probe=False
            for c,v in ps:
                if c==1001: in_probe=(v=='SGPROBE')
                elif c==1000 and in_probe: chunks.append(v)
            if not chunks:
                errors.append('DXF entity lacks SGPROBE role metadata'); continue
            meta=json.loads(''.join(chunks)); role=meta.get('role')
            if role!='shared_seam' and not flags&1:
                errors.append('DXF contour is not explicitly closed')
            if role=='panel':
                panel_count+=1; w,h=expected_model['panel_size']
                if not _same_ring(points,[(0,0),(w,0),(w,h),(0,h)]): errors.append('DXF panel contour dimensions differ')
                if not all(_near(a,b) for a,b in zip(meta.get('panel_size',[]),[w,h])) or len(meta.get('panel_size',[]))!=2:
                    errors.append('DXF panel metadata dimensions differ')
            elif role=='panel_void':
                void_rows.append(_ring(points))
            elif role=='shared_seam':
                seam_id=meta.get('id'); seam_ids.append(seam_id)
                expected_seam=next((s for s in expected_model.get('shared_seams',[]) if s['id']==seam_id),None)
                if expected_seam is None: errors.append('unexpected DXF shared seam')
                else:
                    target=expected_seam['points_mm']
                    def same_line(a,b):
                        return len(a)==len(b) and all(_near(x[0],y[0]) and _near(x[1],y[1]) for x,y in zip(a,b))
                    if not (same_line(points,target) or same_line(points,list(reversed(target)))):
                        errors.append('DXF shared seam coordinates differ')
                    if any(meta.get(k)!=expected_seam[k] for k in ('left_piece','right_piece')):
                        errors.append('DXF shared seam incidence differs')
                if flags&1: errors.append('DXF shared seam unexpectedly closed')
            elif role in ('piece_outer','piece_hole'):
                if 'piece_id' not in meta or 'material_id' not in meta: errors.append('DXF piece identity/material metadata missing')
                actual.append({'points':_ring(points),'piece_id':meta.get('piece_id'),'material':meta.get('material_id'),'role':'outer' if role=='piece_outer' else 'hole'})
            else:
                errors.append('unknown DXF role '+str(role))
        if panel_count!=1: errors.append('expected exactly one DXF panel contour')
        expected_voids=expected_model.get('panel_voids',[])
        if len(void_rows)!=len(expected_voids) or any(not any(_same_ring(a,b) for b in expected_voids) for a in void_rows):
            errors.append('DXF panel void contours differ')
        if Counter(seam_ids)!=Counter(s['id'] for s in expected_model.get('shared_seams',[])):
            errors.append('DXF shared seam IDs differ')
        metrics=_match_rows(actual,expected,errors)
        metrics.update({'insunits':insunits,'entity_count':len(entities),'panel_count':panel_count,'panel_void_count':len(void_rows),'shared_seam_count':len(seam_ids),'reader':'stdlib_ASCII_DXF_group_code_parser','identity_note':'Piece/material/role labels read from XDATA, but geometry truth comes from independently matched contour coordinates.'})
    except Exception as e:
        errors.append(f'{type(e).__name__}: {e}')
    return {'ok':not errors,'errors':errors,'metrics':metrics}
