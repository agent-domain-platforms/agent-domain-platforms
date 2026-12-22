# SPDX-License-Identifier: Apache-2.0
"""Limited linear-polygon geometry probe. No fabrication or safety verdicts.

Shapely/GEOS is used for actual geometry operations, never minimum_clearance as
fabrication width. Neck testing is an erosion-connectivity proxy restricted to
hole-free orthogonal polygons; thresholds are supplied test-profile parameters.
"""
from copy import deepcopy
from math import isfinite
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union
from shapely.validation import explain_validity

LINE_TOL=1e-8
AREA_TOL=1e-7

def _issue(code, **detail):
    return {"code":code, **detail}

def _ring(ring):
    if not isinstance(ring,(list,tuple)) or len(ring)<3:
        raise ValueError("ring needs at least three points")
    pts=[]
    for p in ring:
        if not isinstance(p,(list,tuple)) or len(p)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) for v in p):
            raise ValueError("finite numeric two-dimensional points required")
        pts.append((float(p[0]),float(p[1])))
    if len(set(pts))<3:
        raise ValueError("three distinct points required")
    return pts

def _polygon(piece):
    return Polygon(_ring(piece["outer"]), [_ring(h) for h in piece.get("holes",[])])

def _parts(g):
    if g.is_empty: return 0
    if g.geom_type=="Polygon": return 1
    if g.geom_type=="MultiPolygon": return len(g.geoms)
    return sum(_parts(x) for x in getattr(g,"geoms",[]))

def _orthogonal(piece):
    if piece.get("holes"): return False
    p=_ring(piece["outer"])
    return all(abs(a[0]-b[0])<=LINE_TOL or abs(a[1]-b[1])<=LINE_TOL for a,b in zip(p,p[1:]+p[:1]))

