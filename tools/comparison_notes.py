# SPDX-License-Identifier: Apache-2.0
"""Bind reviewed, synthetic comparisons to the release and the relevant workflow."""
from hashlib import sha256
from html import escape
from pathlib import Path
import re

import check_commands


SOURCE = Path(__file__).resolve().parents[1] / "docs/evidence/comparisons"
CASES = {
    ("garment", "scale"): ("diagnose-scale", "Why can two SVG changes both halve a reference box?"),
    ("packaging", "label-fit"): ("compare-font-sizes", "Which proposed font size fits without moving the barcode?"),
}
DESCRIPTIONS = {
    "garment": "Compare the SVG viewBox and reference path on a FreeSewing Sandy skirt pattern. "
               "Two different edits halve the calibration box while the page size stays fixed.",
    "packaging": "Compare font sizes for a longer product name on an editable SVG label. "
                 "Read the EAN-13 in the final PDF and check that the barcode stayed in place.",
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


def build(platform, slug, base, write):
    domain = platform["domain"]
    if (domain, slug) not in CASES:
        return "", {}
    command, title = CASES[domain, slug]
    raw = (SOURCE / f"{domain}-{slug}.json").read_text(encoding="utf-8").encode()
    doc = check_commands.document(raw)
    if (doc["domain"] != domain or doc["package_version"] != platform["version"]
            or not doc["basis"].strip() or not doc["limits"]):
        raise ValueError(f"Review comparison evidence for {domain}")
    content = scale(doc) if domain == "garment" else label_fit(doc)
    path = f"tasks/{domain}/{slug}/"
    write(path + "comparison.json", raw)
    record = {"command": command, "title": title, "description": DESCRIPTIONS[domain],
              "guide": base + path + "#comparison",
              "input_kind": "synthetic", "package_version": doc["package_version"],
              "evidence_url": base + path + "comparison.json", "sha256": sha256(raw).hexdigest()}
    limits = "".join(f"<li>{escape(line)}</li>" for line in doc["limits"])
    section = (
        f'<section id="comparison"><h2>{escape(title)}</h2>'
        f'<p class="eyebrow">Synthetic comparison · {escape(platform["cli"])} '
        f'{escape(command)} · {escape(doc["package_version"])}</p>{content}'
        '<p><a href="comparison.json">Comparison data (JSON)</a> · '
        '<a href="../#workflows">Inputs and stop conditions</a></p>'
        f'<details><summary>Method and limits</summary><p>{escape(doc["basis"])}</p>'
        f'<ul>{limits}</ul></details></section>'
    )
    return section, {"comparison": record}
