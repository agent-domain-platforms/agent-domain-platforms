"""Build a static entry point for each tested, synthetic example."""
from __future__ import annotations

import hashlib
import json
from html import escape
from pathlib import Path
from urllib.parse import quote

# Use the same verified snapshot for file matching and the worked examples.
SOURCE = "a0a6fc25de108dbcb8ffc348d75b2113bd317eba"
OWNER = "agent-domain-platforms/agent-domain-platforms"
REPO = "https://github.com/" + OWNER
RAW = f"https://raw.githubusercontent.com/{OWNER}/{SOURCE}"
ARCHIVE = f"{REPO}/archive/{SOURCE}.zip"
ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "publishing": [
        "Where did the last catalog row go?",
        "One A4 page with 11 rows",
        "SKU-011 starts page 2 with all four headings repeated",
        "before.pdf",
        "after.pdf"
    ],
    "weaving": [
        "Which treadle will shorten this float?",
        "Treadle 1 at pick 2 leaves an unbounded warp float",
        "Treadle 4 passes the three-crossing limit on both faces",
        "float-check.json",
        "edited.wif"
    ],
    "garment": [
        "Can a taller waistband keep the same skirt length?",
        "40 mm band and 475 mm panel",
        "50 mm band and 465 mm panel, still 515 mm in total",
        "before/pattern.svg",
        "after/pattern.svg"
    ],
    "packaging": [
        "Can a readable barcode still fail?",
        "Both label PDFs decode to the same EAN-13",
        "The marked PDF fails both quiet zones and cannot be committed",
        "clean.pdf",
        "blocked.pdf"
    ],
    "stained-glass": [
        "Can I split a piece without changing glass quantities?",
        "Two rectangles total 6,000 mm²",
        "Three pieces of 1,500, 2,100 and 2,400 mm² keep both material totals",
        "panel.svg",
        "panel.dxf"
    ],
    "quilting": [
        "How much fabric does the larger grid need?",
        "The pattern lists 18 inches where 22½ are needed",
        "Moving from 12 to 20 blocks requires 36 inches and preserves the other size",
        "audit-wrong-yardage.json",
        "kit.json"
    ],
    "subtitles": [
        "Which subtitles cross a cut?",
        "Four cuts leave six cues to review across two SRT tracks",
        "After those decisions the Korean cue at 9.000 s starts at 5.800 s",
        "workflow-result.json",
        "recut.zip"
    ],
    "lighting": [
        "Which DMX slots collide?",
        "Three fixtures match by UUID or an explicit mapping",
        "The update overlaps slots 5–8 in universe 1, so the original handoff stays intact",
        "handoff.csv",
        "review-rejected.json"
    ]
}


def example_for(item, base):
    domain = item["domain"]
    question, before, after, first, second = CASES[domain]
    prefix = f"examples/verified/{domain}"
    sample = ROOT / prefix / "sample"
    evidence = json.loads((sample / "workflow-result.json").read_text(encoding="utf-8"))
    if (evidence["domain"] != domain or evidence["version"] != item["version"]
            or evidence["package_source"] != item["release_assets"][0]["sha256"]
            or not evidence["checks"] or not all(x is True for x in evidence["checks"].values())
            or evidence["input_kind"] != "synthetic" or evidence["ok"] is not True):
        raise ValueError(f"Stale workflow evidence for {domain}")

    files = {}
    for name in [*evidence["artifacts"], "workflow-result.json"]:
        file = sample / name
        if not file.resolve().is_relative_to(sample.resolve()):
            raise ValueError(f"Invalid sample path in {domain}")
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        if name != "workflow-result.json" and evidence["sha256"].get(name) != digest:
            raise ValueError(f"Artifact differs from evidence for {domain}")
        files[name] = {"url": f"{RAW}/{prefix}/sample/{quote(name)}", "sha256": digest}

    args = ["python", "tools/try_workflow.py", domain]
    checkout = None
    if domain in ("weaving", "quilting", "subtitles", "lighting"):
        local = ["python", "-I", "-S", "-B", "tools/try_workflow.py", domain]
        checkout = {
            "cwd": "extracted repository root", "source": ARCHIVE, "python": "3.12",
            "run_argv": [*local, "--checkout", "--out", f"local-{domain}"],
            "verify_argv": [*local, "--verify", f"local-{domain}"],
            "summary_argv": [*local, "--summary", f"local-{domain}"],
            "cli_prefix": ["python", "-I", "-S", "-B", "tools/source_cli.py", domain],
            "package_install": False, "network_after_extraction": False,
            "notes": "Uses local source. Creates a fresh output directory.",
        }
    result = f"trial-{domain}"
    return {
        "question": question, "before": before, "after": after,
        "summary_files": [first, second], "files": files,
        "evidence_url": f"{base}tasks/{domain}/result.json",
        "input_kind": "synthetic", "source_commit": SOURCE,
        "guide_url": f"{REPO}/blob/{SOURCE}/{prefix}/README.md",
        "checkout_zip": ARCHIVE, "cwd": "extracted repository root",
        "local_source": checkout,
        "runner": "Python 3.12", "plan_argv": [*args, "--plan"],
        "run_argv": [*args, "--out", result], "verify_argv": [*args, "--verify", result],
        "summary_argv": [*args, "--summary", result],
        "verify_sample_argv": [*args, "--verify", f"{prefix}/sample"],
        "side_effects": "Run downloads a verified package, installs dependencies temporarily and creates local files. Plan and verify work offline.",
        "feedback": "No automatic uploads. Obtain permission before posting any optional public report.",
    }, evidence


