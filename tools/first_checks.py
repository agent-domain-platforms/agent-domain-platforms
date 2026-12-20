"""Package-specific first checks, kept separate from synthetic replay commands."""
from __future__ import annotations

import hashlib
from html import escape
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"domain", "task", "inputs", "commands", "inspect", "writes", "limit", "fixture"}
# A step may require a decision or the preceding response. Never concatenate steps.
CONDITIONS = {
    "stained-glass": {2: "Optional. Use an outline ID returned above and your actual reference dimensions."},
    "quilting": {1: "Optional. Supply a supported text PDF and install the PDF extra first."},
    "weaving": {1: "Continue only if the draft is supported.",
                2: "Replace IMPORT_REF with result.ref from import. Choose the repeat edges and float limit."},
}


def setup_ref(tag):
    # The reviewed install guides were improved after the immutable release.
    return {
        "v0.1.0-alpha.9": "6afa5a40560d8206dbf87dff8513748d9eca2c0f",
        "v0.1.0-alpha.10": "19b845fbe2f8b7c17875456193a65ed743322352",
    }.get(tag, tag)


def release_install(item, tag):
    archive = item["release_assets"][0]
    name = archive["filename"]
    npm = item["domain"] == "garment"
    suffix = ".tgz" if npm else ".whl"
    folder = f"https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/{tag}/"
    if not (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) and name.endswith(suffix)
            and re.fullmatch(r"v[0-9][A-Za-z0-9.-]*", tag) and archive["url"] == folder + name
            and re.fullmatch("[0-9a-f]{64}", archive["sha256"]) and archive["size_bytes"] > 0):
        raise ValueError(f"Invalid release archive for {item['domain']}")
    args = ["npm", "install", "--no-audit", "--no-fund"] if npm else ["python", "-m", "pip", "install"]
    return {**archive, "manifest_url": folder + "release-manifest.json",
            "checksums_url": folder + "SHA256SUMS", "local_argv": [*args, "./" + name],
            "requires_verified_archive": True,
            "environment": "consumer npm project" if npm else "activated Python virtual environment"}


def prepare(item, entry, repo, base):
    domain = item["domain"]

    def check(ok, field):
        if not ok:
            raise ValueError(f"{domain} has an invalid first check field {field}")

    check(set(entry) == FIELDS and entry["domain"] == domain, "domain or schema")
    for field, count in [("inputs", 4), ("commands", 3)]:
        check(isinstance(entry[field], list) and 0 < len(entry[field]) <= count, field)
    for key, value in entry.items():
        for text in value if key in ("inputs", "commands") else [value]:
            check(isinstance(text, str) and text.strip() == text and text and text.isprintable(), key)
    fixture = PurePosixPath(entry["fixture"])
    check(not fixture.is_absolute() and ".." not in fixture.parts and "\\" not in str(fixture)
          and not re.search(r"[:#?]", str(fixture)), "fixture")
    folder = (ROOT / item["source"]).resolve()
    path = (folder / fixture).resolve()
    check(path.is_relative_to(folder) and path.is_file(), "fixture")
    prefix = (["npm", "exec", "--offline", "--"] if domain == "garment" else []) + [item["cli"]]
    steps = []
    conditions = CONDITIONS.get(domain, {})
    for i, command in enumerate(entry["commands"]):
        args = command.split()
        check(args[:len(prefix)] == prefix and len(args) > len(prefix)
              and all(re.fullmatch(r"[\w.-]+", part, re.ASCII) and part not in (".", "..") for part in args),
              "commands")
        step = {"argv_template": args}
        if i in conditions:
            step["condition"] = conditions[i]
        steps.append(step)
    check(all(i < len(steps) for i in conditions), "conditional steps")
    tag = item["release_assets"][0]["url"].split("/download/")[1].split("/")[0]
    version_path = ["package", "version"] if domain == "garment" else ["version"]
    actual = json.loads((ROOT / item["capability"]).read_text(encoding="utf-8"))
    for key in version_path:
        actual = actual[key]
    check(actual == item["version"], "version")
    pointer = item["capability_response_pointer"] + "/" + "/".join(version_path)
    return {
        "domain": domain, "version": item["version"], "release_tag": tag,
        "task": entry["task"], "inputs": entry["inputs"], "steps": steps,
        "cwd": item["source"], "requires_installed_cli": True,
        "version_check": {"argv": item["capability_argv"], "json_pointer": pointer,
                          "expected": actual, "stop_on_mismatch": True},
        "setup_url": f"{repo}/blob/{setup_ref(tag)}/{item['readme']}",
        "release_readme_url": f"{repo}/blob/{tag}/{item['readme']}",
        "release_install": release_install(item, tag),
        "fixture_url": f"{repo}/blob/{tag}/{item['source']}/{quote(str(fixture))}",
        "url": f"{base}tasks/{domain}/#your-files",
        "json_url": f"{base}tasks/{domain}/first-check.json",
        "inspect": entry["inspect"], "writes": entry["writes"], "limit": entry["limit"],
        "instructions": "Use local copies. Substitute your paths, values and any returned IDs. "
                        "Stop on errors. Review each step and its conditions before proceeding.",
    }


