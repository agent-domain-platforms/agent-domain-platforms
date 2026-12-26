"""Build the static discovery pages for Agent Domain Platforms."""

import argparse
import csv
import hashlib
import json
import posixpath
import re
import subprocess
from html import escape
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree

from markdown import Markdown
from markdown.treeprocessors import Treeprocessor

from build_organization_site import TABLEBRANCH
import check_commands
import check_skill
import first_checks
import observed_checks
import preview_guides
import repository_examples
import selection_guide
import validation_index
import workflow_examples
import workflow_report
import workflow_routes

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://agent-domain-platforms.github.io/agent-domain-platforms/"
SKILL_REF = "skills-v0.1.7"
SKILL_REFS = {}
OWNER_REPO = "agent-domain-platforms/agent-domain-platforms"
REPOSITORY_EXAMPLES = repository_examples.build(OWNER_REPO)
REPO = f"https://github.com/{OWNER_REPO}"
REPORT_URL = f"{REPO}/issues/new?template=workflow.yml"
INDEX = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/capabilities.json"
RAW_SITE = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/site/"
LICENSE = f"{REPO}/blob/main/LICENSE"
NAME = "Agent Domain Platforms"
SKILLS = {
    "quilting": ("quilt-cutting-list", "quilt-cutting-list"),
    "subtitles": ("retime-srt-cuts", "retime-srt-cuts"),
    "lighting": ("mvr-dmx-patch", "mvr-dmx-patch"),
    "publishing": ("pdf-product-cards", "product-cards"),
    "weaving": ("wif-weaving", "wif"),
    "garment": ("freesewing-sandy-pattern", "sandy"),
    "packaging": ("ean13-label-editing", "ean13"),
    "stained-glass": ("stained-glass-panels", "stained-glass"),
}
INTEGRATIONS = {
    "publishing": ("typst-publishing", "Typst product-card PDF workflow"),
    "weaving": ("wif-interoperability", "WIF interoperability example"),
    "garment": ("freesewing-sandy", "FreeSewing Sandy pattern workflow"),
    "packaging": ("pymupdf-zxing-label", "PyMuPDF and ZXing label readback"),
    "stained-glass": ("ezdxf-stained-glass", "ezdxf stained-glass readback"),
    "quilting": ("openpyxl-quilting", "Read a quilt cutting list back from Excel with openpyxl"),
    "subtitles": ("pysubs2-subtitles", "pysubs2 bilingual SRT readback"),
    "lighting": ("pymvr-lighting", "Match an MVR design to a handoff CSV by UUID with pymvr"),
}
OUTPUTS = {}


def github_file(path, ref="main"):
    return f"{REPO}/blob/{ref}/{path}"


class RepositoryLinks(Treeprocessor):
    """Resolve Markdown links against each source guide's path."""

    def __init__(self, source):
        super().__init__()
        self.source = source

    def run(self, tree):
        for link in tree.iter("a"):
            destination = urlsplit(link.get("href", ""))
            if destination.scheme or destination.netloc or not destination.path:
                continue
            relative = posixpath.normpath(posixpath.join(self.source.parent.as_posix(), destination.path))
            if not (ROOT / relative).is_file():
                raise ValueError(f"{self.source}: missing link target {relative}")
            target = urlsplit(github_file(relative))
            link.set("href", urlunsplit(target._replace(query=destination.query, fragment=destination.fragment)))


def render_guide(source):
    title, body = (ROOT / source).read_text(encoding="utf-8-sig").split("\n", 1)
    if not title.startswith("# "):
        raise ValueError(f"{source} must start with a level-one heading")
    extensions = ["fenced_code", "tables"]
    if source == Path("docs/discovery.md"):
        extensions.append("toc")  # Stable anchors for discovery links in llms.txt.
    renderer = Markdown(extensions=extensions)
    renderer.treeprocessors.register(RepositoryLinks(source), "repository_links", 5)
    return title[2:].strip(), renderer.convert(body)


def task_guide(domain):
    return render_guide(Path(f"docs/tasks/{domain}.md"))


def write(path, content):
    OUTPUTS[path] = content if isinstance(content, bytes) else content.encode("utf-8")


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def page(title, description, url, content, relative_root, app=None, language="en"):
    ko = language == "ko"
    alternate = (f'<link rel="alternate" type="application/feed+json" href="{BASE}feed.json">\n'
                 if url == BASE else "")
    structured_data = ""
    if app is not None:
        structured_data = (
            '<script type="application/ld+json">\n'
            + json_text(app).replace("<", "\\u003c")
            + "\n</script>\n"
        )
    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{escape(url)}">
{alternate}<link rel="stylesheet" href="{relative_root}site.css">
{structured_data}</head>
<body>
<a class="skip" href="#main">{"본문으로 이동" if ko else "Skip to content"}</a>
<header class="shell"><nav aria-label="{'주 메뉴' if ko else 'Main navigation'}">
  <a href="{relative_root}">{NAME}</a>
  <a href="{relative_root}catalog.json">{"JSON 목록" if ko else "JSON catalog"}</a>
  <a href="{relative_root}discovery/">{"검색과 설치" if ko else "Find and install"}</a>
  <a href="{relative_root}integrations/">{"연동 예제" if ko else "Integration examples"}</a>
  <a href="{REPO}">GitHub</a>
</nav></header>
<main class="shell" id="main">
{content}
</main>
<footer class="shell">
  <a href="{LICENSE}">Apache-2.0</a>
  <a href="{relative_root}llms.txt">{"텍스트 목록" if ko else "Plain-text index"}</a>
  <a href="{relative_root}sitemap.xml">{"사이트맵" if ko else "Sitemap"}</a>
</footer>
</body>
</html>
"""


def skill_data(domain, ref):
    name, term = SKILLS[domain]
    path = f"skills/{name}/SKILL.md"
    content = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
    return {
        "name": name,
        "reference": ref,
        "url": github_file(path, ref),
        "raw_url": f"https://raw.githubusercontent.com/{OWNER_REPO}/{ref}/{path}",
        "sha256": hashlib.sha256(content).hexdigest(),
        "search": f"gh skill search {term}",
        "preview": f"gh skill preview {OWNER_REPO} {name}@{ref}",
        "install": f"gh skill install {OWNER_REPO} {name}@{ref} --agent codex --scope project",
    }


TASK_WORDS = {
    "publishing": "typst csv catalog",
    "weaving": "wif float",
    "garment": "skirt waistband",
    "packaging": "barcode quiet zone",
    "stained-glass": "stained glass seam",
    "quilting": "quilt yardage",
    "subtitles": "srt cut list",
    "lighting": "dmx overlap",
}


def discovery_commands(platform, skill):
    words = TASK_WORDS[platform["domain"]].split()
    query = ["gh", "search", "repos", "--topic", "agent-skills",
             "--json", "fullName,description,url", "--limit", "30", *words]
    source = platform["source_distribution"]
    if source.get("kind") == "monorepo":
        preview = skill["preview"].split()
    else:
        name = source["url"].removeprefix("https://github.com/")
        if not re.fullmatch("agent-domain-platforms/[a-z0-9-]+", name) or not re.fullmatch(
                "[0-9a-f]{40}", source["commit"]):
            raise ValueError("Unexpected distribution for Skill preview")
        preview = ["gh", "skill", "preview", name, skill["name"] + "@" + source["commit"]]
    return {"search_argv": query, "preview_argv": preview, "installs": False}


def skill_section(skill, commands):
    search = " ".join(commands["search_argv"])
    preview = " ".join(commands["preview_argv"])
    install = skill["install"]
    return f"""<section aria-labelledby="skill">
