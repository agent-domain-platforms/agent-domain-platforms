"""Present reviewed technical notes and their measurements on task pages."""
import hashlib
from html import escape
import json
from pathlib import Path

import comparison_notes

ROOT = Path(__file__).resolve().parents[1]
NOTES = {
    "weaving": {
        "repeat": "Check long floats across an eight-shaft WIF repeat boundary",
        "bouts": "Will the planned warp bouts cover all 72 ends?",
    },
    "garment": {
        "scale": "Check SVG scale on a FreeSewing Sandy pattern using the viewBox",
    },
}


def repeat_diagram(data):
    rows = data["independent"]["drawdown_picks_by_ends"]
    end = data["independent"]["target_warp_end_1_based"]
    bits = "".join(str(row[end - 1]) for row in rows)
    results = {row["case"]: row for row in data["results"]}
    repeated = results["picks-only"]
    if (bits != "110011" or end != 6 or results["finite"]["longest_crossings"] != 3
            or repeated["longest_crossings"] != 4 or repeated["passed"]
            or not results["finite"]["passed"] or not data["independent"]["independent_runs_match_all_reports"]):
        raise ValueError("Review the eight-shaft example before changing its illustration")

    def strip(order, highlighted):
        cells = []
        for i, pick in enumerate(order):
            top = bits[pick - 1] == "1"
            css = "top" if top else "below"
            if i in highlighted:
                css += " marked"
            if i and pick == 1:
                css += " join"
            cells.append(f'<li class="{css}"><b>{pick}</b><span>{"Up" if top else "Down"}</span></li>')
        return '<ol class="crossings">' + "".join(cells) + "</ol>"

    return f"""<figure class="reading">
<figcaption>Warp end 6 · pick numbers from the synthetic WIF</figcaption>
<p>One pass through the six rows</p>
{strip([1, 2, 3, 4, 5, 6], set())}
<p>Across the join, four consecutive picks put this thread on top.</p>
{strip([4, 5, 6, 1, 2, 3], {1, 2, 3, 4})}
<p>The dashed line marks the repeat. The chosen limit is three crossings.</p>
</figure>"""


def quantity_diagram(data):
    draft = data["draft"]["count"]
    rows = data["manual_plan_comparisons"]
    values = rows[0]["entered_bout_ends"]
    total = sum(values)
    if draft != 72 or values != [24, 24, 16] or total - draft != rows[0]["planned_minus_design_ends"]:
        raise ValueError("Recheck the example bout totals")
    parts = "".join(f'<span style="flex:{count}">{count}</span>' for count in values)
    return f"""<figure class="reading">
<figcaption>Entered plan · {total} of {draft} warp ends</figcaption>
<div class="bouts">{parts}<span class="gap" style="flex:{draft-total}">{draft-total}</span></div>
<p>The plan is eight ends short. Compare the entered sum with the WIF count before winding.</p>
</figure>"""


def scale_diagram(data):
    first, second = data["baseline"], data["counterexample"]
    if (first["metric_box_document_mm"] != [100, 50] or second["metric_box_document_mm"] != [50, 25]
            or first["metric_path_d"] != second["metric_path_d"]
            or first["svg_viewport_mm"] != second["svg_viewport_mm"]
            or second["verifier"]["passed"] or not first["verifier"]["passed"]):
        raise ValueError("Recheck the metric reference in both SVG files")
    return """<figure class="reading">
<figcaption>Metric reference rectangle in document space</figcaption>
<div class="scale"><div><div class="box"></div>100 × 50 mm</div>
<div><div class="box half"></div>50 × 25 mm</div></div>
<p>The second viewBox spans twice as many units in each direction. The boxes show the ratio only. Measure the projected reference on the cutting surface.</p>
<p>Use this check for a FreeSewing Sandy SVG with a <code>scalebox metric</code> path.
If the path measures 100 × 50 mm but looks half size, inspect the stylesheet in an SVG editor.
A separate CSS rule can apply <code>scale(0.5)</code> while the geometry check still returns
<code>pass</code>. A generic rectangle cannot substitute for the marked path.</p>
</figure>"""


# These notes use the same measurements as the reproducible examples. A receipt
# describes one synthetic run. It never stands for an external user's work.
RECOVERY = {
    "quilting": ("How can I resize a quilt around a fixed center panel?", "fixed-center-panel"),
    "lighting": ("Find a DMX overlap with an MVR file, patch CSV and GDTF footprint", "gdtf-footprint"),
    "subtitles": ("Retime two SRT files from one cut list and review boundary cues", "cut-list"),
    "publishing": ("How do I keep a card swap and new image when the copy overflows?", "card-overflow"),
    "weaving": ("Which WIF bytes change when I fix a repeating float?", "preserve-wif"),
    "garment": ("Does the skirt stitching line still match the resized waistband?", "waist-seam"),
    "packaging": ("Fit label text and verify the EAN-13 barcode in the exported PDF", "label-fit"),
    "stained-glass": ("Compare a stained glass seam adjustment with a material change", "material-limit"),
}


