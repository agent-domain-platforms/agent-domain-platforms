# SPDX-License-Identifier: Apache-2.0
"""Bind reviewed, synthetic comparisons to the release and the relevant workflow."""
from fractions import Fraction
from hashlib import sha256
from html import escape
from pathlib import Path
import re

import check_commands
from workflow_routes import label as workflow_label


SOURCE = Path(__file__).resolve().parents[1] / "docs/evidence/comparisons"
CASES = {
    ("publishing", "csv-to-pdf"): ({"command": "plan-table-edits"},
                                   "Which catalog cells changed between two CSV price lists?"),
    ("weaving", "repeat"): ({"command": "compare-edits"},
                            "Can a readable WIF export contain an unapproved color change?"),
    ("garment", "scale"): ({"command": "diagnose-scale"}, "Why can two SVG changes both halve a reference box?"),
    ("packaging", "label-fit"): ({"command": "compare-font-sizes"}, "Which proposed font size fits without moving the barcode?"),
    ("subtitles", "cut-list"): ({"command": "review", "option": "--min-duration-ms"},
                                "Does a 500 ms subtitle trigger a 500 ms warning?"),
    ("lighting", "gdtf-footprint"): ({"command": "suggest-free-slots"},
                                    "Why can 14 free DMX slots be too few for a nine-slot fixture?"),
    ("quilting", "fixed-center-panel"): ({"command": "compare-fabric-widths"},
                                         "How can losing ⅛ inch of fabric width add 63 inches to a purchase?"),
    ("stained-glass", "material-limit"): ({"command": "seam-range"},
                                         "Can a stained glass seam fit both colors exactly?"),
}
DESCRIPTIONS = {
    "publishing": "Compare CSV catalog snapshots before editing an A4 price list. Preserve leading zeros "
                  "in prices and distinguish unchanged cells from a rejected row order.",
    "weaving": "Check an eight-shaft WIF export against an approved treadling edit. Locate a missing "
               "edit or an unexpected warp color change by byte, line and column.",
    "garment": "Compare the SVG viewBox and reference path on a FreeSewing Sandy skirt pattern. "
               "Two different edits halve the calibration box while the page size stays fixed.",
    "packaging": "Compare font sizes for a longer product name on an editable SVG label. "
                 "Read the EAN-13 in the final PDF and check that the barcode stayed in place.",
    "subtitles": "Review Korean and English SRT subtitles after cuts. Compare duration warnings "
                 "at 500 and 501 ms and see which shortened cues need attention.",
    "lighting": "Check an MVR design against a field patch and GDTF footprint. Compare continuous "
                "DMX address ranges with fragmented free slots in a separate offline CSV example.",
    "quilting": "Compare two usable fabric widths for the same quilt. Calculate block yardage "
                "and check whether a fixed center panel still fits in one piece.",
    "stained-glass": "Compare a seam adjustment with a material change in a stained glass pattern. "
                     "Check exact area limits for two colors before committing a move.",
}


