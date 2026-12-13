"""Present reviewed technical notes and their measurements on task pages."""
import hashlib
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = {
    "weaving": {
        "repeat": "What happens when a six-pick repeat starts over?",
        "bouts": "Will the planned warp bouts cover all 72 ends?",
    },
    "garment": {
        "scale": "Why can the scale box shrink when the page size stays the same?",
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
</figure>"""


def build_notes(domain, base, render_guide, page, write):
    notes = []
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
        content = f"""<article class="measurement">
<p class="eyebrow">Synthetic input · {escape(label)}</p>
<h1>{escape(title)}</h1>
{diagram}
<p>{links}<a href="verification.json">Checked data (JSON)</a></p>
{body}
<p><a href="../#your-files">Check your own inputs</a> · <a href="../">All {escape(domain)} workflows</a></p>
</article>"""
        write(path + "index.html", page(title, label, url, content, "../../../"))
        notes.append({"title": title, "url": url, "input_kind": "synthetic",
                      "evidence_url": url + "verification.json", "files": resources})
    return notes


STYLE = """.reading { margin: 1.5rem 0; padding: clamp(.7rem,3vw,1.4rem); background: #e9efea; border-radius: .65rem; }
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
.measurement th, .measurement td { padding: .4rem; }
.measurement pre { white-space: pre-wrap; }
"""