def quilt_comparison(record):
    """Illustrate the same two-block-wide panel at a constant block scale."""
    accepted, rejected = record["accepted"], record["rejected"]
    before, after = accepted["before"], accepted["after"]
    if (record["preserved"]["center_panel_inches"] != [16, 12]
            or record["preserved"]["seam_allowance_inches"] != 0.25
            or rejected["finding"] != "panel_not_centered"
            or not all((rejected["head_preserved"], rejected["replayed"],
                        accepted["validation_passed"], accepted["commit_replayed"],
                        accepted["export_verified"], record["preserved"]["large_size"]))):
        raise ValueError("Check the panel profile and revision receipts")
    cards = []
    for row, width, label in ((before, 4, "Original"), (rejected, 5, "Rejected"), (after, 6, "Committed")):
        if row["grid"] != {"columns": width, "rows": 4}:
            raise ValueError("The panel comparison needs the original 4, 5 and 6 column grids")
        side, odd = divmod(width - 2, 2)
        if odd:
            detail = "Three spare columns cannot split evenly."
        else:
            if (row["margin_blocks_per_side"] != {"horizontal": side, "vertical": 1}
                    or row["block_count"] != width * 4 - 4):
                raise ValueError("The illustrated border disagrees with the cutting chart")
            detail = f'{side} block{"s" if side != 1 else ""} on each side · {row["block_count"]} blocks'
        # One finished 8 by 6 inch block occupies 32 by 24 SVG units.
        cells = "".join(f'<rect x="{x * 32}" y="{y * 24}" width="32" height="24"/>'
                        for y in range(4) for x in range(width))
        panel = 'class="misaligned"' if odd else 'class="centered"'
        cards.append(f"""<div><strong>{label} · {width} × 4</strong>
<svg aria-hidden="true" viewBox="0 0 196 100"><g transform="translate({2 + (6-width)*16} 2)">
{cells}<rect {panel} x="{(width-2)*16}" y="24" width="64" height="48"/></g></svg>
<span>{detail}</span></div>""")
    return ('<figure class="reading"><figcaption>Same 16 × 12 inch panel, three grid widths</figcaption>'
            '<div class="panel-grids">' + "".join(cards) + '</div></figure>')


def measurement_summary(domain, record):
    if domain == "quilting":
        before, after = (record["accepted"][key] for key in ("before", "after"))
        return (("Blocks", f'{before["block_count"]} → {after["block_count"]}'),
                ("Fabric strips", f'{before["strips"]} → {after["strips"]}'),
                ("Buy for blocks", f'{before["purchase_length_inches"]:g} → {after["purchase_length_inches"]:g} in'))
    if domain == "lighting":
        checked = record["gdtf_checked"]
        size, collision = checked["footprint"], checked["collision"]
        if (not record["declared_only"]["valid"] or checked["valid"] or collision["universe"] != 1
                or not record["previous_handoff"]["preserved"] or not record["correction"]["repaired_valid"]):
            raise ValueError("Review the declared and checked patch results")
        first, last = collision["slots"]
        return (("CSV width", f'{size["declared_slots"]} slots'),
                ("GDTF width", f'{size["gdtf_slots"]} slots'),
                ("Overlap", f"Slots {first}–{last}"))
    if domain == "subtitles":
        cue = record["cue_examples"]["ko:6"]
        return (("Cuts", str(len(record["cuts_ms"]))),
                ("Cues for review", str(record["boundary_cue_count"])),
                ("Korean cue 6 start", f'{cue["original_ms"][0] / 1000:g} → {cue["output_ms"][0] / 1000:g} s'))
    if domain == "publishing":
        fail = record["rejected"]
        if not record["ok"] or not all(record["checks"].values()):
            raise ValueError("Check the card measurements")
        return (("Line width", f'{fail["unbreakable_width_pt"]:g} pt'),
                ("Available", f'{fail["allowed_width_pt"]:.3f} pt'),
                ("Shorter copy", "Swap kept"))
    if domain == "weaving":
        if not all(record["checks"].values()):
            raise ValueError("Check the WIF receipt")
        after = record["after"]
        return (("Failed treadle", str(after["rejected_treadle"])),
                ("Passing treadle", str(after["treadle"])),
                ("Longest float", f'{after["max_float_crossings"]} crossings'))
    if domain == "garment":
        after = record["after"]
        return (("Skirt in JSON", f'{after["skirt_waist_json_mm"]:.3f} mm'),
                ("Skirt in SVG", f'{after["skirt_waist_svg_mm"]:.3f} mm'),
                ("Band", f'{after["waistband_attachment_mm"]:g} mm'))
    if domain == "packaging":
        orig, final = record["original_size_trial"], record["accepted"]
        if orig["validation"] != "fail" or final["validation"] != "pass":
            raise ValueError("Check the label measurements")
        return (("Right edge before", f'{orig["pdf_glyph_bbox_mm"][2]:.3f} mm'),
                ("Maximum", f'{record["safe_bbox_mm"][2]:.3f} mm'),
                ("Right edge after", f'{final["pdf_glyph_bbox_mm"][2]:.3f} mm'))
    if domain == "stained-glass":
        return (("Left piece", f'{record["piece_areas_mm2"]["left"]:,} mm²'),
                ("Amber limit", f'{record["limits_mm2"]["amber"]:,} mm²'),
                ("Final seam", f'x = {record["seam_after_x_mm"]} mm'))
    raise ValueError(domain)