def sample_inputs(card, checkout, spec=None):
    """Bind reviewed sample files to template arguments without running any of them."""
    domain = card["domain"]
    path = ROOT / "docs" / "first-checks" / "inputs" / f"{domain}.json"
    if spec is None:
        spec = json.loads(path.read_bytes())
    if spec.get("domain") != domain or not spec.get("inputs"):
        raise ValueError(f"Missing input map for {domain}")
    folder = (checkout / card["cwd"]).resolve()
    expected = {}
    for step in card["steps"]:
        args = step["argv_template"]
        for index, arg in enumerate(args):
            if index and args[index - 1] in ("--state", "--store"):
                continue
            if arg.endswith((".json", ".srt", ".wif", ".pdf", ".svg", ".mvr", ".csv")):
                # Optional follow-up commands can reuse a required primary input.
                required = not step.get("condition", "").startswith("Optional")
                expected[arg] = expected.get(arg, False) or required
    if domain == "lighting":
        # The example's front-02 row needs this map at propose, after both imports.
        expected["fixture-map.json"] = True
    seen = set()
    records = []
    for row in spec["inputs"]:
        source, target = row["source"], row["target"]
        if (not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.[a-z0-9]+", source)
                or source in seen or target not in expected or row["required"] is not expected[target]
                or not row["note"].isprintable() or not row["note"].strip()):
            raise ValueError(f"Invalid sample mapping for {domain}: {source}")
        del expected[target]
        seen.add(source)
        file = (folder / source).resolve()
        mode = {"publishing": "wrap", "stained-glass": "generate"}.get(domain, "copy")
        if (not file.is_relative_to(folder) or not file.is_file() or row["mode"] != mode
                or (mode == "copy" and file.suffix != PurePosixPath(target).suffix)):
            raise ValueError(f"Invalid sample source for {domain}: {source}")
        location = card["release_readme_url"].rsplit("/", 1)[0] + "/" + quote(source)
        records.append({**row, "url": location, "sha256": hashlib.sha256(file.read_bytes()).hexdigest()})
    if expected or not any(r["url"] == card["fixture_url"] for r in records):
        raise ValueError(f"Incomplete reference inputs for {domain}")
    return {"relative_to": card["cwd"], "synthetic": True, "files": records}


def first_check(item, repo, base):
    path = ROOT / "docs" / "first-checks" / (item["domain"] + ".json")
    card = prepare(item, json.loads(path.read_text(encoding="utf-8")), repo, base)
    card["sample_inputs"] = sample_inputs(card, ROOT)
    return card


def index_lines(tasks):
    """Keep both plain-text entry points in sync with the file checks."""
    yield ("Open a task to review supported inputs, working directory and side effects. "
           "The package link gives installation instructions. Before using your files, "
           "check the installed CLI with the listed argument array. Stop if the JSON "
           "pointer is missing or its value differs from the package version.")
    yield ""
    for task in tasks:
        card = task["first_check"]
        check = card["version_check"]
        yield (f"- [{task['title']}]({card['json_url']}) · "
               f"[{task['name']} {check['expected']}]({card['setup_url']}) · "
               f"`{json.dumps(check['argv'])}` → `{check['json_pointer']}`")


