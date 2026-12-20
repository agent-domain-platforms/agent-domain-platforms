# SPDX-License-Identifier: Apache-2.0
"""Bind reviewed, synthetic comparisons to the release and the relevant workflow."""
from hashlib import sha256
from html import escape
from pathlib import Path
import re

import check_commands
from workflow_routes import label as workflow_label


SOURCE = Path(__file__).resolve().parents[1] / "docs/evidence/comparisons"
CASES = {
    ("garment", "scale"): ({"command": "diagnose-scale"}, "Why can two SVG changes both halve a reference box?"),
    ("packaging", "label-fit"): ({"command": "compare-font-sizes"}, "Which proposed font size fits without moving the barcode?"),
    ("subtitles", "cut-list"): ({"command": "review", "option": "--min-duration-ms"},
                                "Does a 500 ms subtitle trigger a 500 ms warning?"),
    ("lighting", "gdtf-footprint"): ({"command": "suggest-free-slots"},
                                    "Why can 14 free DMX slots be too few for a nine-slot fixture?"),
}
DESCRIPTIONS = {
    "garment": "Compare the SVG viewBox and reference path on a FreeSewing Sandy skirt pattern. "
               "Two different edits halve the calibration box while the page size stays fixed.",
    "packaging": "Compare font sizes for a longer product name on an editable SVG label. "
                 "Read the EAN-13 in the final PDF and check that the barcode stayed in place.",
    "subtitles": "Review Korean and English SRT subtitles after cuts. Compare duration warnings "
                 "at 500 and 501 ms and see which shortened cues need attention.",
    "lighting": "Check an MVR design against a field patch and GDTF footprint. Compare continuous "
                "DMX address ranges with fragmented free slots in a separate offline CSV example.",
}


def table(headings, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = []
    for name, *values in rows:
        cells = "".join(f"<td>{escape(v)}</td>" for v in values)
        body.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    return f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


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
        '<p>Read <code>result.status</code> even when <code>ok</code> is true. For '
        '<code>indeterminate</code>, stop and inspect the transform or style. '
        'This check does not measure projector or printer output.</p>'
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


RENDERERS = {"garment": scale, "packaging": label_fit, "subtitles": duration_review, "lighting": slot_ranges}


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