REPLAYS = {
    ("publishing", "csv-to-pdf"): (
        "Both workflows preserved the leading zeros in product 007 and changed one price. "
        "Planning the edit from two CSV snapshots produced the same PDF as editing the row directly. "
        "A reordered input was rejected without changing the committed catalog."
    ),
    ("weaving", "repeat"): (
        "The eight-shaft WIF passed the three-crossing limit in a single pass. "
        "Repeating the picks revealed a float spanning four crossings across the join. "
        "An independent calculation agreed with the CLI in all four repeat modes."
    ),
    ("stained-glass", "material-limit"): (
        "Amber allowed a seam at 70 mm. At 80 mm the amber piece exceeded its area limit. "
        "Assigning the left piece to blue kept the seam at 80 mm. "
        "The two accepted designs were exported and checked independently in SVG and DXF."
    ),
    ("quilting", "fixed-center-panel"): (
        "A second check varies the usable fabric width for the same 20 block cuts. "
        "At 25½ inches three pieces fit in each strip. At 25⅜ inches only two fit. "
        "Rounding to 4½-inch purchase increments raised the required length from 49½ to 67½ inches."
    ),
    ("garment", "scale"): (
        "A doubled viewBox reduced a 100 × 50 mm reference to 50 × 25 mm in document space. "
        "The scale check reported a mismatch. A missing reference gave an indeterminate result."
    ),
    ("packaging", "label-fit"): (
        "This replay tested three sizes. The 5 mm line overflowed, 4.25 mm passed and 4 mm "
        "fell below the approved minimum. The rendered barcode kept its value and position "
        "across the three PDFs. The four-size comparison above also tested 4.4 mm, which passed "
        "alongside 4.25 mm. The caller chose the largest passing size in each list."
    ),
    ("subtitles", "cut-list"): (
        "Six cues required review. The first commit failed with unresolved boundaries. "
        "After review the verified export contained four Korean and three English cues."
    ),
    ("lighting", "gdtf-footprint"): (
        "The Tour8 mode occupied eight slots. Correcting the width alone left an overlap on "
        "slots 7 and 8. Starting the second fixture at slot 9 passed validation. The repair stayed uncommitted."
    ),
}


def validate_replay(record, domain, original):
    """Bind a separate measurement to the exact historical example it revisits."""
    version = record.get("package_version")
    limits = record.get("limitations")
    if (record.get("domain") != domain
            or record.get("original_sha256") != hashlib.sha256(original).hexdigest()
            or not isinstance(version, str) or not version.strip() or version != version.strip()
            or not isinstance(record.get("basis"), str) or not record["basis"].strip()
            or not isinstance(record.get("observations"), dict) or not record["observations"]
            or not isinstance(limits, list) or not limits
            or not all(isinstance(item, str) and item.strip() for item in limits)):
        raise ValueError(f"Check the {domain} replay and its original measurements")


def validate_label_replay(values):
    """The replay and the decision table use different sets of requested sizes."""
    cases = [(c["size_mm"], c["validation"], c["issues"]) for c in values["candidates"]]
    expected = [(5, "fail", ["TEXT_UNSAFE"]), (4.25, "pass", []), (4, "fail", ["FONT_TOO_SMALL"])]
    if (cases != expected or values["confirmed_size_mm"] != 4.25
            or values["barcode_position_and_region_pixels_match_original_and_all_candidates"] is not True):
        raise ValueError("Check the three-size label replay before comparing it with the four-size run")