def render_download(card):
    """Use the same installation contract on task, example and integration pages."""
    version = card["version_check"]
    install = card["release_install"]
    return f"""<details class="fit download" id="release"><summary>Download the GitHub release and verify its SHA-256</summary>
<p>Review the <a href="{escape(card['setup_url'])}">prerequisites</a> first.
Use this release file instead of searching a registry for the repository name.
Save <a href="{escape(install['url'])}">{escape(install['filename'])}</a> ({install['size_bytes']:,} bytes).
Match the filename, version and SHA-256 with the <a href="{escape(install['manifest_url'])}">manifest</a>
and <a href="{escape(install['checksums_url'])}">checksums</a>. Stop on any mismatch.</p>
<pre><code>SHA-256  {escape(install['sha256'])}</code></pre>
<p>In your {escape(install['environment'])}, run this from the directory containing the verified file.
The package manager may fetch dependencies.</p>
<pre><code>{escape(" ".join(install['local_argv']))}</code></pre>
<p>Check the installed version before opening any input files.</p>
<pre><code>{escape(" ".join(version["argv"]))}</code></pre>
<p>Expect <code>{escape(version["expected"])}</code> at <code>{escape(version["json_pointer"])}</code>.
Stop if the field is missing or different.</p>
</details>"""


def render(card):
    fields = "".join(f"<li>{escape(text)}</li>" for text in card["inputs"])
    samples = "".join(
        f'<li><a href="{escape(r["url"])}"><code>{escape(r["source"])}</code></a>'
        f' → <code>{escape(r["target"])}</code>{" (optional)" if not r["required"] else ""}'
        f'<p>{escape(r["note"])}</p></li>' for r in card["sample_inputs"]["files"]
    )
    version = card["version_check"]
    parts = []
    for step in card["steps"]:
        if step.get("condition"):
            parts.append(f'<p>{escape(step["condition"])}</p>')
        command = escape(" ".join(step["argv_template"]))
        parts.append(f"<pre><code>{command}</code></pre>")
    alternative = ""
    if local := card.get("local_alternative"):
        exception = " Skip the optional PDF command." if card["domain"] == "quilting" else ""
        alternative = f"""<details class="source"><summary>Use the source ZIP without installing</summary>
<p>Extract the <a href="{escape(local['source'])}">tested ZIP</a>. In <code>{escape(card['cwd'])}</code>,
use Python 3.12 and run the following check.</p>
<pre><code>{escape(" ".join(local["version_argv"]))}</code></pre>
<p>Confirm <code>{escape(local['version_pointer'])}</code> is <code>{escape(local['expected'])}</code>.
For the file commands below, replace the installed CLI name with this prefix.{exception}</p>
<pre><code>{escape(" ".join(local['replace_installed_cli_with']))}</code></pre>
</details>"""
    return f"""<section class="own" aria-labelledby="your-files">
<h2 id="your-files">Use your own files</h2>
<p>{escape(card["task"])}</p>
<p><strong>Check the fit first.</strong> {escape(card["limit"])}</p>
<p><a href="{escape(card["setup_url"])}">Set up version {escape(card["version"])}</a> ·
<a href="{escape(card["fixture_url"])}">Reference file</a> ·
<a href="first-check.json">First check (JSON)</a></p>
<p><a href="#release">Download and verification instructions</a></p>
{alternative}
<details class="samples"><summary>Prepare the example files</summary>
<p>Use synthetic inputs from <code>{escape(card["cwd"])}</code>. Work with fresh copies.
Each SHA-256 in the JSON guide covers the source file before preparation.</p>
<ul>{samples}</ul></details>
<details class="commands"><summary>Inputs, commands and what to check</summary>
<p>Start in <code>{escape(card["cwd"])}</code>. {escape(card["instructions"])}</p>
<p>For an installed package, check which installation your shell uses before opening your files.</p>
<pre><code>{escape(" ".join(version["argv"]))}</code></pre>
<p>Read <code>{escape(version["json_pointer"])}</code> in the JSON response.
If it is missing or differs from <code>{escape(version["expected"])}</code>, stop and check your environment and PATH.</p>
<ul>{fields}</ul>
<p><strong>Local changes.</strong> {escape(card["writes"])}</p>
{''.join(parts)}
<p><strong>Read the result.</strong> {escape(card["inspect"])}</p>
</details></section>"""


STYLE = """.own { border-block: 1px solid #c9d4cc; margin: 2rem 0; padding-block: 1.25rem; overflow-wrap: anywhere; }
.own h2 { margin-top: 0; }
.own summary { font-weight: 650; cursor: pointer; color: #155441; }
.own details + details { margin-top: .6rem; }
.own pre { white-space: pre-wrap; overflow-wrap: anywhere; }
.own li + li { margin-top: .45rem; }
.own a, .own summary { text-underline-offset: .18em; }
.own summary:focus-visible { outline: 2px solid #155441; outline-offset: 3px; }
"""