def validate_model(model, profile=None):
    profile=dict(profile or {})
    errors=[]; warnings=[]
    metrics={"piece_count":0,"piece_areas_mm2":{},"material_areas_mm2":{},"sum_area_mm2":None,"union_area_mm2":None,"overlap_area_mm2":None,"gap_area_mm2":None,"outside_panel_area_mm2":None,"shared_seam_lengths_mm":{},"neck_checks":{},"offset":{"lost_piece_ids":[],"split_piece_ids":[],"piece_areas_mm2":{}}}
    def result():
        return {"status":"invalid" if errors else ("valid_with_warnings" if warnings else "valid_geometry"),"errors":errors,"warnings":warnings,"metrics":metrics,"physical_validation":"not_performed","profile_scope":"geometry_only" if profile.get("neck_threshold_mm") is None and profile.get("gap_mm", 0) == 0 else "test_profile_only","neck_method":"erosion_connectivity_hole_free_orthogonal_only"}
    if not isinstance(model,dict):
        errors.append(_issue("UNSUPPORTED_MODEL",reason="object required")); return result()
    if model.get("units")!="mm":
        errors.append(_issue("UNITS_REQUIRED",observed=model.get("units"),supported="mm")); return result()
    mode=profile.get("coverage_mode","union_only")
    if mode not in ("panel","union_only"):
        errors.append(_issue("UNSUPPORTED_PROFILE",coverage_mode=mode)); return result()
    gap=profile.get("gap_mm",0)
    threshold=profile.get("neck_threshold_mm")
    if not isinstance(gap,(int,float)) or isinstance(gap,bool) or not isfinite(gap) or gap<0:
        errors.append(_issue("INVALID_PROFILE",parameter="gap_mm")); return result()
    if threshold is not None and (not isinstance(threshold,(int,float)) or isinstance(threshold,bool) or not isfinite(threshold) or threshold<=0):
        errors.append(_issue("INVALID_PROFILE",parameter="neck_threshold_mm")); return result()
    pieces=model.get("pieces")
    if not isinstance(pieces,list) or not pieces:
        errors.append(_issue("UNSUPPORTED_MODEL",reason="nonempty pieces list required")); return result()
    geometries={}; definitions={}
    metrics["piece_count"]=len(pieces)
    for piece in pieces:
        if not isinstance(piece,dict) or not isinstance(piece.get("id"),str) or not piece["id"]:
            errors.append(_issue("INVALID_PIECE_ID")); continue
        pid=piece["id"]
        if pid in definitions:
            errors.append(_issue("DUPLICATE_PIECE_ID",piece_id=pid)); continue
        definitions[pid]=piece
        try: poly=_polygon(piece)
        except (ValueError,TypeError,KeyError) as exc:
            errors.append(_issue("INVALID_RING",piece_id=pid,reason=str(exc))); continue
        if not poly.is_valid:
            reason=explain_validity(poly)
            errors.append(_issue("SELF_INTERSECTION" if "Self-intersection" in reason else "INVALID_GEOMETRY",piece_id=pid,reason=reason)); continue
        if poly.is_empty or poly.area<=AREA_TOL:
            errors.append(_issue("INVALID_GEOMETRY",piece_id=pid,reason="empty or zero-area polygon")); continue
        geometries[pid]=poly
        metrics["piece_areas_mm2"][pid]=float(poly.area)
        mid=piece.get("material_id")
        if not isinstance(mid,str) or not mid:
            errors.append(_issue("MATERIAL_REQUIRED",piece_id=pid))
        else: metrics["material_areas_mm2"][mid]=metrics["material_areas_mm2"].get(mid,0.0)+float(poly.area)
    # Never silently repair invalid rings or continue global operations on them.
    if errors: return result()
    polygons=list(geometries.values())
    union=unary_union(polygons)
    area_sum=sum(p.area for p in polygons)
    if len(polygons)==2:
        # Measure intersections directly: subtracting rounded areas can invent overlap.
        overlap=polygons[0].intersection(polygons[1]).area
    elif len(polygons)==3:
        first,second,third=polygons
        pair=first.intersection(second)
        overlap=pair.area+first.intersection(third).area+second.intersection(third).area-pair.intersection(third).area
    else:
        overlap=max(0.0,area_sum-union.area)
    metrics.update(sum_area_mm2=float(area_sum),union_area_mm2=float(union.area),overlap_area_mm2=float(overlap))
    if overlap>AREA_TOL: errors.append(_issue("OVERLAP",area_mm2=float(overlap)))
    if mode=="panel":
        try:
            wh=model["panel_size"]
            if len(wh)!=2 or any(isinstance(v,bool) or not isinstance(v,(float,int)) or not isfinite(v) or v<=0 for v in wh): raise ValueError("positive width/height required")
            panel=box(0,0,*wh)
            voids=[Polygon(_ring(r)) for r in model.get("panel_voids",[])]
            if any(not p.is_valid or p.is_empty for p in voids): raise ValueError("invalid panel void")
            if voids: panel=panel.difference(unary_union(voids))
            missing=panel.difference(union).area; outside=union.difference(panel).area
            metrics.update(gap_area_mm2=float(missing),outside_panel_area_mm2=float(outside),expected_panel_area_mm2=float(panel.area))
            if missing>AREA_TOL: errors.append(_issue("PANEL_GAP",area_mm2=float(missing)))
            if outside>AREA_TOL: errors.append(_issue("OUTSIDE_PANEL",area_mm2=float(outside)))
        except (ValueError,TypeError,KeyError) as exc: errors.append(_issue("INVALID_PANEL",reason=str(exc)))
    seams=model.get("shared_seams",[])
    seen=set()
    if not isinstance(seams,list):
        errors.append(_issue("UNSUPPORTED_SEAM",reason="list required")); seams=[]
    for seam in seams:
        try:
            sid=seam["id"]; left=seam["left_piece"]; right=seam["right_piece"]
            if not isinstance(sid,str) or sid in seen or left==right or left not in geometries or right not in geometries: raise ValueError("unique seam id and two distinct incident pieces required")
            seen.add(sid)
            pts=seam["points_mm"]
            if len(pts)<2: raise ValueError("at least two seam points required")
            if any(len(p)!=2 or any(not isinstance(v,(int,float)) or isinstance(v,bool) or not isfinite(v) for v in p) for p in pts): raise ValueError("finite seam coordinates required")
            line=LineString(pts)
            if line.length<=LINE_TOL or not line.is_simple: raise ValueError("nonzero simple seam required")
            common=geometries[left].boundary.intersection(geometries[right].boundary)
            matches=line.hausdorff_distance(common)<=LINE_TOL and abs(line.length-common.length)<=LINE_TOL if not common.is_empty else False
            metrics["shared_seam_lengths_mm"][sid]=float(line.length)
            if not matches: errors.append(_issue("SEAM_MISMATCH",seam_id=sid,common_boundary_length_mm=float(common.length),declared_length_mm=float(line.length)))
        except (ValueError,TypeError,KeyError) as exc: errors.append(_issue("UNSUPPORTED_SEAM",reason=str(exc)))
    metrics["total_shared_seam_length_mm"]=sum(metrics["shared_seam_lengths_mm"].values())
    for pid,poly in geometries.items():
        if threshold is not None:
            if not _orthogonal(definitions[pid]):
                warnings.append(_issue("NECK_CHECK_UNSUPPORTED",piece_id=pid,reason="only hole-free orthogonal polygons are supported"))
                metrics["neck_checks"][pid]={"supported":False}
            else:
                # Equality is allowed: an epsilon below threshold/2 avoids treating
                # an exactly threshold-wide corridor as a vanished line.
                radius=max(0.0,threshold/2-max(1e-7,threshold*1e-8))
                core=poly.buffer(-radius,join_style="mitre")
                count=_parts(core)
                metrics["neck_checks"][pid]={"supported":True,"threshold_mm":threshold,"erosion_radius_mm":radius,"components":count,"minimum_width_measured_mm":None,"method_limit":"A connectivity proxy, not universal local width or physical cuttability."}
                if count>1: warnings.append(_issue("NARROW_NECK",piece_id=pid,threshold_mm=threshold,eroded_component_count=count))
                elif count==0: warnings.append(_issue("NECK_CORE_DISAPPEARED",piece_id=pid,threshold_mm=threshold,reason="Cannot distinguish uniformly small piece from local neck."))
        inset=poly.buffer(-gap/2,join_style="mitre") if gap else poly
        metrics["offset"]["piece_areas_mm2"][pid]=float(inset.area)
        if inset.is_empty or inset.area<=AREA_TOL:
            metrics["offset"]["lost_piece_ids"].append(pid)
            warnings.append(_issue("OFFSET_PIECE_LOST",piece_id=pid,gap_mm=gap))
        elif _parts(inset)>1:
            metrics["offset"]["split_piece_ids"].append(pid)
            warnings.append(_issue("OFFSET_PIECE_SPLIT",piece_id=pid,gap_mm=gap,components=_parts(inset)))
    metrics["offset"].update(gap_mm=gap,method="uniform inward buffer by gap/2 with mitre joins",total_area_mm2=sum(metrics["offset"]["piece_areas_mm2"].values()))
    return result()

