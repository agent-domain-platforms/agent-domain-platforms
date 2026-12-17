"""Build the GitHub Pages site for the organization root."""

import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import re
import sys

import first_checks


OUTPUT = Path(__file__).resolve().parents[1] / "organization-site"
ORG = "agent-domain-platforms"
ROOT = f"https://{ORG}.github.io/"
SOURCE = f"https://github.com/{ORG}/"
PORTAL = f"{ROOT}{ORG}/"
DISCOVERY = ".well-known/agent-skills"
SCHEMA = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
DOMAINS = (
    ("publishing", "publishing-pdf", "PDF catalogs", "Reflow product rows or check two A4 product cards in Typst."),
    ("weaving", "weaving-wif", "Weaving drafts", "Edit four- or eight-shaft WIF drafts and check floats across repeat boundaries."),
    ("garment", "garment-patterns", "Garment patterns", "Regenerate FreeSewing Sandy patterns and check seams."),
    ("packaging", "packaging-labels", "Packaging labels", "Edit label copy and check PDF margins and EAN-13."),
    ("stained-glass", "stained-glass-design", "Stained-glass design", "Edit shared seams and check material areas."),
    ("quilting", "quilting-patterns", "Quilt patterns", "Audit cutting lists and fabric yardage by size."),
    ("subtitles", "subtitles-recut", "Subtitle recuts", "Retime Korean and English SRT files after multiple video cuts and review crossing cues."),
    ("lighting", "lighting-patch", "Stage lighting", "Check MVR fixtures against a venue DMX patch CSV."),
)