def table(headings, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = []
    for name, *values in rows:
        cells = "".join(f"<td>{escape(v)}</td>" for v in values)
        body.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    return f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def catalog_changes(doc):
    before, after = doc["before"], doc["after"]
    fields = ("name", "price", "spec")
    for snapshot in (before, after):
        if ([r["id"] for r in snapshot] != ["001", "002"]
                or any(set(r) != {"id", *fields} for r in snapshot)):
            raise ValueError("Check the catalog columns and ordered row IDs")
    edits = []
    rows = []
    for old, new in zip(before, after, strict=True):
        changes = {f: new[f] for f in fields if old[f] != new[f]}
        if changes:
            edits.append({"row_id": old["id"], "changes": changes})
            rows.extend((old["id"], f, old[f], changes[f]) for f in changes)
    if rows != [("001", "price", "001250", "000995"), ("002", "spec", "500 ml", "550 ml")]:
        raise ValueError("Recheck the changed catalog cells as text")
    for trial, key, expected in zip(doc["cases"], ("identical", "changed", "reversed_rows"),
                                    ([], edits, None), strict=True):
        count = None if expected is None else sum(len(e["changes"]) for e in expected)
        if (trial["case"] != key or trial["ok"] is not (expected is not None)
                or trial["changed_cells"] != count or trial["edits"] != expected
                or trial.get("error_code") != ("ROW_ORDER_CHANGED" if expected is None else None)
                or trial["exact_retry_same_response"] is not True):
            raise ValueError("Check the plan, refusal and replayed result")
    saved = doc["preservation"]
    if (saved["new_plan_receipts"] != 3 or saved["revision_count"] != 1 or saved["candidate_count"] != 1
            or not all(saved[k] is True for k in ("input_csv_and_json_unchanged", "current_revision_unchanged",
                                                  "preexisting_candidate_unchanged",
                                                  "tested_state_entries_and_artifact_bytes_unchanged"))):
        raise ValueError("Check the planning receipts and saved catalog state")
    return (
        "<p>Convert both four-column CSV files to JSON with prices and IDs kept as text. "
        "The earlier snapshot must match the committed table. With identical snapshots, "
        "<code>plan-table-edits</code> returned zero changes. A revised list produced two edits.</p>"
        + table(("Row ID", "Column", "Before", "After"), rows)
        + "<p>Reversing the two revised rows returned <code>ROW_ORDER_CHANGED</code>. "
        "Stop on this error. A refusal has no edit list. Check the unique IDs and restore "
        "the original row order before planning again.</p>"
        "<p>Repeating each request with its original operation ID returned the same response. "
        "Planning saved three receipts and left the committed revision and existing candidate "
        "unchanged. Apply and validate the proposed edits separately before exporting a revised PDF.</p>"
    )


def wif_changes(doc):
    fixture = "eight-shaft-twill.wif"
    original = (SOURCE.parents[2] / "packages/weaving/examples" / fixture).read_bytes()
    approved = original.replace(b"2 = 2  ; pick assignment", b"2 = 3  ; pick assignment", 1)
    extra = approved.replace(b"[WARP COLORS]\n4=3", b"[WARP COLORS]\n4=2", 1)
    if (doc["source_fixture"] != fixture or doc["source_sha256"] != sha256(original).hexdigest()
            or doc["source_bytes"] != len(original) or doc["line_endings"] != "LF" or b"\r" in original
            or doc["allowed_edits"] != [{"section": "TREADLING", "index": 2, "value": 3}]
            or doc["expected_export_sha256"] != sha256(approved).hexdigest()
            or len({original, approved, extra}) != 3
            or doc["coordinates"] != dict(byte_offset_base=0, line_base=1, byte_column_base=1,
                                         mismatch_basis="expected_export")
            or doc["input_preservation"] != dict(original_unchanged=True, all_case_files_unchanged=True)):
        raise ValueError("Review the original WIF, approved edit and coordinates")

    def offsets(a, b):
        return [i for i, pair in enumerate(zip(a, b, strict=True)) if pair[0] != pair[1]]

    def location(i):
        return dict(byte_offset=i, line=approved.count(b"\n", 0, i) + 1,
                    byte_column=i - approved.rfind(b"\n", 0, i))

    rows = []
    variants = (("approved_only", "Approved edit only", approved),
                ("missing_approved_edit", "Edit missing", original),
                ("approved_plus_unapproved_warp_color", "Edit plus a warp color change", extra))
    for trial, (key, label, exported) in zip(doc["cases"], variants, strict=True):
        diffs = offsets(approved, exported)
        changed = offsets(original, exported)
        pick = 2 if exported == original else 3
        color = 2 if exported == extra else 3
        actual = []
        for i in changed:
            section, index = ("TREADLING", 2) if approved[i] != original[i] else ("WARP COLORS", 4)
            actual.append(dict(section=section, index=index, before=int(chr(original[i])),
                               after=int(chr(exported[i])), **location(i)))
        first = None
        where = "Exact match"
        if diffs:
            i = diffs[0]
            first = dict(**location(i), coordinate_basis="expected_export", expected_byte=approved[i],
                         exported_byte=exported[i])
            where = f"Byte {i}, line {first['line']}, column {first['byte_column']}"
        if (trial["case"] != key or trial["file_sha256"] != sha256(exported).hexdigest()
                or trial["actual_changes"] != actual
                or trial["inspection"] != dict(exit_code=0, ok=True, supported=True, profile="preserving-8shaft-v0.1",
                                               treadling_pick_2=pick, warp_color_end_4=color)
                or trial["comparison"] != dict(exit_code=0, ok=True, matches=not diffs, first_mismatch=first)
                or trial["independent_byte_comparison"] != dict(
                    byte_count=len(exported), matches_approved_expected_export=not diffs,
                    offsets_vs_original=changed, offsets_vs_approved_expected_export=diffs, first_mismatch=first)):
            raise ValueError("Check the exported WIF bytes against the approved result")
        rows.append((label, str(pick), str(color), where))
    return (
        "<p>Approve one change in the separate eight-shaft sample <code>eight-shaft-twill.wif</code>. "
        "Pick 2 should use treadle 3 instead of 2. Keep warp end 4 at color 3. "
        "All three files passed inspection and all comparisons returned <code>ok: true</code>.</p>"
        + table(("Export", "Treadle at pick 2", "Color at end 4", "First difference from approval"), rows)
        + "<p>Accept the export only when <code>result.matches</code> is true. Otherwise use "
        "<code>result.first_mismatch</code> to locate the first difference from the expected export. "
        "Byte offsets start at zero. Lines and byte columns start at one. "
        "The coordinates here apply to this LF sample only.</p>"
    )


def scale(doc):
    conditions = [
        ("original", "Original", [1, 1], [100, 50], [100, 50], "pass"),
        ("double_viewbox", "Double the viewBox spans", [2, 2], [100, 50], [50, 25], "mismatch"),
        ("half_reference", "Halve the reference path", [1, 1], [50, 25], [50, 25], "mismatch"),
        ("parent_scale", "Scale a parent group by 0.5", [1, 1], None, None, "indeterminate"),
    ]
    cases = doc["cases"]
    if (doc["expected_mm"] != [100, 50] or doc["viewport_mm"] != [1538.02, 741.22]
            or len({x["input_sha256"] for x in cases}) != len(conditions)):
        raise ValueError("Review the reference geometry and four separate SVG inputs")

    def pair(v):
        return "Unknown" if v is None else f"{v[0]} × {v[1]}"

    rows = []
    for data, (key, label, ratios, span, mm, status) in zip(cases, conditions, strict=True):
        reason = "unsupported_transform_or_style" if span is None else None
        if (data["case"] != key or data["status"] != status or data["reason"] != reason
                or not re.fullmatch("[0-9a-f]{64}", data["input_sha256"]) or data["unchanged"] is not True
                or data["units_per_mm"] != ratios or data["metric_box_user_units"] != span
                or data["measured_mm"] != mm):
            raise ValueError(f"Review the SVG observation for {key}")
        rows.append((label, f"{ratios[0]} on both axes", pair(span), pair(mm), status))
    return (
        '<p>Start with a Sandy SVG whose 100 × 50 mm reference is correct. Keep the page at '
        '1538.02 × 741.22 mm and make each edit on a separate copy. Run '
        '<code>diagnose-scale</code> and compare each copy with the original.</p>'
        + table(("Change", "Units per mm", "Path span in SVG units", "Measured mm", "Status"), rows)
        + '<p>Divide each path span by its units per millimetre. Both edits give 50 × 25 mm. '
        'Compare <code>result.units_per_mm</code> with <code>result.metric_box_user_units</code> '
        'to see which quantity changed. The final dimensions alone cannot identify the edit.</p>'
        '<p>Read <code>result.status</code> even when <code>ok</code> is true. '
        'The check needs a Sandy path marked <code>scalebox metric</code>. '
        'Replacing that path with a rectangle of the same size returned '
        '<code>indeterminate</code> with <code>metric_box_missing</code>. Stop and inspect the SVG.</p>'
        '<p>A separate CSS rule applying <code>scale(0.5)</code> to the path left the stored '
        'geometry at 100 × 50 mm and returned <code>pass</code>. When a saved export is available, '
        'check <code>result.reference.matches_export</code> to detect changed bytes. '
        'Inspect the rendered SVG separately before printing or projecting it.</p>'
    )


def label_fit(doc):
    forward, reverse, blocked = doc["comparisons"]
    trials = forward["candidates"]
    if (reverse["candidates"] != trials[::-1] or len(trials) != 4
            or [(c["size_mm"], c["issues"]) for c in trials] != [
                (5, ["TEXT_UNSAFE"]), (4.25, []), (4.4, []), (4, ["FONT_TOO_SMALL"])]
            or blocked["candidates"] != [trials[0], trials[-1]]):
        raise ValueError("Review the sizes, rejected options and input order")
    rows = []
    for record, key in zip(doc["comparisons"], ("forward", "reverse", "no_pass"), strict=True):
        choices = record["candidates"]
        passing = [c["size_mm"] for c in choices if c["status"] == "pass"]
        chosen = max(passing, default=None)
        if (record["case"] != key or record["state_unchanged"] is not True
                or any(c["status"] != ("fail" if c["issues"] else "pass") for c in choices)
                or record["chosen_mm"] != chosen or (key != "no_pass" and chosen != doc["confirmed_mm"])):
            raise ValueError(f"Review the selection for {key}")
        rows.append((", ".join(f'{c["size_mm"]:g}' for c in choices),
                     ", ".join(f"{v:g}" for v in passing) or "None",
                     f"{chosen:g} mm" if chosen is not None else "Stop without editing"))
    proof = doc["barcode_evidence"]
    if (doc["approved_ean13"] != doc["decoded_ean13"] or doc["decoded_ean13"] != "2345678901234"
            or proof["dpi"] != 600 or proof["barcode_crop_pixels_identical"] is not True
            or proof["detector_coordinates_equal"] is not True
            or proof["before_draft_decoder_bbox_mm"] != proof["after_confirmed_decoder_bbox_mm"]
            or len(proof["before_draft_decoder_bbox_mm"]) != 4
            or proof["product_anchor_before_mm"] != proof["product_anchor_after_mm"]):
        raise ValueError("Check the confirmed PDF against the draft and approval")
    return (
        '<p>On an editable SVG label, keep the product name at its original anchor. '
        'The approval sets a 4.25 mm minimum. Compare four supplied sizes in both orders, '
        'then try only the two rejected sizes. Each comparison leaves the job unchanged.</p>'
        + table(("Input order in mm", "Passing sizes in mm", "Caller decision"), rows)
        + '<p>At 5 mm the text crossed the safe edge. At 4 mm it fell below the minimum. '
        'Read each candidate status and choose the largest passing size in the supplied list. '
        'There may be other sizes between the tested values. If none pass, keep the existing revision.</p>'
        '<p>The caller applied 4.4 mm, exported the PDF, validated it and explicitly committed the change. '
        'The confirmed PDF decoded to the approved EAN-13 <code>2345678901234</code>. '
        'At 600 dpi both the detected coordinates and the pixels in the barcode crop matched the draft. '
        'Physical print quality remains untested.</p>'
    )


def duration_review(doc):
    state = doc["state"]
    if (state["unresolved_commit_error"] != "UNRESOLVED_BOUNDARIES"
            or state["cut_groups_before"] != state["cut_groups_after"]
            or state["decisions_before"] != state["decisions_after"]
            or state["resolved_pending_before"] or state["resolved_pending_after"]
            or not all(state[k] is True for k in ("candidate_view_unchanged", "committed_head_unchanged",
                                                  "database_bytes_unchanged", "inputs_unchanged"))):
        raise ValueError("Recheck the resolved candidate and its review state")
    durations = {"en:2": (400, 100), "ko:3": (700, 500), "ko:6": (1000, 850), "en:1": (1000, 1000)}
    examples = [{"cue_id": cue, "original_duration_ms": start, "remaining_ms": end,
                 "shortened_by_ms": start - end}
                for cue, (start, end) in durations.items() if cue in ("en:2", "ko:3", "en:1")]
    if doc["cue_arithmetic"] != examples or len(state["cut_groups_before"]) != 4:
        raise ValueError("Check the cue lengths, unchanged control and cut groups")
    rows = []
    for trial, threshold in zip(doc["reviews"], (None, 0, 500, 501, 1001), strict=True):
        fields_present = threshold is not None
        if (trial["threshold_ms"] != threshold or trial["pending_count"] != 0
                or trial["cut_group_count"] != 4
                or trial["warning_fields_present"] is not fields_present):
            raise ValueError("Check the review options and pending choices")
        if threshold is None:
            if "warnings" in trial or "warning_arithmetic" in trial:
                raise ValueError("A plain review omits the warning fields")
            rows.append(("No option", "Absent", "Duration check omitted"))
            continue
        expected = {cue: end for cue, (start, end) in durations.items() if end < start and end < threshold}
        warnings = trial["warnings"]
        if (len(warnings) != len(expected) or {w["cue_id"]: w["remaining_ms"] for w in warnings} != expected):
            raise ValueError("Duration warnings require a shortened cue strictly below the threshold")
        for warning, arithmetic in zip(warnings, trial["warning_arithmetic"], strict=True):
            cue = warning["cue_id"]
            start, end = durations[cue]
            if (arithmetic["cue_id"] != cue or arithmetic["original_duration_ms"] != start
                    or arithmetic["remaining_ms"] != end or arithmetic["shortened_by_ms"] != start - end):
                raise ValueError("Check the original and remaining cue lengths")
        names = ", ".join(f'{w["cue_id"]} ({w["remaining_ms"]} ms)' for w in warnings)
        rows.append((f"{threshold} ms", "Present", names or "Empty list"))
    return (
        "<p>The English cue en:2 went from 400 to 100 ms. The Korean cue ko:3 went from "
        "700 to exactly 500 ms. We reviewed the same resolved candidate after four cuts.</p>"
        + table(("Threshold", "Warning fields", "Flagged cues and remaining times"), rows)
        + "<p>Only retained cues shortened to <em>less than</em> the threshold qualify. "
        "The 501 ms check includes ko:3. An unchanged 1,000 ms cue stays unflagged at 1,001 ms.</p>"
        "<p>Check for the warning fields before interpreting an empty list. Resolve boundary "
        "decisions and validate separately before committing. The reviews left the candidate unchanged.</p>"
    )


def slot_ranges(doc):
    saved = doc["preservation"]
    if (doc["universe"] != 1 or doc["occupied"] != [[490, 497], [504, 504]]
            or saved["head_before"] != saved["head_after"]
            or not all(saved[k] is True for k in ("input_bytes_unchanged", "store_bytes_unchanged",
                                                  "no_new_store_files"))):
        raise ValueError("Check the field snapshot and occupied slots")
    occupied = {slot for lo, hi in doc["occupied"] for slot in range(lo, hi + 1)}
    if doc["fragmented_case"] != {"start": 497, "width": 9, "free_slots": 14,
                                  "free_ranges": [[498, 503], [505, 512]], "largest_contiguous_run": 8}:
        raise ValueError("Check the lengths of both free runs")
    rows = []
    for item, (start, width) in zip(doc["queries"], ((505, 8), (505, 9), (497, 8), (497, 9)), strict=True):
        candidate = next(([i, i + width - 1] for i in range(start, 514 - width)
                          if occupied.isdisjoint(range(i, i + width))), None)
        reason = None
        if candidate is None:
            reason = "universe_boundary" if start + width - 1 > 512 else "no_contiguous_space"
        if item != {"start": start, "width": width, "candidate": candidate, "reason": reason}:
            raise ValueError("Review the inclusive DMX range and no-candidate reason")
        rows.append((str(start), str(width), f"{candidate[0]}–{candidate[1]}" if candidate else "None",
                     reason or "Available in snapshot"))
    return (
        "<p>This separate field CSV example uses declared widths in universe 1. Slots 490–497 "
        "and 504 are occupied. From slot 497, the free runs are 498–503 and 505–512. "
        "The longest run spans eight slots, even though fourteen slots are free.</p>"
        + table(("Start", "Width", "Inclusive range", "Result"), rows)
        + "<p>505–512 fits exactly. Starting at 505 leaves no ninth slot in this universe. "
        "Starting at 497 leaves enough slots in total, but the fixture cannot straddle slot 504.</p>"
        "<p>When <code>candidate</code> is null, read <code>reason</code>. "
        "If occupancy is unverified, check the footprint data first. Suggestions leave the store "
        "unchanged and do not reserve addresses or control a console.</p>"
    )


def quilt_widths(doc):
    if doc["size_id"] != "small":
        raise ValueError("Check the quilt size")
    # All lengths are integer eighths until the final display conversion.
    specs = (("blocks", "block", 20, 68, 52, 136), ("center", "panel", 1, 132, 100, 132))
    rows = []
    for fabric, (name, piece, count, width, length, high) in zip(doc["fabrics"], specs, strict=True):
        increment = fabric["purchase_increment_ticks"]
        widths = [high, high - 1]
        if (fabric["fabric_id"] != name or fabric["piece"] != piece or increment != 36
                or fabric["cut_count"] != count or fabric["cut_width_ticks"] != width
                or fabric["cut_length_ticks"] != length or fabric["input_width_ticks"] != widths
                or fabric["reverse_order_matches"] is not True):
            raise ValueError("Check the cut list and width order")
        for scenario, usable in zip(fabric["scenarios"], widths, strict=True):
            per_strip = usable // width
            expected = dict(width_ticks=usable, width_inches=usable / 8,
                            feasible=bool(per_strip), pieces_per_strip=per_strip)
            if per_strip:
                strips = (count + per_strip - 1) // per_strip
                consumed = strips * length
                buy = (consumed + increment - 1) // increment * increment
                expected.update(strips=strips, consumed_ticks=consumed, purchase_ticks=buy,
                                consumed_inches=consumed / 8, purchase_inches=buy / 8,
                                rounding_added_inches=(buy - consumed) / 8)
                result = (str(strips), f"{consumed / 8:g}", f"{buy / 8:g}")
            else:
                expected.update(finding="cut_exceeds_usable_width", purchase_length_available=False)
                result = ("Cannot fit", "—", "—")
            if expected != scenario:
                raise ValueError("Recheck the strip counts and purchase rounding")
            rows.append((name, f"{usable / 8:g}", str(per_strip), *result))
    return (
        "<p>The revised 6 × 4 quilt needs twenty 8½ × 6½ inch block cuts and one 16½ × 12½ inch "
        "center panel, including seam allowances. Test each fabric separately, with the cut direction fixed.</p>"
        + table(("Fabric", "Usable width (in)", "Cuts per strip", "Strips", "Used (in)", "Buy (in)"), rows)
        + "<p>At 17 inches wide, two block cuts fit side by side. Losing ⅛ inch doubles the "
        "strip count. Rounding each total up to the next 4½-inch buying increment changes "
        "the purchase from 67½ to 130½ inches.</p>"
        "<p>A 16⅜-inch width cannot fit the intact center panel. Check <code>feasible</code> "
        "before reading a purchase length. Buying more length cannot fix this width limit.</p>"
        "<p>With the CLI installed, run these commands in <code>packages/quilting/examples</code> "
        "in the Alpha 10 source tree. Widths are in eighths of an inch.</p>"
        "<pre><code>adp-quilting compare-fabric-widths valid-revised.json small blocks 136 135\n"
        "adp-quilting compare-fabric-widths valid-revised.json small center 132 131</code></pre>"
    )


def glass_budget(doc):
    width, height = doc["panel_mm"]
    total = width * height
    if ((width, height, total) != (100, 60, doc["panel_area_mm2"])
            or doc["original_x_mm"] != 60 or doc["preferred_x_mm"] != 80):
        raise ValueError("Check the two-rectangle panel and seam positions")

    def areas(x):
        return {"amber": height * x, "blue": height * (width - x)}

    if (doc["independent_initial_material_areas_mm2"] != areas(60)
            or doc["independent_preferred_position_material_areas_mm2"] != areas(80)):
        raise ValueError("Check the reference material areas")
    rows = []
    for case, (amber, blue) in zip(doc["cases"], ((4200, 1800), (4199, 1800), (4200, 1801)), strict=True):
        lo = width - Fraction(blue, height)
        hi = Fraction(amber, height)
        can_fit = lo <= hi
        bounds = (dict(minimum=str(lo), maximum=str(hi), minimum_inclusive=True, maximum_inclusive=True)
                  if can_fit else None)
        # For both feasible examples the preferred point is to the right of the interval.
        suggestion = {"x_mm": 70, "material_areas_mm2": areas(70)} if can_fit else None
        if (case["material_area_limits_mm2"] != {"amber": amber, "blue": blue}
                or case["total_material_limit_mm2"] != amber + blue
                or case["limit_total_minus_panel_area_mm2"] != amber + blue - total
                or case["independent_constraints_mm"] != {"x_at_least_from_blue": str(lo),
                                                        "x_at_most_from_amber": str(hi)}
                or case["nominal_range_mm"] != bounds
                or case["nominal_width_mm"] != (str(hi - lo) if can_fit else None)
                or case["suggestion"] != suggestion
                or case["independent_areas_at_suggestion_mm2"] != (areas(70) if can_fit else None)
                or case["store_unchanged_after_query"] is not True):
            raise ValueError("Recheck the area limits, inclusive bounds and seam suggestion")
        interval = "No solution"
        if can_fit:
            interval = f"x = {lo}" if lo == hi else f"{lo} ≤ x ≤ {hi}"
        rows.append((str(amber), str(blue), interval, "70" if can_fit else "None"))
    if (doc["validation"] != dict(case="Exact total", x_mm=70, valid=True,
                                  material_areas_mm2=areas(70), gap_area_mm2=0, overlap_area_mm2=0)
            or doc["preservation"] != dict(all_queries_left_store_files_byte_identical=True,
                                           original_committed_revision_and_model_preserved=True,
                                           candidates_created=1, commits=0, exports=0)):
        raise ValueError("Check the candidate and the original committed revision")
    return (
        "<p>The panel measures 100 × 60 mm. Moving the seam from x = 60 to x = 80 mm "
        "would require 4,800 mm² of amber glass. Keep both colors and ask "
        "<code>seam-range</code> how close the seam can get to 80 mm.</p>"
        + table(("Amber limit (mm²)", "Blue limit (mm²)", "Allowed x (mm)", "Suggested x (mm)"), rows)
        + "<p>The amber piece needs 60 × x mm² and the blue piece needs 60 × (100 − x) mm². "
        "With exactly 6,000 mm² between them, only x = 70 works. Even a 1 mm² shortfall "
        "leaves no solution. One extra mm² of blue gives the seam 1/60 mm of latitude.</p>"
        "<p>The exact-fit candidate passed validation without a commit. A single-point range "
        "can be valid. A null range means the two limits cannot be met together. "
        "Check the shape of the available glass separately before cutting.</p>"
    )


RENDERERS = {"publishing": catalog_changes, "weaving": wif_changes,
             "garment": scale, "packaging": label_fit, "subtitles": duration_review,
             "lighting": slot_ranges, "quilting": quilt_widths, "stained-glass": glass_budget}


def build(platform, slug, base, write):
    domain = platform["domain"]
    if (domain, slug) not in CASES:
        return "", {}
    workflow, title = CASES[domain, slug]
    raw = (SOURCE / f"{domain}-{slug}.json").read_text(encoding="utf-8").encode()
    doc = check_commands.document(raw)
    if (doc["domain"] != domain or doc["package_version"] != platform["version"]
            or not doc["basis"].strip() or not doc["limits"]):
        raise ValueError(f"Review comparison evidence for {domain}")
    content = RENDERERS[domain](doc)
    path = f"tasks/{domain}/{slug}/"
    write(path + "comparison.json", raw)
    record = {**workflow, "title": title, "description": DESCRIPTIONS[domain],
              "guide": base + path + "#comparison",
              "input_kind": "synthetic", "package_version": doc["package_version"],
              "evidence_url": base + path + "comparison.json", "sha256": sha256(raw).hexdigest()}
    limits = "".join(f"<li>{escape(line)}</li>" for line in doc["limits"])
    section = (
        f'<section id="comparison"><h2>{escape(title)}</h2>'
        f'<p class="eyebrow">Synthetic comparison · {escape(platform["cli"])} '
        f'{escape(workflow_label(workflow))} · {escape(doc["package_version"])}</p>{content}'
        '<p><a href="comparison.json">Comparison data (JSON)</a> · '
        '<a href="../#workflows">Inputs and stop conditions</a></p>'
        f'<details><summary>Method and limits</summary><p>{escape(doc["basis"])}</p>'
        f'<ul>{limits}</ul></details></section>'
    )
    return section, {"comparison": record}