def _require_valid(model):
    result=validate_model(model)
    if result["errors"]: raise ValueError("Invalid model: "+str(result["errors"]))

def scale_model(model,factor):
    _require_valid(model)
    if isinstance(factor,bool) or not isinstance(factor,(int,float)) or not isfinite(factor) or factor<=0: raise ValueError("positive finite scale factor required")
    new=deepcopy(model)
    def scale_ring(r): return [[x*factor,y*factor] for x,y in r]
    for piece in new["pieces"]:
        piece["outer"]=scale_ring(piece["outer"])
        piece["holes"]=[scale_ring(r) for r in piece.get("holes",[])]
    new["panel_size"]=[v*factor for v in new["panel_size"]]
    if "panel_voids" in new: new["panel_voids"]=[scale_ring(r) for r in new["panel_voids"]]
    for seam in new.get("shared_seams",[]): seam["points_mm"]=scale_ring(seam["points_mm"])
    new.pop("analytical_area_coordinate_units_squared",None)
    if "panel_expected_region_area_mm2" in new: new["panel_expected_region_area_mm2"]*=factor*factor
    return new

def move_shared_vertical_seam(model,seam_id,new_x):
    _require_valid(model)
    if isinstance(new_x,bool) or not isinstance(new_x,(int,float)) or not isfinite(new_x): raise ValueError("finite new_x required")
    seams=[s for s in model.get("shared_seams",[]) if s["id"]==seam_id]
    if len(seams)!=1 or len(model["pieces"])!=2 or len(model.get("shared_seams",[]))!=1: raise ValueError("only one seam between exactly two rectangles supported")
    seam=seams[0]; pts=seam["points_mm"]
    if len(pts)!=2 or abs(pts[0][0]-pts[1][0])>LINE_TOL: raise ValueError("vertical straight seam required")
    old_x=pts[0][0]; bounds=[]
    for piece in model["pieces"]:
        p=_polygon(piece)
        if piece.get("holes") or len(set(_ring(piece["outer"])))!=4 or p.symmetric_difference(box(*p.bounds)).area>AREA_TOL: raise ValueError("axis-aligned rectangles only")
        bounds.append(p.bounds)
    if abs(bounds[0][1]-bounds[1][1])>LINE_TOL or abs(bounds[0][3]-bounds[1][3])>LINE_TOL:
        raise ValueError("rectangles must share their entire vertical side and have equal y bounds")
    min_x=min(b[0] for b in bounds); max_x=max(b[2] for b in bounds)
    if not min_x+LINE_TOL<new_x<max_x-LINE_TOL: raise ValueError("new seam must stay inside the outer bounds")
    new=deepcopy(model)
    # The accepted profile shares these vertices exactly. A nearby outer
    # edge is still part of the panel boundary.
    for piece in new["pieces"]:
        piece["outer"]=[[float(new_x) if x==old_x else x,y] for x,y in piece["outer"]]
    new["shared_seams"][0]["points_mm"]=[[float(new_x),y] for _,y in pts]
    new.pop("analytical_area_coordinate_units_squared",None)
    _require_valid(new)
    return new

def assess_locked_outline(before,candidate):
    _require_valid(before); _require_valid(candidate)
    a=unary_union([_polygon(p) for p in before["pieces"]]); b=unary_union([_polygon(p) for p in candidate["pieces"]])
    changed=float(a.symmetric_difference(b).area)
    return {"accepted":changed<=AREA_TOL,"changed_area_mm2":changed,"code":"OUTLINE_PRESERVED" if changed<=AREA_TOL else "LOCKED_OUTLINE_CHANGED","physical_validation":"not_performed"}