def skill_files(tasks):
    """Produce the single-file profile of the Agent Skills Discovery draft."""
    files, skills = {}, []
    for item in tasks:
        name = item["optional_agent_skill"]["name"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
            raise ValueError(f"Invalid skill name {name}")
        path = OUTPUT.parent / "skills" / name / "SKILL.md"
        if path.is_symlink() or path.parent.is_symlink() or set(path.parent.iterdir()) != {path}:
            raise ValueError(f"Expected a single-file skill for {name}")
        content = path.read_bytes().replace(b"\r\n", b"\n")
        # This repository uses unquoted single-line metadata for each field.
        header = re.match(r"---\nname: ([^\n]+)\ndescription: ([^\n]+)\nlicense: Apache-2.0\n---\n",
                          content.decode("utf-8"))
        if not header or header[1] != name or not 1 <= len(header[2].strip()) <= 1024:
            raise ValueError(f"Unexpected skill header for {name}")
        target = f"{DISCOVERY}/{name}/SKILL.md"
        if target in files:
            raise ValueError(f"Duplicate skill {name}")
        files[target] = content
        skills.append({
            "name": name, "description": header[2], "type": "skill-md",
            "url": ROOT + target, "digest": "sha256:" + hashlib.sha256(content).hexdigest(),
        })
    index = {"$schema": SCHEMA, "skills": skills}
    files[f"{DISCOVERY}/index.json"] = (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()
    return files


def package_source(item, domain, repo):
    """During release staging a package may still point at the tagged monorepo."""
    source = item["source_distribution"]
    expected = SOURCE + repo
    if source.get("kind") == "monorepo":
        tag = item["first_check"]["release_tag"]
        if not re.fullmatch(r"v0\.1\.0-alpha\.[1-9][0-9]*", tag) or source.get("domain") != domain:
            raise ValueError(f"Review the tagged source for {domain}")
        expected = f"{SOURCE}{ORG}/tree/{tag}/packages/{domain}"
        if source.get("manifest_url") != f"{SOURCE}{ORG}/releases/download/{tag}/release-manifest.json":
            raise ValueError(f"Review the release manifest for {domain}")
    if source["url"] != expected:
        raise ValueError(f"Review the source URL for {domain}")
    return expected


def profile(tasks):
    """Render the GitHub organization profile from the same catalog as the site."""
    tags = {item["first_check"]["release_tag"] for item in tasks.values()}
    if len(tags) != 1:
        raise ValueError("Review mixed package releases before building the profile")
    tag, = tags
    match = re.fullmatch(r"v0\.1\.0-alpha\.([1-9][0-9]*)", tag)
    if not match:
        raise ValueError("Review the release verification link")
    alpha = match[1]
    output = [
        "# Agent Domain Platforms",
        "",
        "Eight open-source libraries for editing and checking files. Start with a result, "
        "compare your input with the supported profile, then choose the CLI or its optional agent guide.",
        "",
        f"[Task guides]({PORTAL}) · [한국어 실행 가이드]({PORTAL}ko/) · "
        f"[Task catalog]({PORTAL}catalog.json) · [Eight agent skills]({ROOT}{DISCOVERY}/index.json)",
        "",
        "## What can I check?",
        "",
        "Each result comes from a synthetic example. Open the task for instructions or inspect "
        "the files directly on GitHub.",
        "",
        "| Library source | Task | Checked result |",
        "| --- | --- | --- |",
    ]
    for domain, repo, title, _ in DOMAINS:
        item = tasks[domain]
        card = item["worked_example"]
        url = package_source(item, domain, repo)
        if card["input_kind"] != "synthetic":
            raise ValueError(f"Review the profile links for {domain}")
        if any("|" in card[k] or "\n" in card[k] for k in ("question", "before", "after")):
            raise ValueError(f"Review the profile cells for {domain}")
        revision = card["source_commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError(f"Check the sample revision for {domain}")
        samples = f"{SOURCE}{ORG}/tree/{revision}/examples/verified/{domain}/sample"
        output.append(f"| [{title}]({url}) | [{card['question']}]({item['url']}#example) "
                      f"| {card['before']}. {card['after']}. [Files]({samples}) |")
    receipt = tasks["subtitles"]["worked_example"]["local_source"]
    available = {d for d, v in tasks.items() if v["worked_example"]["local_source"]}
    if available != {"weaving", "quilting", "subtitles", "lighting"}:
        raise ValueError("Review the offline instructions for the current source set")
    output += [
        "", "## Try a subtitle recut offline", "",
        f"[Follow a cut list across Korean and English SRT tracks]"
        f"({SOURCE}{ORG}/blob/main/examples/decisions/subtitles/README.md). "
        "See why one cue shifts by one second and another needs a decision.", "",
        f"Extract the [tested source ZIP]({receipt['source']}). From the extracted root, "
        "run these commands with Python 3.12 and a fresh output directory.",
        "", "```sh", " ".join(receipt["run_argv"]), " ".join(receipt["verify_argv"]), "```", "",
        "The subtitle example uses known cuts, prepared review decisions and two SRT tracks. "
        "The WIF, quilt-table and lighting examples also run without package installation. "
        "PDF table review requires the quilting PDF extra.",
        "", "## Choose a workflow for your own files", "",
        f"- [First checks]({SOURCE}{ORG}/blob/main/docs/first-checks/README.md) list supported inputs, "
        "version checks and what the commands will write.",
        f"- [Browse the skills]({SOURCE}{ORG}/tree/main/skills) or use the skills CLI to list them without installing.",
        f"- [Releases]({SOURCE}{ORG}/releases) and [capability index]({SOURCE}{ORG}/blob/main/capabilities.json) "
        "provide versioned archives, SHA-256 hashes, constraints and command arguments.",
        "", "```sh", f"skills add {ROOT} --list", "```", "",
        f"[Source and contributions]({SOURCE}{ORG}) · [Alpha {alpha} verification]({SOURCE}{ORG}/blob/{tag}/docs/verification-alpha{alpha}.md) "
        f"· [Report a result or blocker]({SOURCE}{ORG}/issues/new?template=workflow.yml)", "",
        "Reports are optional and public. Use a synthetic example and omit private information. "
        "Agents need user permission before posting.", "",
    ]
    return "\n".join(output).encode("utf-8")


def build_files():
    tasks = json.loads((OUTPUT.parent / "site/catalog.json").read_text(encoding="utf-8"))["tasks"]
    domains = {t["domain"]: t for t in tasks}
    if len(tasks) != len(DOMAINS) or set(domains) != {row[0] for row in DOMAINS}:
        raise ValueError("The task portal and organization domain list must agree")
    guides = skill_files(tasks)
    index_url = f"{ROOT}{DISCOVERY}/index.json"
    lines = [
        "# Agent Domain Platforms", "",
        "> Eight experimental command-line libraries for local file workflows.", "",
        f"- [Agent Skills Discovery index]({index_url})",
        f"- [Compare input profiles, limits and checked examples]({PORTAL}selection.json)",
        f"- [CLI versions, supported inputs, commands and checked examples]({PORTAL}catalog.json)",
        f"- [Task guides and existing-tool examples]({PORTAL}llms.txt)", "",
        "## Check your inputs", "",
        *first_checks.index_lines(tasks), "",
    ]
    entries = "\n".join(
        f"""    <li>
      <h2>{title}</h2>
      <p>{description}</p>
      <p><a href="{PORTAL}tasks/{domain}/#example">{escape(domains[domain]["worked_example"]["question"])}</a></p>
      <p><a href="{PORTAL}tasks/{domain}/#your-files">Check your inputs</a> · <a href="{package_source(domains[domain], domain, repo)}">Source</a> · <a href="/{DISCOVERY}/{domains[domain]['optional_agent_skill']['name']}/SKILL.md">Skill guide</a></p>
    </li>"""
        for domain, repo, title, description in DOMAINS
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agent Domain Platforms | Organization</title>
  <meta name="description" content="Source code and task guides for eight open-source domain libraries.">
  <link rel="canonical" href="{ROOT}">
  <link rel="alternate" type="application/json" href="{index_url}" title="Agent Skills Discovery">
  <style>
    body {{ font: 1rem/1.6 system-ui, sans-serif; color: #18302a; background: #f8fbf9; margin: 0; }}
    main {{ box-sizing: border-box; max-width: 47rem; margin: auto; padding: 2rem 1.25rem; }}
    ul {{ padding-inline-start: 1.5rem; }}
    li {{ padding-block: .5rem; }}
    h1, h2 {{ line-height: 1.2; }}
    h2 {{ font-size: 1.2rem; margin: 0; }}
    li p {{ margin: .4rem 0; }}
    a {{ color: #154c82; text-underline-offset: .16em; }}
    a:focus-visible {{ outline: 2px solid #154c82; outline-offset: 3px; }}
  </style>
</head>
<body>
<main>
  <h1>Agent Domain Platforms</h1>
  <p>Eight open-source libraries for agents that edit, validate, and export files in specific domains.</p>
  <p>Each experimental alpha has a checked example with synthetic inputs. See the result, check the input limits and review the commands before installing.</p>
  <p><a href="{index_url}">Skill index (JSON)</a> · <a href="{PORTAL}selection.json">Compare profiles (JSON)</a> · <a href="{PORTAL}catalog.json">Task catalog (JSON)</a> · <a href="/llms.txt">Agent reading list</a></p>
  <ul>
{entries}
  </ul>
  <p><a href="{PORTAL}">Project task portal</a> · <a href="{SOURCE}{ORG}">Project source</a> · <a href="{SOURCE}{ORG}/blob/main/LICENSE">Apache-2.0 license</a></p>
</main>
</body>
</html>
"""
    return {
        **guides,
        "llms.txt": "\n".join(lines).encode("utf-8"),
        ".nojekyll": b"",
        "index.html": html.encode("utf-8"),
        "robots.txt": (
            f"User-agent: *\nAllow: /\n\nSitemap: {ROOT}sitemap.xml\nSitemap: {PORTAL}sitemap.xml\n"
        ).encode("utf-8"),
        "sitemap.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"  <url><loc>{ROOT}</loc></url>\n"
            "</urlset>\n"
        ).encode("utf-8"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check exact bytes and reject extra entries.")
    parser.add_argument("--profile", action="store_true", help="Print the GitHub organization README as UTF-8.")
    args = parser.parse_args()
    expected = build_files()
    tasks = json.loads((OUTPUT.parent / "site/catalog.json").read_text(encoding="utf-8"))["tasks"]
    rendered = profile({item["domain"]: item for item in tasks})
    if args.profile:
        sys.stdout.buffer.write(rendered)
        return

    if OUTPUT.is_symlink() or (OUTPUT.exists() and not OUTPUT.is_dir()):
        parser.exit(1, f"{OUTPUT.name} must be a directory.\n")
    actual = {}
    allowed_dirs = {part for key in expected for part in Path(key).parents}
    for path in OUTPUT.rglob("*"):
        relative = path.relative_to(OUTPUT)
        if path.is_symlink():
            parser.exit(1, f"Refusing linked output {relative}\n")
        if path.is_dir() and relative in allowed_dirs:
            continue
        actual[relative.as_posix()] = path
    extra = sorted(actual.keys() - expected.keys())
    if extra:
        parser.exit(1, f"Unexpected entries in {OUTPUT.name}: {', '.join(extra)}\n")
    invalid = sorted(path.name for path in actual.values() if path.is_symlink() or not path.is_file())
    if invalid:
        parser.exit(1, f"Expected regular files in {OUTPUT.name}: {', '.join(invalid)}\n")

    if args.check:
        mismatches = [name for name, data in expected.items() if name not in actual or actual[name].read_bytes() != data]
        if mismatches:
            parser.exit(1, f"Missing or stale files in {OUTPUT.name}: {', '.join(mismatches)}\n")
        print(f"Verified {len(expected)} generated files in {OUTPUT.name}/.")
        return

    OUTPUT.mkdir(exist_ok=True)
    for name, data in expected.items():
        (OUTPUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUTPUT / name).write_bytes(data)
    print(f"Generated {len(expected)} files in {OUTPUT.name}/.")


if __name__ == "__main__":
    main()