def replay_for(platform, slug, original, base, write):
    domain = platform["domain"]
    summary = REPLAYS.get((domain, slug))
    if not summary:
        return "", {}
    src = ROOT / "docs/evidence/replays" / f"{domain}-{slug}.json"
    raw = src.read_text(encoding="utf-8").encode("utf-8")
    doc = json.loads(raw)
    validate_replay(doc, domain, original)
    if (domain, slug) == ("packaging", "label-fit"):
        validate_label_replay(doc["observations"])
    path = f"tasks/{domain}/{slug}/replay.json"
    write(path, raw)
    replay = {"evidence_url": base + path, "sha256": hashlib.sha256(raw).hexdigest()}
    comparison, metadata = comparison_notes.build(platform, slug, base, write)
    limits = "".join(f"<li>{escape(line)}</li>" for line in doc["limitations"])
    section = f"""<section id="replay">
<h2>Reproduction with <code>{escape(platform["cli"])} {escape(doc["package_version"])}</code></h2>
<p>{escape(summary)}</p>
<p><a href="replay.json">Read the replay measurements (JSON)</a></p>
<details><summary>How this was checked and what it covers</summary>
<p>{escape(doc["basis"])}</p><ul>{limits}</ul></details>
</section>
<h2>Original example</h2>"""
    return comparison + section, {"replay": replay, **metadata}