<h2 id="skill">Optional agent skill</h2>
<p>Try a <a href="{escape(skill['url'])}">Skill guide</a> or find repositories by task.
Pass each search word separately. Compare results and check the repository before previewing this example.</p>
<details><summary>Check a copy from another directory</summary>
<p>Compare the SHA-256 of the unmodified SKILL.md file with the
<a href="{escape(skill['raw_url'])}">pinned source</a> at <code>{escape(skill['reference'])}</code>.
If they differ, inspect the source before using the guide. A directory's rendered page can differ from the file.</p>
<pre><code>{skill['sha256']}</code></pre></details>
<pre><code>{escape(search)}
{escape(preview)}</code></pre>
<p>The preview uses the source snapshot. The optional installation below uses the centrally tagged guide.
Review the guide and get permission before installing it for this Codex project.</p>
<pre><code>{escape(install)}</code></pre>
<p><a href="https://cli.github.com/manual/gh_skill_install">GitHub CLI skill installation manual</a></p>
</section>"""


def checked_scope(record, recipe):
    """Keep reviewed limits tied to the script that was actually inspected."""
    if (set(record) != {"checks", "limit", "mode", "script_sha256"}
            or record["mode"] != recipe["mode"]
            or record["script_sha256"] != recipe["script_sha256"]
            or any(not isinstance(record[k], str) or not record[k].isprintable()
                   or not record[k].strip() or len(record[k]) > 160 for k in ("checks", "limit"))):
        raise ValueError(f"Review the integration scope for {recipe['url']}")
    return {k: record[k] for k in ("checks", "limit")}


def integration_recipe(platform):
    """Keep a replay of saved files distinct from a run of the package itself."""
    domain = platform["domain"]
    slug, title = INTEGRATIONS[domain]
    runner = {"publishing": "run.py", "garment": "run.mjs"}.get(domain, "check.py")
    script = Path("integrations") / slug / runner
    uses_cli = domain not in {"lighting", "quilting"}
    guide = (ROOT / "docs/integrations" / f"{slug}.md").read_text(encoding="utf-8")
    if uses_cli:
        asset = platform["release_assets"][0]
        if asset["filename"] not in guide or platform["version"] not in asset["filename"]:
            raise ValueError(f"{domain}: check the integration against the current package")
    recipe = {
        "title": title,
        "url": f"{BASE}integrations/{slug}/",
        "source_url": f"{REPO}/tree/main/integrations/{slug}",
        "mode": "package_workflow" if uses_cli else "sample_readback",
        "cli_version": platform["version"] if uses_cli else None,
        "cli_version_role": "setup_target" if uses_cli else None,
        "script_url": github_file(script.as_posix()),
        "script_sha256": hashlib.sha256((ROOT / script).read_bytes()).hexdigest(),
    }
    if not uses_cli:
        if f"CLI {platform['version']}" not in guide:
            raise ValueError(f"{domain}: verify a fresh export with the current CLI")
        # The sample script reads saved files. The caller runs this separate
        # command with their own paths and checks both the exit code and JSON.
        if domain == "quilting":
            args = ["verify-export", "{kit_json}"]
            pointer = "/valid"
            scope = "Check kit contents and table consistency. Verify store provenance separately."
        elif domain == "lighting":
            args = ["--store", "{store}", "verify-csv", "--revision", "{revision}",
                    "--file", "{handoff_csv}"]
            pointer = "/ok"
            scope = "Compare CSV rows with the committed patch in the original store."
        else:
            raise ValueError(f"{domain}: specify how to check new exports")
        recipe["fresh_export_check"] = {
            "cli_version": platform["version"],
            "argv_template": [platform["cli"], *args],
            "success": {"exit_code": 0, "json_pointer": pointer, "equals": True},
            "scope": scope,
        }
    return recipe


def task_entry(platform, title, url, skill):
    package_tag = platform["release_assets"][0]["url"].split("/download/")[1].split("/")[0]
    prerequisites = []
    for item in platform["prerequisites"]:
        entry = item.copy()
        if "instructions" in entry:
            entry["instructions"] = github_file(entry["instructions"], package_tag)
        prerequisites.append(entry)
    entry = {
        "domain": platform["domain"],
        "name": platform["name"],
        "title": title,
        "url": url,
        "description": platform["intent"],
        "version": platform["version"],
        "license": platform["license"],
        "cli": platform["cli"],
        "readme_url": github_file(platform["readme"], first_checks.setup_ref(package_tag)),
        "release_readme_url": github_file(platform["readme"], package_tag),
        "install_argv": platform["install_argv"],
        "released_capability_url": platform["released_capability_url"],
        "release_assets": platform["release_assets"],
        "capability_argv": platform["capability_argv"],
        "capability_response_pointer": platform["capability_response_pointer"],
        "prerequisites": prerequisites,
        "selection_hints": platform["selection_hints"],
        "optional_agent_skill": skill,
        "discovery": discovery_commands(platform, skill),
        "source_distribution": platform["source_distribution"],
        "integration_example": integration_recipe(platform),
    }
    domain = platform["domain"]
    if package_tag == "v0.1.0-alpha.10" and domain in ("weaving", "garment"):
        # Keep the CLI response and release fingerprint intact, including in shallow clones.
        corrections = json.loads((ROOT / "docs/availability-alpha10.json").read_bytes())[domain]
        entry["capability_corrections"] = corrections
    return entry


def catalog_csv_example(platform, package_links, setup_url):
    """Keep the table import distinct from the two fixed product cards."""
    folder = Path("examples/decisions/publishing/table-csv")
    path = "tasks/publishing/csv-to-pdf/"
    url = BASE + path
    title = "How do I turn a CSV price list into an A4 PDF catalog with Typst?"
    summary, body = render_guide(folder / "README.md")
    source = github_file((folder / "csv_to_init.py").as_posix())
    sample = github_file((folder / "sample.csv").as_posix())
    with (ROOT / folder / "sample.csv").open(encoding="utf-8-sig", newline="") as stream:
        header, *rows = csv.reader(stream, strict=True)
    if header != ["id", "name", "price", "spec"] or not rows or any(len(row) != 4 for row in rows):
        raise ValueError("Expected the four-column catalog sample")
    columns = "".join(f'<th scope="col">{escape(key)}</th>' for key in header)
    cells = "".join("<tr>" + "".join(f"<td>{escape(field)}</td>" for field in row) + "</tr>"
                    for row in rows)
    proof = (ROOT / folder / "public-result.json").read_text(encoding="utf-8").encode("utf-8")
    record = json.loads(proof)
    old, new = record["before"], record["after"]
    ids = [row[0] for row in rows]
    if (not record["ok"] or not record["synthetic"] or record["profile"] != "catalog-table-a4@1"
            or old["row_ids"] != ids or new["row_ids"] != ids
            or old["prices"] != [row[2] for row in rows]
            or new["prices"] != ["000790" if row[0] == "007" else row[2] for row in rows]
            or not record["checks"]["csv_and_previous_pdf_unchanged"]
            or not record["checks"]["independent_pdf_cells_match"]):
        raise ValueError("Verify both PDF editions against the input rows")
    index = ids.index("007")
    initial_price, updated_price = escape(old["prices"][index]), escape(new["prices"][index])
    editions = []
    for filename in ("before.pdf", "after.pdf"):
        pdf = (ROOT / folder / filename).read_bytes()
        digest = hashlib.sha256(pdf).hexdigest()
        if digest != record["artifacts"][filename]:
            raise ValueError(f"CSV catalog evidence mismatch for {filename}")
        write(path + filename, pdf)
        editions.append({"url": url + filename, "sha256": digest})
    write(path + "verification.json", proof)
    section, extra = observed_checks.replay_for(platform, "csv-to-pdf", proof, BASE, write)
    content = f"""<article class="measurement">