def render_example(card, domain):
    first, second = card["summary_files"]
    links = []
    for filename in (first, second):
        href = escape(card["files"][filename]["url"])
        links.append(f'<a href="{href}">{escape(filename)}</a>')
    plan, run, verify = (" ".join(card[key + "_argv"]) for key in ("plan", "run", "verify"))
    extra = {
        "publishing": " Provide Typst 0.15.1 and the pinned font via ADP_FONT_DIR first.",
        "garment": " Also install Node.js 22+ and npm.",
    }.get(domain, "")
    offline, summary = "", escape(" ".join(card["summary_argv"]))
    if local := card.get("local_source"):
        summary = escape(" ".join(local["summary_argv"]))
        exception = " Quilt PDF review requires the installed PDF extra." if domain == "quilting" else ""
        offline = f"""<details class="local-example">
<summary>Run offline with Python 3.12</summary>
<p>Extract the <a href="{ARCHIVE}">tested source ZIP</a>. From its root, use a fresh output folder.
These commands run the bundled example directly from local source and recheck the outputs.</p>
<pre><code>{escape(" ".join(local['run_argv']))}
{escape(" ".join(local['verify_argv']))}</code></pre>
<p>No package installation or network connection is needed after extraction.{exception}
The receipt identifies the source as <code>local-checkout</code>.</p>
</details>"""
    return f"""<section class="worked" aria-labelledby="example">
<p class="eyebrow">Verified example · synthetic input</p>
<h2 id="example">{escape(card['question'])}</h2>
<dl class="contrast">
<div><dt>Before</dt><dd>{escape(card['before'])}</dd></div>
<div><dt>After</dt><dd>{escape(card['after'])}</dd></div>
</dl>
<p class="filelinks">{" ".join(links)} <a href="result.json">Checked result (JSON)</a></p>
{offline}
<details class="archive-example"><summary>Run with the published package</summary>
<p>Extract the <a href="{ARCHIVE}">tested project ZIP</a>. Start in its root directory with Python 3.12.{extra}
Read the <a href="{card['guide_url']}">example guide</a> and review the plan before running.</p>
<pre><code>{escape(plan)}
{escape(run)}
{escape(verify)}</code></pre>
<p>The middle command downloads the package, checks its digest, installs dependencies temporarily and creates a new local folder. Plan and verify work offline. Nothing is uploaded.</p>
</details>
<details class="share-example"><summary>Check or share your result</summary>
<p>Use the output folder from your run. This local check prints a short summary and sends nothing.</p>
<pre><code>{summary}</code></pre>
<p>Replace the last argument if your folder has a different name.
You can <a href="{REPO}/issues/new?template=workflow.yml">report a blocker or result</a> on GitHub.
Copy just the <code>summary</code> field and add what you observed. Reports are optional and public.
Leave out source files and private details. Agents need user permission to post.</p>
</details></section>"""


STYLE = """
.worked { background: #fff; border: 1px solid #c7d6cd; border-radius: .8rem; padding: clamp(1rem, 3vw, 1.6rem); margin-bottom: 1.6rem; }
.worked h2 { margin: .35rem 0 1rem; letter-spacing: -.02em; font-size: 1.45rem; }
.eyebrow, .contrast dt { font-size: .78rem; letter-spacing: .07em; text-transform: uppercase; font-weight: 700; color: #365949; margin: 0; }
.contrast { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap: .75rem; margin: 0; }
.contrast div { padding: .9rem 1rem; border-radius: .5rem; background: #f0f1ed; }
.contrast div + div { background: #e3f3e8; }
.contrast dd { margin: .35rem 0 0; font-weight: 520; line-height: 1.45; }
.filelinks { display: flex; flex-wrap: wrap; gap: .25rem 1rem; font-size: .94rem; }
.worked summary { cursor: pointer; color: #134c38; font-weight: 650; border-top: 1px solid #d6dfd9; padding-top: .75rem; }
.worked summary:focus-visible { outline: 2px solid #155441; }
.worked details + details { margin-top: .75rem; }
.worked pre { white-space: pre-wrap; overflow-wrap: anywhere; }
.worked pre code { overflow-wrap: anywhere; }
article, th, td, code, .tasks a { overflow-wrap: anywhere; }
pre code { overflow-wrap: normal; }
"""