def build_recovery(platform, base, render_guide, page, write, package_links):
    domain = platform["domain"]
    title, slug = RECOVERY[domain]
    folder = Path("examples/decisions") / domain
    path = f"tasks/{domain}/{slug}/"
    url = base + path
    name, body = render_guide(folder / "README.md")
    file = folder / "public-result.json"
    if domain == "weaving":
        file = Path("examples/verified/weaving/sample/workflow-result.json")
    # JSON files in the published tree use LF. A checkout can still contain
    # CRLF before its first refresh, so normalize before calculating digests.
    proof = (ROOT / file).read_text(encoding="utf-8").encode("utf-8")
    record = json.loads(proof)
    metrics = measurement_summary(domain, record)
    receipt_label = "Alpha 9"
    if domain in {"weaving", "quilting"}:
        receipt_label = f"Recorded package {record['version']}"
    note = ""
    if domain == "weaving":
        note = (f'<p>The checked JSON uses <code>adp-weaving {escape(record["version"])}</code>. '
                'The walkthrough below describes a previous run with 0.1.0a5.</p>')
    if domain == "subtitles":
        # The original run log identifies the CLI. The published summary omits it.
        if hashlib.sha256(proof).hexdigest() != "0bb907402022335792ebc19217ce95a18b4e94b18626150cc6229c6d081494b0":
            raise ValueError("Review the recorded subtitle CLI version for the updated cut list")
        note = ('<p>The original run used <code>adp-subtitles 0.1.0a3</code>. '
                'Its JSON summary records the cuts and cue times but omits the package version.</p>')
    illustration = quilt_comparison(record) if domain == "quilting" else ""
    items = "".join(f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>" for label, value in metrics)
    companion = ""
    action = ""
    if domain == "publishing":
        heading, guide = render_guide(folder / "fit.md")
        companion = f'<section id="inputs"><h2>{escape(heading)}</h2>{guide}</section>'
        action = '<a href="#inputs">Check my product data and images</a> · '
    section, extra = replay_for(platform, slug, proof, base, write)
    prefix = "" if section else f"{escape(receipt_label)} · "
    if section:
        section += f'\n<p class="eyebrow">{escape(receipt_label)}</p>'
    content = f"""<article class="measurement">
<p class="eyebrow">{prefix}Synthetic input · {escape(domain)}</p>
<h1>{escape(title)}</h1>
{package_links}{section}
<dl class="readings">{items}</dl>
<p>{action}<a href="verification.json">Read the checked result (JSON)</a> · <a href="../#example">Try the first example</a></p>
{note}{illustration}{body}
{companion}
<p><a href="../#your-files">Check your own inputs</a> · <a href="../">All {escape(domain)} workflows</a></p>
</article>"""
    description = extra.get("comparison", {}).get("description", name)
    write(path + "index.html", page(title, description, url, content, "../../../"))
    write(path + "verification.json", proof)
    return {**extra, "title": title, "url": url, "input_kind": "synthetic", "evidence_url": url + "verification.json",
            "files": [{"url": url + "verification.json", "sha256": hashlib.sha256(proof).hexdigest()}]}


def build_notes(platform, base, render_guide, page, write, package_links):
    domain = platform["domain"]
    notes = [build_recovery(platform, base, render_guide, page, write, package_links)] if domain in RECOVERY else []
    for slug, title in NOTES.get(domain, {}).items():
        root = Path("docs/first-checks") / f"{domain}-{slug}"
        path = f"tasks/{domain}/{slug}/"
        url = base + path
        label, body = render_guide(root / "README.md")
        proof = (ROOT / root / "verification.json").read_bytes()
        data = json.loads(proof)
        diagram = {"repeat": repeat_diagram, "bouts": quantity_diagram, "scale": scale_diagram}[slug](data)
        resources = []
        for file in sorted((ROOT / root).glob("*.wif")):
            raw = file.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in {data[key]["sha256"] for key in ("fixture", "draft", "negative_fixture") if key in data}:
                raise ValueError(f"Unverified file {file.name}")
            write(path + file.name, raw)
            resources.append({"url": url + file.name, "sha256": digest})
        write(path + "verification.json", proof)
        links = "".join(f'<a download href="{escape(Path(r["url"]).name)}">{escape(Path(r["url"]).name)}</a> · '
                        for r in resources)
        section, extra = replay_for(platform, slug, proof, base, write)
        content = f"""<article class="measurement">
<p class="eyebrow">Synthetic input · {escape(label)}</p>
<h1>{escape(title)}</h1>
{package_links}{section}
{diagram}
<p>{links}<a href="verification.json">Checked data (JSON)</a></p>
{body}
<p><a href="../#your-files">Check your own inputs</a> · <a href="../">All {escape(domain)} workflows</a></p>
</article>"""
        description = extra.get("comparison", {}).get("description", label)
        write(path + "index.html", page(title, description, url, content, "../../../"))
        notes.append({**extra, "title": title, "url": url, "input_kind": "synthetic",
                      "evidence_url": url + "verification.json", "files": resources})
    return notes


STYLE = """.readings { display: grid; gap: .6rem; grid-template-columns: repeat(auto-fit, minmax(min(12rem, 100%), 1fr)); }
.readings div { padding: .85rem 1rem; background: #e7efe9; color: #1c483c; border-radius: .6rem; }
.readings dt { font-size: .9rem; }
.readings dd { margin: .15rem 0 0; font-size: 1.26rem; font-weight: 650; font-variant-numeric: tabular-nums; }
.reading { margin: 1.5rem 0; padding: clamp(.7rem,3vw,1.4rem); background: #e9efea; border-radius: .65rem; }
.reading figcaption { font-weight: 650; }
.reading p { margin-bottom: .4rem; }
.crossings, .bouts, .scale { display: flex; list-style: none; margin: 1rem 0; padding: 0; text-align: center; gap: 3px; }
.crossings li { flex: 1; padding: .45rem 0; background: #fff; color: #344a41; border-radius: .25rem; }
.crossings li span { display: block; font-size: .78rem; }
.crossings .top, .bouts span { background: #235949; color: white; }
.crossings .marked { background: #0f5447; box-shadow: inset 0 -.35rem #f6bc50; }
.crossings .join { position: relative; margin-left: .5rem; }
.join::before { content: ""; position: absolute; inset: -.4rem auto -.4rem -.42rem; border-left: 2px dashed #946423; }
.bouts span { padding-block: .7rem; font-weight: 600; }
.bouts .gap { background: #f9dfaa; color: #653d09; border: 1px dashed #85602c; }
.scale { align-items: flex-end; gap: 1rem; }
.scale > div { flex: 1; }
.scale .box { box-sizing: border-box; width: 100%; aspect-ratio: 2; border: 2px solid #235949; background: #c2dbd1; margin: 0 auto .5rem; }
.scale .half { width: 50%; background: #f9dfaa; border-color: #85602c; }
.measurement { overflow-wrap: anywhere; }
.measurement table { display: block; overflow-x: auto; }
.panel-grids { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr)); gap: 1rem; }
.panel-grids svg { display: block; width: 100%; margin-block: .6rem; fill: #fff; stroke: #77958c; }
.panel-grids .centered { fill: #235949; stroke: #164236; }
.panel-grids .misaligned { fill: #f9dfaa; fill-opacity: .65; stroke: #85440a; stroke-width: 2; stroke-dasharray: 5 3; }
.panel-grids span { font-size: .9rem; }
.measurement th, .measurement td { padding: .4rem; }
.measurement pre { white-space: pre-wrap; }
"""