<p class="eyebrow">catalog-table-a4@1 · Synthetic data</p>
<h1>{title}</h1>
{package_links}
<p>Comparing two price lists? <a href="{escape(setup_url)}#plan-edits-from-two-csv-snapshots">Plan edits
from two snapshots with Alpha 10</a>. Both lists must have the same unique IDs in the same order.
Check the proposed price cell before applying it.</p>
{section}
<p>The saved Alpha 9 PDFs below show a single-file import followed by a direct row edit.</p>
<p>Keep row IDs and prices as strings. The converter prepares an input request.
The publishing CLI renders and checks the PDF.</p>
<table><caption>Input from <a href="{sample}">sample.csv</a></caption>
<thead><tr>{columns}</tr></thead><tbody>{cells}</tbody></table>
<p>In the second PDF, the price for row <code>007</code> changes from
<code>{initial_price}</code> to <code>{updated_price}</code>. Both other prices and the
original PDF stay unchanged.</p>
<p><a href="before.pdf">Original PDF</a> · <a href="after.pdf">Revised PDF</a> ·
<a href="{source}">Inspect the converter</a> · <a href="verification.json">Read the test result</a></p>
{body}
<p>Need photos? <a href="../card-overflow/#inputs">Check the two-card input requirements</a>.
<a href="../">See all publishing workflows</a>.</p></article>"""
    write(path + "index.html", page(title, summary, url, content, "../../../"))
    return {
        **extra, "title": title, "url": url, "input_kind": "synthetic",
        "evidence_url": url + "verification.json",
        "files": [{"url": url + "verification.json", "sha256": hashlib.sha256(proof).hexdigest()}, *editions],
        "prepare": {
            "profile": "catalog-table-a4@1", "header": header, "encoding": "UTF-8 with optional BOM",
            "source": source, "sample": sample, "cwd": "central repository root",
            "argv_template": ["python", "-I", "-S", "-B", (folder / "csv_to_init.py").as_posix(),
                              "--input", "<csv>", "--output", "<new-request.json>"],
            "success": "ready_for_init", "refusal": "blocked", "status_pointer": "/status",
            "requirements": "Python 3.11+ standard library and a directory supporting hard links for the request.",
            "limits": "Text table only. Requires a new local output path. Rendering and validation are separate.",
        },
    }


def release_panel(platform, intake):
    """Show the source name and the installable package together at the point of entry."""
    source = platform["source_distribution"]
    check = intake["version_check"]
    if (platform["domain"] != intake["domain"] or platform["version"] != intake["version"]
            or check["expected"] != platform["version"] or platform["cli"] not in check["argv"]
            or first_checks.release_install(platform, intake["release_tag"]) != intake["release_install"]):
        raise ValueError(f"Release and first check disagree for {platform['domain']}")
    return (
        '<div class="release">'
        f'<p><a href="{escape(source["url"])}">{escape(distribution_name(platform))}</a>'
        f' · Current package <code>{escape(platform["name"])} {escape(platform["version"])}</code>'
        f' · CLI <code>{escape(platform["cli"])}</code></p>'
        f'{first_checks.render_download(intake)}</div>'
    )


def package_navigation(platform, intake, task_path):
    """Both kinds of example point back to the same version and workflow checks."""
    return (
        f'{release_panel(platform, intake)}'
        f'<p><a href="{escape(intake["setup_url"])}">Installation guide</a>'
        f' · <a href="{task_path}#your-files">Supported inputs</a>'
        f' · <a href="{task_path}first-check.json">Version check (JSON)</a></p>'
        f'<p><a href="{task_path}#workflows">Choose a workflow for this package</a>'
        f' · <a href="{BASE}workflows.json">Compare all workflows (JSON)</a></p>'
    )


def distribution_name(task):
    source = task["source_distribution"]
    if source.get("kind") == "monorepo":
        return task["name"]
    return source["url"].rstrip("/").rsplit("/", 1)[-1]


def evidence_version(record, current):
    """Report only the package version in the linked JSON, independent of setup and tags."""
    fields = []
    for key in ("package_version", "version", "cli_version"):
        if key not in record:
            continue
        value, pointer = record[key], "/" + key
        if isinstance(value, dict):
            value, pointer = value.get("version"), pointer + "/version"
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ValueError(f"Invalid package version in result at {pointer}")
        fields.append((value, pointer))
    if not fields:
        return dict(recorded=None, pointer=None, matches_current=None)
    if len({value for value, _ in fields}) != 1:
        raise ValueError("Conflicting package versions in result")
    version, pointer = fields[0]
    return dict(recorded=version, pointer=pointer, matches_current=version == current)


def result_link(item, label):
    info = item["evidence_version"]
    if info["recorded"] is None:
        description = "Package version absent from this result"
    else:
        status = "current" if info["matches_current"] else "different from current"
        description = f'Recorded with {escape(info["recorded"])} ({status})'
    return f'<a href="{escape(item["evidence_url"])}">{label}</a> · {description}'


def write_task(platform, skill_ref, routes, scope, validations):
    domain = platform["domain"]
    title, body = task_guide(domain)
    url = f"{BASE}tasks/{domain}/"
    example, evidence = workflow_examples.example_for(platform, BASE)
    intake = first_checks.first_check(platform, REPO, BASE)
    if example["local_source"]:
        local = example["local_source"]
        intake["local_alternative"] = {
            "source": local["source"], "cwd": intake["cwd"],
            "replace_installed_cli_with": ["python", "-I", "-S", "-B", "../../tools/source_cli.py", domain],
            "version_argv": ["python", "-I", "-S", "-B", "../../tools/source_cli.py", domain, "--version"],
            "version_pointer": "/result/version", "expected": platform["version"],
            "limitations": ("Trusted source checkout only. Skip review-pdf for this route."
                            if domain == "quilting" else "Use a trusted source checkout."),
        }
    # The example's evidence may predate the package used for new input.
    package_links = package_navigation(platform, intake, "../")
    notes = observed_checks.build_notes(platform, BASE, render_guide, page, write, package_links)
    if domain == "publishing":
        table = catalog_csv_example(platform, package_links, intake["setup_url"])
        notes.append(table)
        intake["table_csv"] = {"guide": table["url"], **table["prepare"]}
    links = "".join(f'<li><a href="{escape(n["url"])}">{escape(n["title"])}</a></li>' for n in notes)
    if domain == "quilting":
        panel = next(n for n in notes if n["url"].endswith("/fixed-center-panel/"))
        script = "examples/decisions/quilting/reproduce.py"
        panel["reproduce"] = {
            "cwd": "central repository root",
            "runtime": "Python 3.12",
            "argv": ["python", "-I", "-S", "-B", script],
            "source": github_file(script),
            "input": github_file("packages/quilting/examples/valid-original.json"),
            "expected_json": panel["evidence_url"],
            "limits": "Synthetic two-size pattern. Whole rectangular blocks and a fixed center panel.",
        }
    if domain == "publishing":
        cards = next(n["url"] for n in notes if n["url"].endswith("/card-overflow/"))
        intake["fixed_card_input_check"] = {
            "profile": "fixed-card-a4@2", "guide": cards + "#inputs", "cwd": "central repository root",
            "script": github_file("examples/decisions/publishing/check_input.py"),
            "argv_template": ["python", "examples/decisions/publishing/check_input.py", "--input-dir", "card-input"],
            "requires": "Python environment with the Alpha 9 publishing package and Pillow",
            "accept": "eligible_for_init", "blocked": "blocked", "writes_request_by_default": False,
            "limit": "Use literal SKU-A and SKU-B with approved 700 × 300 RGB PNGs. The CLI checks layout.",
        }
        links += f'<li><a href="{cards}#inputs">Check two product rows and their approved images</a></li>'
    # Append the input map after all optional steps, just as the pinned snapshot does.
    # The same file digest must verify a copy from either repository.
    intake["sample_inputs"] = intake.pop("sample_inputs")
    write(f"tasks/{domain}/first-check.json", json_text(intake) + "\n")
    write(f"tasks/{domain}/result.json", json_text(evidence) + "\n")
    replays = [note["replay"] for note in notes if "replay" in note]
    for item in [example, *notes, *replays]:
        path = item["evidence_url"].removeprefix(BASE)
        if not path.startswith(f"tasks/{domain}/") or path not in OUTPUTS:
            raise ValueError(f"Missing result for {domain} at {path}")
        item["evidence_version"] = evidence_version(json.loads(OUTPUTS[path]), platform["version"])
    body = "\n".join(filter(None, (
        release_panel(platform, intake),
        '<p><a href="#example">See a checked result</a> · <a href="#your-files">Start with your files</a> · <a href="#workflows">Choose a workflow</a></p>',
        workflow_routes.render(routes, notes),
        workflow_examples.render_example(example, domain),
        f'<h2>More checks you can reproduce</h2><ul>{links}</ul>' if notes else "",
        first_checks.render(intake), body,
    )))
    skill = skill_data(domain, skill_ref) if domain in SKILLS else None
    distribution = platform["source_distribution"]
    alias = distribution_name(platform)
    # A search preview may show just a title or just a description.
    listing = f"{alias} {platform['version']}"
    summary = f"{listing} is an experimental CLI ({platform['cli']}). {platform['intent']}"
    app = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": platform["name"],
        "url": url,
        "description": summary,
        "softwareVersion": platform["version"],
        "applicationCategory": "DeveloperApplication",
        "downloadUrl": platform["release_assets"][0]["url"],
        "softwareHelp": example["guide_url"],
        "license": LICENSE,
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": 0, "priceCurrency": "USD"},
    }
    app["alternateName"] = list(dict.fromkeys((alias, platform["cli"])))
    source_section = (
        '<section><h2>Domain source repository</h2>'
        f'<p><a href="{escape(distribution["url"])}">{escape(alias)} source, tests and examples</a>'
        f' · <a href="{escape(distribution["manifest_url"])}">Pinned source manifest</a></p>'
        '<p>This generated distribution contains this domain’s released package. '
        'Its original package name, version and release archives are unchanged. '
        'Contribute source changes to the canonical monorepo.</p></section>'
    )
    if distribution.get("kind") == "monorepo":
        source_section = (
            '<section><h2>Tagged package source</h2>'
            f'<p><a href="{escape(distribution["url"])}">Source, tests and examples</a>'
            f' · <a href="{escape(distribution["manifest_url"])}">Release manifest</a></p></section>'
        )
    entry = task_entry(platform, title, url, skill)
    recipe = entry["integration_example"]
    recipe.update(checked_scope(scope, recipe))
    integration_slug, integration_title = INTEGRATIONS[domain]
    integration_section = (
        '<section><h2>Existing-tool integration example</h2>'
        f'<p><a href="../../integrations/{integration_slug}/">{escape(integration_title)}</a></p>'
        f'<p>{escape(recipe["checks"])} {escape(recipe["limit"])}</p></section>'
    )
    skill_html = skill_section(skill, discovery_commands(platform, skill)) if skill else ""
    rule = workflow_report.RULES[domain]
    if rule["version"] != platform["version"]:
        raise ValueError(f"{domain}: review the workflow response rule for this version")
    report_html = (
        '<h2 id="report">Optional local report</h2>'
        f'<p>For the <code>{escape(rule["operation"])}</code> step, review the '
        f'<a href="{github_file("docs/workflow-report.md")}">local reporting guide</a>. '
        'From the main checkout, run this command to inspect the expected response. No upload occurs.</p>'
        f'<pre><code>python -I -B tools/workflow_report.py {escape(domain)} --describe</code></pre>'
        f'<p><a href="{escape(REPORT_URL)}">Report a workflow result or blocker</a> for '
        f'<code>{escape(domain)}</code> {escape(platform["version"])}. Reports are optional and public. '
        'Use a synthetic example and omit private data. Agents need user permission before posting.</p>'
    )
    content = f"<article>\n<h1>{escape(title)}</h1>\n{body}\n{source_section}\n{integration_section}\n{skill_html}\n{report_html}\n</article>"
    content += (f'<aside><h2>Separate source preview</h2><p><a href="../../source/{domain}/">'
                f'{escape(preview_guides.CASES[domain][0])}</a>. This requires a separate source '
                'installation.</p></aside>')
    content += validation_index.links(domain, validations)
    content += repository_examples.related(domain, REPOSITORY_EXAMPLES, BASE + "libraries.json")
    write(f"tasks/{domain}/index.html", page(f"{listing} | {title}", summary, url, content, "../../", app))
    return {**entry, "worked_example": example,
            "first_check": intake, "additional_checks": notes, "workflows": routes,
            "repository_guide": github_file(f"docs/tasks/{domain}.md")}


def workflow_link():
    return {"url": BASE + "workflows.json", "repository_copy": RAW_SITE + "workflows.json",
            "sha256": hashlib.sha256(OUTPUTS["workflows.json"]).hexdigest()}


def library_index(index):
    """Keep separately tagged wheels out of the older, pinned workflow bundle."""
    records = []
    for item in index["platforms"]:
        hints = item["selection_hints"]
        records.append({
            **{key: item[key] for key in ("domain", "name", "cli", "version", "intent", "source",
                                          "install_argv", "release_assets", "released_capability_url",
                                          "capability_argv", "prerequisites")},
            "repository": item["source_distribution"]["url"],
            "inputs": " / ".join(hints["accepted_inputs"]),
            "limit": " / ".join(hints["choose_other_route_when"]),
            "guide": BASE + "tasks/" + item["domain"] + "/",
            "tag": "v" + index["release"],
        })
    for item in index["independent_releases"]:
        domain = item["domain"]
        repo = "https://github.com/agent-domain-platforms/" + item["library_id"]
        folder = "packages/" + domain
        url = repo + "/releases/download/" + item["tag"] + "/"
        cap = json.loads((ROOT / folder / "capabilities.json").read_bytes())
        assets = item["release_assets"]
        if (item["repository"] != repo or item["source"] != folder
                or cap["domain"] != item["library_id"] or item["tag"] != "v" + item["version"]
                or item["release_url"] != repo + "/releases/tag/" + item["tag"]
                or item["manifest_url"] != url + "release-manifest.json"
                or len(assets) != 2 or not assets[0]["filename"].endswith(".whl")
                or not assets[1]["filename"].endswith(".tar.gz")
                or any(a["url"] != url + a["filename"] or not re.fullmatch("[a-f0-9]{64}", a["sha256"])
                       for a in assets)
                or item["install_argv"] != ["python", "-m", "pip", "install",
                                           assets[0]["url"] + "#sha256=" + assets[0]["sha256"]]):
            raise ValueError("Invalid independent release for " + domain)
        records.append({**item, "guide": repo + "/tree/" + item["tag"] + "#readme"})
    if len({item["domain"] for item in records}) != len(records):
        raise ValueError("A domain appears in two releases")
    return {"schema_version": 1, "libraries": records}


def source_preview(release, workflows, records):
    """Keep the opt-in source channel separate from every pinned installer."""
    tag = release["tag"]
    asset = release["asset"]
    if (not re.fullmatch(r"preview-[0-9]{8}\.[0-9]+", tag)
            or asset != f"adp-{tag}-source.zip"
            or not re.fullmatch("[a-f0-9]{40}", release["commit"])
            or not re.fullmatch("[a-f0-9]{64}", release["sha256"])
            or workflows["tag"] != tag or workflows["channel"] != "source-preview"
            or workflows["source"] != f"{REPO}/releases/tag/{tag}"):
        raise ValueError("Inconsistent source preview release")
    domains = {item["domain"] for item in records}
    profiles = release["profiles"]
    routes = workflows["workflows"]
    if (set(profiles) != domains or len(routes) != len(domains)
            or {route["domain"] for route in routes} != domains):
        raise ValueError("Expected one source preview workflow per library")
    for route in routes:
        domain = route["domain"]
        profile = profiles[domain]
        if (profile["operation"] != route["operation"] or route["operation"] not in route["argv"]
                or route["cwd"] != f"packages/{domain}"
                or route["readme"] != f"{REPO}/blob/{tag}/packages/{domain}/README.md"
                or not profile["requires"].strip() or not profile["not_for"].strip()):
            raise ValueError(f"Invalid preview command or selection criteria for {domain}")
    return {
        "tag": tag,
        "commit": release["commit"],
        "source_only": True,
        "usage": "Install the verified source for the selected domain in a separate environment. "
                 "The listed package installers predate these commands. Read input requirements before use.",
        "url": BASE + "insight-workflows.json",
        "archive_url": f"{REPO}/releases/download/{tag}/{asset}",
        "archive_sha256": release["sha256"],
        "profiles": profiles,
    }


def write_home(entries, extras, guides):
    selection = selection_guide.build(entries, OUTPUTS, BASE)
    selection["workflow_index"] = workflow_link()
    for profile, entry in zip(selection["profiles"], entries, strict=True):
        profile.update(check_skill.identity(entry))
        profile["installer_url"] = entry["first_check"]["release_install"]["url"]
        profile["workflow_commands"] = [workflow_routes.label(w) for w in entry["workflows"]]
        profile["skill_name"] = entry["optional_agent_skill"]["name"]
        profile["installer_sha256"] = entry["first_check"]["release_install"]["sha256"]
    # Keep line breaks for text search without indenting the small lookup index.
    write("selection.json", json.dumps(selection, ensure_ascii=False, indent=0, separators=(",", ":")) + "\n")
    profiles = {row["domain"]: row for row in selection["profiles"]}
    description = (
        "Open-source command-line tools for WIF weaving drafts, FreeSewing Sandy skirt patterns, "
        "product-card PDFs, EAN-13 packaging labels, stained glass, quilt patterns, "
        "multilingual SRT subtitles, stage lighting patches, archive scans, GEDCOM media and photo selections."
    )
    items = "\n".join(
        f'<li><h2><a href="tasks/{entry["domain"]}/">{escape(entry["title"])}</a></h2>'
        f'<p>{escape(entry["description"])}</p>'
        f'{selection_guide.render(profiles[entry["domain"]], entry["additional_checks"])}'
        f'<p><a href="tasks/{entry["domain"]}/#example">{escape(entry["worked_example"]["question"])}</a>'
        f' · <a href="tasks/{entry["domain"]}/#your-files">Use your files</a>'
        f' · <a href="{escape(entry["repository_guide"])}">GitHub guide</a>'
        f' · <a href="{escape(entry["source_distribution"]["url"])}">Source</a></p></li>'
        for entry in entries
    )
    items += "\n" + "\n".join(
        f'<li><h2><a href="{escape(item["repository"])}/tree/{escape(item["tag"])}#readme">'
        f'{escape(item["library_id"].replace("-", " ").capitalize())}</a></h2>'
        f'<p>{escape(item["intent"])}</p><p>{escape(item["inputs"])}</p>'
        f'<p>{escape(item["example"])}</p><p>{escape(item["limit"])}</p>'
        f'<p><a href="{escape(item["release_url"])}">Download {escape(item["tag"])}</a>'
        f' · <a href="{escape(item["released_capability_url"])}">CLI contract</a></p></li>'
        for item in extras
    )
    body = f"""<h1>{NAME}</h1>
<p class="intro">{escape(description)}</p>
<p><a href="libraries.json">All 11 libraries, including independent releases (JSON)</a> · The workflow bundle covers the original eight.</p>
<p><a href="#source-checks">Choose a source check by input</a> · <a href="insight-workflows.json">Source preview (JSON)</a></p>
<p><a lang="ko" href="ko/">한국어 가이드 · 입력 파일과 실행 방법</a></p>
<p>See the input, checked output and limitations for each task before installing. Each guide includes a reproducible example with synthetic data.</p>
<p><a href="selection.json">Compare input requirements and reasons to stop (JSON)</a> before downloading the full catalog.</p>
<p><a href="workflows.json">Choose a workflow by task (JSON)</a> using input requirements, stopping conditions and synthetic results.</p>
<p><a href="commands.json">Check which commands ship together (JSON)</a> before planning a sequence of edits.</p>
<p><a href="feed.json">Subscribe to the workflow feed (JSON)</a> for package versions, input checks and example results.</p>
<ul class="tasks">
{items}
</ul>
<aside>
<h2>Tabletop RPG session prep</h2>
<p>Tablebranch is a separate project for game masters.
<a href="{TABLEBRANCH}#prepare-session">Prepare around an absent player</a> or
<a href="{TABLEBRANCH}#journal-pages">transfer one Foundry VTT journal text page offline</a>.
Keep the GM brief private. <a href="{TABLEBRANCH}agent.json">Agent workflows and checks (JSON)</a></p>
</aside>
<h2>Run a check from the repository</h2>
<p>These examples are separate from the preview ZIPs. Find the files, SHA-256 digests,
arguments, expected exit codes and JSON results in <a href="libraries.json">libraries.json</a>
under <code>repository_examples</code>.</p>
{repository_examples.links(REPOSITORY_EXAMPLES)}
<h2>Investigate an unexpected result</h2>
{preview_guides.related_links(guides)}
<h2 id="source-checks">Source checks by input</h2>
<p><a href="validation-checks.json">13 validation checks across eight domains (JSON)</a>
list prerequisites, command arguments and result checks for
<a href="{REPO}/releases/tag/{validation_index.TAG}">{validation_index.TAG}</a>.</p>
<p>These commands require the separate source preview. Each page lists prerequisites,
sample observations and limits.</p>
{preview_guides.links(guides)}"""
    write("index.html", page(NAME, description, BASE, body, "./"))


def related_checks(task):
    """Link to the recorded task results independently of the integration recipe."""
    example = task["worked_example"]
    items = "".join(
        f'<li><a href="{escape(note["url"])}">{escape(note["title"])}</a> '
        f'· {result_link(note, "Verification JSON")}'
        + (f' · {result_link(note["replay"], "Replay JSON")}' if "replay" in note else "")
        + (f' · <a href="{escape(note["comparison"]["guide"])}">{escape(note["comparison"]["title"])}</a>'
           if "comparison" in note else "")
        + '</li>'
        for note in task["additional_checks"]
    )
    return (
        '<section id="checks"><h2>Related checks you can read without installing</h2>'
        f'<p><a href="{escape(task["url"])}">{escape(task["title"])}</a> with '
        f'<code>{escape(task["cli"])}</code> · '
        f'<a href="{escape(task["source_distribution"]["url"])}">{escape(distribution_name(task))}</a></p>'
        '<p>Each result covers its own example inputs. The integration script checks only the '
        'scope described in its guide.</p>'
        f'<ul><li><a href="{escape(task["url"])}#example">{escape(example["question"])}</a> '
        f'· {result_link(example, "Sample result JSON")}</li>{items}</ul></section>'
    )


def write_integrations(entries):
    guide_entries = []
    tasks = {task["domain"]: task for task in entries}
    summaries = {
        "weaving": ("wif-exchange-result.json", "Four-shaft WIF exchange and lost metadata"),
        "garment": ("sandy-height-result.json", "Waistband height comparison"),
        "packaging": ("label-command-results.json", "Font size and shared EAN-13 checks"),
        "subtitles": ("srt-recut-result.json", "Bilingual SRT readback with both final cues kept"),
    }
    for domain, (slug, label) in INTEGRATIONS.items():
        title, body = render_guide(Path(f"docs/integrations/{slug}.md"))
        task = tasks[domain]
        recipe = task["integration_example"]
        links = package_navigation(task, task["first_check"], f"../../tasks/{domain}/")
        url = recipe["url"]
        summary_link = ""
        if domain in summaries:
            filename, summary_label = summaries[domain]
            payload = (ROOT / "docs/integrations" / filename).read_text(encoding="utf-8").encode("utf-8")
            data = json.loads(payload)
            if data["domain"] != domain or data["package"] != task["name"] or data["synthetic"] is not True:
                raise ValueError(f"Unexpected integration evidence in {filename}")
            write(f"integrations/{slug}/{filename}", payload)
            summary = task["related_workflow_result"] = {
                "title": summary_label, "scope": data["scope"], "input_kind": "synthetic",
                "evidence_url": url + filename, "sha256": hashlib.sha256(payload).hexdigest(),
                "evidence_version": evidence_version(data, task["version"]),
            }
            summary_link = f'<p>{result_link(summary, summary_label + " (JSON)")}</p>'
        mode = (f'Current setup uses package CLI {recipe["cli_version"]}'
                if recipe["mode"] == "package_workflow" else "Reads saved sample files without running the CLI")
        write(f"integrations/{slug}/index.html", page(
            f"{title} | {distribution_name(task)} | {NAME}",
            f"{label}. {recipe['checks']} {recipe['limit']}",
            url, f'<article><h1>{escape(title)}</h1>{links}<p><strong>{escape(mode)}.</strong> '
            f'<a href="{escape(recipe["script_url"])}">Review the script</a></p>'
            f'<p>{escape(recipe["checks"])} {escape(recipe["limit"])}</p>'
            '<p>For recorded runs, check the version listed with each result.</p>'
            f'{related_checks(task)}{summary_link}'
            f'{body}</article>', "../../",
        ))
        guide_entries.append({"domain": domain, "title": title, "url": url, "slug": slug, "scope": mode,
                              "mode": recipe["mode"], "workflow_guide": task["url"] + "#workflows",
                              "first_check": task["first_check"]["json_url"],
                              "repository_guide": github_file(f"docs/integrations/{slug}.md")})
    items = "\n".join(
        f'<li><a href="{entry["slug"]}/">{escape(entry["title"])}</a>'
        f' · <a href="{entry["slug"]}/#checks">{escape(distribution_name(tasks[entry["domain"]]))} checks</a>'
        f' · {escape(entry["scope"])} · <a href="{escape(entry["workflow_guide"])}">Workflows</a>'
        f' · <a href="{escape(entry["repository_guide"])}">GitHub guide</a></li>'
        for entry in guide_entries
    )
    content = (
        '<h1>Existing-tool integration examples</h1>'
        '<p>Runnable examples connect released domain operations with existing drafting, '
        'rendering and file-reading tools. Each guide states what was executed, what the '
        'external tool verifies, and what remains unsupported.</p>'
        '<p>We maintain these examples here. Use the linked scripts from the main checkout. '
        'Older release archives may contain an earlier script or omit it entirely.</p>'
        f'<ul>{items}</ul>'
    )
    write("integrations/index.html", page(
        f"Integration examples | {NAME}",
        "Runnable Typst, FreeSewing Sandy, WIF, PyMuPDF, ZXing, ezdxf, openpyxl, pysubs2 and pymvr examples.",
        f"{BASE}integrations/", content, "../",
    ))
    return guide_entries


def workflow_feed(entries, copies):
    """Syndicate verified public task data, keeping example and install versions distinct."""
    items = []
    for task in entries:
        check, example = task["first_check"], task["worked_example"]
        first, result = check["json_url"], example["evidence_url"]
        choices = "\n".join(w["intent"] for w in task["workflows"])
        items.append({
            "id": f"{task['url']}#{task['version']}",
            "url": task["url"],
            "title": task["title"],
            "tags": [task["domain"], task["name"]],
            "content_text": (
                f"{task['name']} {task['version']}\n\n"
                f"Synthetic example. {example['before']}. {example['after']}.\n\n"
                f"{choices}\nCompare requirements at {task['url']}#workflows\n\n"
                f"{check['limit']}\n\nCheck your inputs and installed version at {first}"
            ),
            "_adp": {
                "workflow_guide": task["url"] + "#workflows",
                "package": task["name"], "version": task["version"], "license": task["license"],
                "release_tag": check["release_tag"], "setup_url": check["setup_url"],
                "version_check": check["version_check"], "release_install": check["release_install"],
                "first_check": {"url": first, "sha256": copies[first]["sha256"]},
                "example_input": example["input_kind"], "example_source": example["source_commit"],
                "example_guide": example["guide_url"],
                "result": {"url": result, "sha256": copies[result]["sha256"]},
            },
        })
    return {
        "version": "https://jsonfeed.org/version/1.1",
        "title": f"{NAME} · Verified workflow examples",
        "home_page_url": BASE,
        "feed_url": BASE + "feed.json",
        "description": "Current package checks and reproducible synthetic examples. Review inputs and limits before use.",
        "items": items,
    }


def bundled_examples(entries, commands, reviews):
    """Bind the reviewed default call set to the driver and its synthetic evidence."""
    platforms = {row["domain"]: row for row in commands["platforms"]}
    if set(reviews) != set(platforms) or {e["domain"] for e in entries} != set(platforms):
        raise ValueError("Review one example per released domain")
    result = {}
    for entry in entries:
        domain = entry["domain"]
        row = platforms[domain]
        review = reviews[domain]
        example = entry["worked_example"]
        folder = ROOT / "examples/verified" / domain
        driver = (folder / "run.py").read_bytes()
        raw = (folder / "sample/workflow-result.json").read_bytes()
        receipt = check_commands.document(raw)
        checks = receipt.get("checks")
        names = review["commands"]
        if (not names or names != sorted(set(names)) or not set(names) <= set(row["commands"])
                or review["driver_sha256"] != hashlib.sha256(driver).hexdigest()
                or review["sample_sha256"] != hashlib.sha256(raw).hexdigest()
                or review["sample_sha256"] != example["files"]["workflow-result.json"]["sha256"]
                or receipt.get("ok") is not True or receipt.get("domain") != domain
                or receipt.get("version") != row["version"] or entry["version"] != row["version"]
                or not isinstance(checks, dict) or not checks or any(v is not True for v in checks.values())):
            raise ValueError(f"Recheck bundled example commands and sample for {domain}")
        result[domain] = {
            "basis": "static_review_default_installed_driver", "runtime_verified": False,
            "version": row["version"], "question": example["question"], "commands": names,
            "driver_sha256": review["driver_sha256"], "sample_sha256": review["sample_sha256"],
            "recorded_checks": sorted(checks), "evidence_url": example["evidence_url"],
            "guide_url": example["guide_url"],
        }
    return result


def command_index(index):
    """Prefer the tagged source even if a development CLI still reports the release version."""
    tag = "v" + index["release"]
    if not re.fullmatch(r"v[0-9][A-Za-z0-9.-]*", tag):
        raise ValueError("Invalid release tag")
    ref = f"refs/tags/{tag}"
    use_tag = (ROOT / ".git").exists() and subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", ref], cwd=ROOT,
        stdout=subprocess.DEVNULL, check=False,
    ).returncode == 0
    rows = []
    for platform in index["platforms"]:
        path = platform["capability"]
        expected = f"https://raw.githubusercontent.com/{OWNER_REPO}/{tag}/{path}"
        if platform["released_capability_url"] != expected:
            raise ValueError(f"Unexpected capability URL for {platform['domain']}")
        if use_tag:
            raw = subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)
        else:
            # Source archives, shallow clones and the initial build of a new tag.
            raw = (ROOT / path).read_bytes()
        rows.append(check_commands.make_entry(platform, check_commands.document(raw)))
    result = {"schema_version": "1", "release": index["release"], "platforms": rows}
    saved = ROOT / "site/commands.json"
    if not use_tag and saved.is_file():
        previous = check_commands.document(saved.read_bytes())
        if previous["release"] == index["release"] and previous["platforms"] != rows:
            raise ValueError(f"Capability declarations changed. Fetch {tag} or use its source archive.")
    return result


def write_indexes(index, entries, integrations, preview_link, guides, validation_link):
    history = json.loads((ROOT / "docs/installer-history.json").read_bytes())
    check_skill.validate_history(history, entries)
    # Only previously generated task data can be included. Hashing the catalog
    # itself here would create a circular dependency.
    copies = {
        BASE + path: {"url": RAW_SITE + path, "sha256": hashlib.sha256(body).hexdigest()}
        for path, body in sorted(OUTPUTS.items())
        if path.startswith("tasks/") and path.endswith((".json", ".wif"))
    }
    write("feed.json", json_text(workflow_feed(entries, copies)) + "\n")
    write("catalog.json", json_text({
        "schema_version": "1",
        "name": index["name"],
        "status": index["status"],
        "source_capability_index_url": INDEX,
        "all_libraries_url": BASE + "libraries.json",
        "source_preview": preview_link,
        "validation_checks": validation_link,
        "repository_examples": REPOSITORY_EXAMPLES,
        "independent_releases": index["independent_releases"],
        "command_check": {
            "url": BASE + "commands.json",
            "repository_copy": RAW_SITE + "commands.json",
            "index_sha256": hashlib.sha256(OUTPUTS["commands.json"]).hexdigest(),
            "script": github_file("tools/check_commands.py"),
            "sha256": hashlib.sha256((ROOT / "tools/check_commands.py").read_bytes()).hexdigest(),
            "guide": github_file("docs/discovery.md") + "#check-commands-before-chaining-edits",
            "scope": "Check declared commands and optionally compare a saved capability response offline.",
        },
        "skill_check": {
            "script": github_file("tools/check_skill.py"),
            "sha256": hashlib.sha256((ROOT / "tools/check_skill.py").read_bytes()).hexdigest(),
            "guide": github_file("docs/discovery.md") + "#check-a-skill-from-a-directory",
            "scope": "Compare raw Skill bytes or the SHA-256 displayed for a wheel or npm archive "
                     "against a trusted checkout. Installer references do not verify downloaded files.",
            "installer_history": history,
            "installer_argv_template": ["python", "-I", "-B", "tools/check_skill.py",
                                        "{domain_or_skill}", "--installer-sha256", "{sha256}"],
        },
        "repository_catalog": RAW_SITE + "catalog.json",
        "workflow_index": workflow_link(),
        "selection": {"url": BASE + "selection.json", "repository_copy": RAW_SITE + "selection.json",
                      "sha256": hashlib.sha256(OUTPUTS["selection.json"]).hexdigest()},
        "input_matcher": {
            "guide": BASE + "discovery/#match-the-files-you-have",
            "source_zip": workflow_examples.ARCHIVE,
            "source_commit": workflow_examples.SOURCE,
            "working_directory": "Extracted repository root",
            "tested_python": "3.12",
            "example_argv": ["python", "-I", "-S", "-B", "tools/try_workflow.py",
                             "--match-inputs", "srt", "srt", "json"],
            "scope": "Compare extensions with introductory checks (candidates) and exact file sets (workflows). No user files or automatic selection.",
            "other_workflows": BASE + "workflows.json",
        },
        "data_copies": copies,
        "optional_feedback": {
            "local_report": {
                "guide": github_file("docs/workflow-report.md"),
                "script": github_file("tools/workflow_report.py"),
                "sha256": hashlib.sha256((ROOT / "tools/workflow_report.py").read_bytes()).hexdigest(),
                "description": "Optional local self-report of one step or blocker. No upload or authentication.",
                "steps": {name: {"operation": rule["operation"], "reference_version": rule["version"],
                                 "describe_argv": ["python", "-I", "-B", "tools/workflow_report.py",
                                                   name, "--describe"]}
                          for name, rule in workflow_report.RULES.items()},
            },
            "url": REPORT_URL, "visibility": "public", "requires_user_permission": True,
            "automatic_upload": False,
            "local_summary": "Use the summary_argv for your chosen example route. Review the summary field locally.",
            "scope": "Record viewing, running the synthetic example, a separate task and later reuse separately.",
        },
        "selection_instructions": index["selection_instructions"],
        "tasks": entries,
        "integration_examples": integrations,
    }) + "\n")
    lines = [
        f"# {NAME}",
        "",
        "> Task guides for open-source experimental alpha command-line tools.",
        f"[All libraries, inputs, limits and installation commands]({BASE}libraries.json)",
        f"[13 source checks with commands for CSV handoffs, EAN-13, glass and fabric fit, DMX conflicts and more]({BASE}validation-checks.json)",
        f"[Source preview with eleven new file workflows and CLI arguments]({BASE}insight-workflows.json)",
        "",
        "## Tablebranch, a separate tabletop RPG project",
        f"- [Prepare a session around an absent player]({TABLEBRANCH}#prepare-session). Keep the GM brief private.",
        f"- [Transfer one Foundry VTT journal text page offline]({TABLEBRANCH}#journal-pages). Scene transfer is unsupported.",
        f"- [Agent workflows]({TABLEBRANCH}agent.json) with installation steps, example inputs and expected results.",
        "",
        "## Run a check from the repository",
        f"Separate from preview ZIPs. Use repository_examples in [libraries.json]({BASE}libraries.json) "
        "for pinned files, SHA-256, arguments, expected exit codes and JSON results.",
        *(f"- [{row['task']}]({row['guide_url']}) · {row['requires']} "
          f"Sample exit {row['expected_exit']}. {row['sample_result']}"
          for row in REPOSITORY_EXAMPLES.values()),
        *(f"- [{audit['task']}]({audit['guide_url']}) · {audit['sample_result']} "
          f"See repository_examples.{domain}.{key} for setup and verification."
          for domain, row in REPOSITORY_EXAMPLES.items() for key, audit in repository_examples.extra_checks(row)),
        "",
        "## Investigate an unexpected result",
        *(f"- [{check['title']}]({item['url']}#related-check) · "
          f"[JSON]({item['json_url']}) under related_check · {check['channel']}"
          for item in guides if (check := item.get("related_check"))),
        "",
        "## Source-only checks with preparation steps and expected results",
        *(f"- [{item['title']}]({item['url']}) · [JSON]({item['json_url']})" for item in guides),
        "",
        "## Independent package releases",
        *(f"- [{item['library_id']}]({item['release_url']}) — {item['intent']} {item['limit']}"
          for item in index['independent_releases']),
        "",
        f"[Compare eight input profiles and stop conditions]({BASE}selection.json) · "
        f"[GitHub copy]({RAW_SITE}selection.json). See each task guide for other profiles.",
        f"[Match sample inputs by extension]({BASE}discovery/#match-the-files-you-have) "
        "using first_check.required_extensions and optional_extensions. Count repeated files.",
        f"[Offline matcher source ZIP]({workflow_examples.ARCHIVE}) · Extract and run from the repository root "
        "with Python 3.12. See input_matcher.example_argv in catalog.json. Check both candidates and workflows.",
        "",
        f"[Choose a workflow by task, input and stop conditions]({BASE}workflows.json) · "
        f"[GitHub copy]({RAW_SITE}workflows.json)",
        f"[Exact file sets]({BASE}discovery/#look-up-an-exact-file-set) · Look up by_file_set in the live "
        "workflows.json. Sort extensions, retain repeats and join with +. Resolve each pointer locally. "
        "Check setup requirements before choosing.",
        f"[Workflow feed with package versions and synthetic results]({BASE}feed.json)",
        f"[Commands by release and capability response fingerprints]({BASE}commands.json) · "
        f"[Offline comparison]({github_file('docs/discovery.md')}#check-commands-before-chaining-edits)",
        "",
        f"[GitHub catalog with first checks and file hashes]({RAW_SITE}catalog.json). "
        "If a task file is empty or unavailable, look up its exact URL in data_copies. "
        "Check the copy against the supplied SHA-256 before use.",
        "",
        "## Task guides",
        "",
        f"- [한국어 가이드 · 여덟 가지 작업과 오프라인 실행]({BASE}ko/)",
        *(f"- [{entry['title']}]({entry['url']}) · [GitHub guide]({entry['repository_guide']}) · "
          f"[{distribution_name(entry)}]({entry['source_distribution']['url']}) · "
          f"{entry['name']} {entry['version']} · {entry['cli']}" for entry in entries),
        "",
        "## Match an input to a workflow",
        "",
        *(f"- [{w['intent']}]({entry['url']}#workflows) · `{workflow_routes.label(w)}`"
          + (" (experimental)" if w["experimental"] else "")
          for entry in entries for w in entry["workflows"]),
        "",
        "## Find a repository by task",
        "",
        "Before using a cached Skill, compare the original SKILL.md bytes to skill_sha256 in selection.json. "
        "Open optional_agent_skill.raw_url in catalog.json if they differ.",
        "For a listing that shows a wheel or npm archive digest, compare installer_sha256 instead. "
        f"[Check a directory listing]({BASE}discovery/#check-a-skill-from-a-directory).",
        "",
        "Try separate keywords when Skill search misses a guide. Check the repository and its supported inputs.",
        *(f"- {entry['domain']}: `{' '.join(entry['discovery']['search_argv'])}`" for entry in entries),
        "",
        f"[Prepare a local report of a checked step or blocker]({github_file('docs/workflow-report.md')}). "
        "Never upload raw command output. Only post with permission.",
        "",
        "## Verified outputs from synthetic inputs",
        "",
        *(f"- [{entry['worked_example']['question']}]({entry['worked_example']['evidence_url']}) {entry['worked_example']['after']}." for entry in entries),
        "",
        "## Reproduce a specific check",
        "",
        "Each replay identifies its own input, package version and limitations. Check the version before reusing its results.",
        *(f"- [{record['title']}]({record['guide']}) · [{workflow_routes.label(record)} comparison (JSON)]({record['evidence_url']})"
          for entry in entries for note in entry["additional_checks"] if (record := note.get("comparison"))),
        *(f"- [{note['title']}]({note['url']}) · [Replay with {note['replay']['evidence_version']['recorded']}]({note['replay']['evidence_url']})"
          for entry in entries for note in entry["additional_checks"] if "replay" in note),
        "",
        f"[Get the matching source and examples]({workflow_examples.ARCHIVE})",
        "",
        "The weaving, quilting (JSON), subtitle and lighting examples run offline after extraction with Python 3.12.",
        "Use worked_example.local_source in the catalog. Review the selected task and choose a fresh output directory.",
        "",
        "## First checks for local files",
        "",
        *first_checks.index_lines(entries),
        "",
        "## Limits and edge cases",
        "",
        *(f"- [{case['title']}]({case['url']})" for entry in entries for case in entry["additional_checks"]),
        "",
        "## Existing-tool examples",
        "",
        *(f"- [{entry['title']}]({entry['url']}) · [GitHub guide]({entry['repository_guide']})" for entry in integrations),
        "",
        "## Reference",
        "",
        f"- [Find, compare and install]({BASE}discovery/)",
        f"- [Discovery catalog]({BASE}catalog.json)",
        f"- [Capability index]({INDEX})",
        f"- [Source repository]({REPO})",
        f"- [Optional public workflow report]({REPORT_URL}) — omit private data and obtain user permission before posting.",
    ]
    write("llms.txt", "\n".join(lines) + "\n")
    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in [BASE, f"{BASE}ko/", f"{BASE}discovery/", f"{BASE}integrations/", *(entry["url"] for entry in entries),
                *(entry["url"] for entry in integrations), *(item["url"] for item in guides),
                *(case["url"] for item in entries for case in item["additional_checks"])]:
        ElementTree.SubElement(ElementTree.SubElement(sitemap, "url"), "loc").text = url
    ElementTree.indent(sitemap)
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n' + ElementTree.tostring(sitemap, encoding="unicode") + "\n")
    write(".nojekyll", "")


STYLE = """html { color-scheme: light; }
html[lang="ko"] article { word-break: keep-all; overflow-wrap: anywhere; }
html[lang="ko"] pre { white-space: pre-wrap; }
html[lang="ko"] pre code { overflow-wrap: anywhere; }
body { background: #f6f7f4; color: #232c27; font: 1rem/1.65 system-ui, sans-serif; margin: 0; }
a { color: #155441; text-underline-offset: .18em; }
a:focus-visible { outline: 2px solid #155441; outline-offset: 3px; }
.shell { box-sizing: border-box; max-width: 52rem; margin-inline: auto; padding-inline: clamp(1rem, 5vw, 3rem); }
nav, footer { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; padding-block: 1.5rem; }
nav { border-bottom: 1px solid #c9d4cc; }
nav a:first-child { font-weight: 700; margin-right: auto; }
main { padding-block: clamp(2rem, 7vw, 4rem); }
h1, h2 { line-height: 1.2; }
h1 { font-size: clamp(2rem, 6vw, 3rem); letter-spacing: -.045em; margin: 0 0 1.25rem; }
h2 { font-size: 1.375rem; margin-top: 2rem; }
.intro { font-size: 1.2rem; }
.tasks { list-style: none; margin: 2rem 0 0; padding: 0; }
.tasks li { border-top: 1px solid #c9d4cc; padding-block: 1rem; }
.tasks h2 { margin: 0; }
.tasks p { margin: .5rem 0 0; }
.fit { margin: .55rem 0; }
.fit summary { color: #155441; cursor: pointer; font-weight: 650; }
.fit summary:focus-visible { outline: 2px solid currentColor; outline-offset: .18em; }
.fit[open] { border-left: .2rem solid #87ae9e; padding: .4rem .8rem; }
pre { background: #e7ece8; border-radius: .375rem; overflow: auto; padding: 1rem; }
code { font-size: .92em; }
footer { border-top: 1px solid #c9d4cc; font-size: .9rem; }
.skip { background: white; position: absolute; inset-inline-start: .5rem; top: .5rem; padding: .5rem; }
.skip:not(:focus) { clip-path: inset(50%); }
"""


# Task terms used by the public repository search checks. A release summary
# can change, but should keep the input formats and work people search for.
SEARCH_TERMS = {
    "publishing": "typst pdf catalog",
    "weaving": "wif weaving drawdown",
    "garment": "freesewing sandy skirt",
    "packaging": "svg label ean-13",
    "stained-glass": "stained glass dxf",
    "quilting": "quilt pattern cutting yardage",
    "subtitles": "srt subtitles cuts retime timeline boundary",
    "lighting": "mvr dmx patch csv",
}


def check_repository_description(distribution):
    domain = distribution["domain"]
    description = distribution["description"].casefold()
    missing = [
        term for term in SEARCH_TERMS[domain].split()
        if not re.search(r"\b" + re.escape(term) + r"\b", description)
    ]
    if missing:
        raise ValueError(f"{domain}: missing repository task terms {', '.join(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check that the committed site matches the generated files")
    parser.add_argument("--skill-ref", default=None, help="Override all domain Skill pins with a public Git tag or full commit SHA")
    args = parser.parse_args()
    index = json.loads((ROOT / "capabilities.json").read_text(encoding="utf-8-sig"))
    distribution_index = json.loads((ROOT / "domain-distributions.json").read_text(encoding="utf-8"))
    distributions = {item["domain"]: item for item in distribution_index["repositories"]}
    if set(SKILLS) != set(distributions):
        raise ValueError("Provide a task guide and a Skill for every supported domain")
    for domain, (name, _) in SKILLS.items():
        path = ROOT / "skills" / name / "SKILL.md"
        header = path.read_text(encoding="utf-8").split("---", 2)
        if len(header) != 3 or f"name: {name}" not in header[1].splitlines():
            raise ValueError(f"{domain}: missing or mismatched skill name")
    for distribution in distributions.values():
        check_repository_description(distribution)
    for item in index["platforms"]:
        source = item["source_distribution"]
        if source.get("kind") == "monorepo":
            # A tag can identify its own source before downstream commits exist.
            tag = "v" + index["release"]
            base = f"{REPO}/releases/download/{tag}/"
            expected = {
                "kind": "monorepo", "domain": item["domain"],
                "url": f"{REPO}/tree/{tag}/{item['source']}",
                "manifest_url": base + "release-manifest.json",
            }
            if source != expected or not item["release_assets"] or any(
                asset["url"] != base + asset["filename"] for asset in item["release_assets"]
            ):
                raise ValueError(f"{item['domain']}: inconsistent tagged package source")
            continue
        distribution = distributions[item["domain"]]
        for field in ("domain", "url", "commit", "manifest_url", "canonical_source"):
            if item["source_distribution"][field] != distribution[field]:
                raise ValueError(f"{item['domain']}: inconsistent source distribution {field}")
        for asset in item["release_assets"]:
            if distribution["canonical_source"]["tag"] != asset["url"].split("/download/")[1].split("/")[0]:
                raise ValueError(f"{item['domain']}: source tag differs from the package release")
        item["source_distribution"] = distribution
    commands = command_index(index)
    source = check_commands.document((ROOT / "docs/workflow-routes.json").read_bytes())
    rows = workflow_routes.validate(source, commands, index["platforms"])
    scopes = check_commands.document((ROOT / "docs/integration-scopes.json").read_bytes())
    if set(scopes) != set(rows):
        raise ValueError("Review integration coverage for each published domain")
    validations = validation_index.build((ROOT / "docs/validation-checks.json").read_bytes(), REPO)
    write(validation_index.FILENAME, json_text(validations) + "\n")
    validation_link = {
        "url": BASE + validation_index.FILENAME,
        "sha256": hashlib.sha256(OUTPUTS[validation_index.FILENAME]).hexdigest(),
        "source_only": True,
        "tag": validations["tag"],
    }
    entries = []
    for platform in index["platforms"]:
        domain = platform["domain"]
        skill_ref = args.skill_ref if args.skill_ref is not None else SKILL_REFS.get(domain, SKILL_REF)
        entries.append(write_task(platform, skill_ref, rows[domain]["workflows"], scopes[domain], validations))
    commands["identifiers"] = check_skill.identifier_index(entries)
    reviews = check_commands.document((ROOT / "docs/example-commands.json").read_bytes())
    commands["bundled_examples"] = bundled_examples(entries, commands, reviews)
    write("commands.json", json_text(commands) + "\n")
    write("workflows.json", json_text(workflow_routes.build(entries, commands)) + "\n")
    libraries = library_index(index)
    preview = json.loads((ROOT / "docs/insight-workflows.json").read_bytes())
    release = json.loads((ROOT / "docs/source-preview.json").read_bytes())
    preview_link = source_preview(release, preview, libraries["libraries"])
    guides = preview_guides.guides(preview_link, preview, BASE)
    preview_link["guide_urls"] = {item["domain"]: item["json_url"] for item in guides}
    for item in guides:
        path = f"source/{item['domain']}/"
        write(path + "check.json", json_text(item) + "\n")
        write(path + "index.html", page(
            item["title"], item["task"] + " " + item["requires"], item["url"],
            preview_guides.render(item) + repository_examples.related(
                item["domain"], REPOSITORY_EXAMPLES, BASE + "libraries.json"
            ), "../../",
        ))
    libraries["source_preview"] = preview_link
    libraries["validation_checks"] = validation_link
    libraries["repository_examples"] = REPOSITORY_EXAMPLES
    write("libraries.json", json_text(libraries) + "\n")
    write("insight-workflows.json", json_text(preview) + "\n")
    write_home(entries, index["independent_releases"], guides)
    ko_title, ko_body = render_guide(Path("docs/start.ko.md"))
    ko_body = ('<aside><h2>TRPG 세션 준비</h2>'
               '<p>Tablebranch는 게임 마스터를 위한 독립 프로젝트입니다. '
               f'<a href="{TABLEBRANCH}ko/#prepare-session">참가자가 결석했을 때 진행 경로 확인하기</a>와 '
               f'<a href="{TABLEBRANCH}ko/#journal-pages">Foundry VTT 저널의 텍스트 한 쪽을 오프라인으로 옮기기</a>를 지원합니다. '
               'GM용 요약은 비공개로 유지하세요. '
               f'<a href="{TABLEBRANCH}agent.json">에이전트용 실행 절차와 검증 기준(JSON)</a></p></aside>'
               '<section><h2>저장소에서 골라 실행하는 예제</h2>'
               '<p>프리뷰 ZIP과 별도로 제공합니다. <a href="../libraries.json">전체 목록</a>의 '
               '<code>repository_examples</code>에서 파일 주소, SHA-256, 실행 인자, 예상 종료 코드와 '
               'JSON 결과를 확인하세요.</p>'
               + repository_examples.links(REPOSITORY_EXAMPLES, korean=True)
               + '</section><section><h2>예상과 다른 결과가 나온 이유 확인하기</h2>'
               + preview_guides.related_links(guides, korean=True)
               + '</section><section><h2>입력 자료로 고르는 소스 프리뷰</h2>'
               '<p><a href="../validation-checks.json">8개 분야 검증 항목 13개와 소스 ZIP 정보(JSON)</a>에서 '
               '각 검증에 필요한 파일과 실행 환경, 명령 인수와 판정 기준을 확인할 수 있습니다.</p>'
               '<p>아래 11개 명령은 별도 소스 설치가 필요합니다. 영문 안내에서 입력 조건과 '
               '실행 예를 확인할 수 있습니다. <a href="../libraries.json">전체 목록과 배포판 구분 (JSON)</a></p>'
               + preview_guides.links(guides, korean=True) + '</section>' + ko_body)
    write("ko/index.html", page(
        f"{ko_title} | {NAME}",
        "한영 SRT 삭제 구간, 직조 WIF, 퀼트 재단표, 조명 패치, 출판과 의복, 라벨, 유리 도안의 실제 검증 예제와 사용 조건.",
        f"{BASE}ko/", f"<article><h1>{escape(ko_title)}</h1>{ko_body}</article>", "../", language="ko",
    ))
    title, body = render_guide(Path("docs/discovery.md"))
    write("discovery/index.html", page(
        f"{title} | {NAME}",
        "Search by task, compare supported profiles, preview optional Skills and install verified domain packages.",
        f"{BASE}discovery/", f"<article><h1>{escape(title)}</h1>{body}</article>", "../",
    ))
    integrations = write_integrations(entries)
    write_indexes(index, entries, integrations, preview_link, guides, validation_link)
    write("site.css", STYLE + workflow_examples.STYLE + first_checks.STYLE + observed_checks.STYLE)
    if args.check:
        actual = {path.relative_to(SITE).as_posix() for path in SITE.rglob("*") if path.is_file()}
        stale = [path for path, data in OUTPUTS.items() if path not in actual or (SITE / path).read_bytes() != data]
        extra = sorted(actual.difference(OUTPUTS))
        if stale or extra:
            parser.exit(1, "Site is out of date. Missing or changed files: "
                        + ", ".join(stale) + ". Unexpected files: " + ", ".join(extra) + "\n")
        return
    for path, data in OUTPUTS.items():
        output = SITE / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


if __name__ == "__main__":
    main()
