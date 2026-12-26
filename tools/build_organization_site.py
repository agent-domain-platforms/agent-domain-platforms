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
TABLEBRANCH = f"{ROOT}tablebranch/"
# The campaign guide has an independent MIT release. It is never a catalog task.
CAMPAIGN_SKILL = "trpg-session-prep"
CAMPAIGN_DIGEST = "c1ebe998efbd27b2a025c1ffda2dd659832cf13e8e051f00e878a509c0e76329"
CAMPAIGN_TASKS = (
    ("prepare-session", "Prepare a session for an absent player"),
    ("rehearse-branch", "Rehearse a branch without recording it"),
    ("exchange-data", "Exchange Foundry v13 journal text and compare a delivery CSV"),
    ("journal-pages", "Transfer one journal page after GM review"),
)
DISCOVERY = ".well-known/agent-skills"
CAMPAIGN_GUIDE = f"{ROOT}{DISCOVERY}/{CAMPAIGN_SKILL}/SKILL.md"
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


# Separate repositories publish these guides against their own tagged wheels.
# Keep their pins independent of the Alpha 10 task profiles.
INDEPENDENT = {
    "archives": ("archive-scans", "Archival scans", "check-scan-sequence",
                 "12ada1bb5ac94cebbfd151c3840346f9b11c968fb2ce64efc105c7fb1e998324"),
    "genealogy": ("genealogy-media", "GEDCOM media", "reconcile-gedcom-media",
                  "753f7976cf757dae29ae83cd5387396ea80cb7579117a1504a75207cc1f85348"),
    "photo": ("photo-handoff", "Photo handoff", "verify-photo-handoff",
              "1fc6027fe4c66abbb6e711a9ee4e8f4fcedd77b0452039993e9d58b21d6fe34a"),
}


def independent_guides(releases):
    """Cross-check the reviewed independent guides without a network or Git checkout."""
    by_domain = {row["domain"]: row for row in releases}
    if len(releases) != len(by_domain) or set(by_domain) != set(INDEPENDENT):
        raise ValueError("Review independent library coverage")
    guides = []
    for domain, (repo, title, name, digest) in INDEPENDENT.items():
        item = by_domain[domain]
        wheels = [a for a in item["release_assets"] if a["filename"].endswith(".whl")]
        url = SOURCE + repo
        if (item["repository"] != url or item["library_id"] != repo or len(wheels) != 1
                or item["tag"] != "v" + item["version"]
                or item["release_url"] != f"{url}/releases/tag/{item['tag']}"
                or item["capability_argv"] != [item["cli"], "capabilities"]):
            raise ValueError(f"Review independent source and release for {domain}")
        guides.append({**item, "title": title, "guide_digest": digest, "wheel": wheels[0],
                       "optional_agent_skill": {"name": name},
                       "skill_url": f"{ROOT}{DISCOVERY}/{name}/SKILL.md"})
    return guides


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
        header = re.match(r"---\nname: ([^\n]+)\ndescription: ([^\n]+)\nlicense: ([^\n]+)\n---\n",
                          content.decode("utf-8"))
        license_id = "MIT" if name == CAMPAIGN_SKILL else "Apache-2.0"
        if (not header or header[1] != name or header[3] != license_id
                or not 1 <= len(header[2].strip()) <= 1024):
            raise ValueError(f"Unexpected skill header for {name}")
        if name == CAMPAIGN_SKILL and hashlib.sha256(content).hexdigest() != CAMPAIGN_DIGEST:
            raise ValueError("Review the campaign guide against its pinned Tablebranch source")
        if "guide_digest" in item:
            wheel = item["wheel"]
            bindings = (wheel["url"], wheel["sha256"], item["checksums_url"],
                        item["released_capability_url"], " ".join(item["capability_argv"]))
            if (hashlib.sha256(content).hexdigest() != item["guide_digest"]
                    or not all(value.encode() in content for value in bindings)):
                raise ValueError(f"Independent guide or installer changed for {name}")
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


def campaign_lines():
    """Link the standalone project's guide outside the library release tables."""
    return [
        "## Tablebranch for tabletop RPG campaigns", "",
        f"[Tablebranch]({TABLEBRANCH}) is a separate local tool for game masters and agents. "
        "Keep campaign records private and check player-specific exports before sharing.", "",
        *(f"- [{label}]({TABLEBRANCH}#{anchor})" for anchor, label in CAMPAIGN_TASKS),
        "", f"[Session prep skill (MIT)]({CAMPAIGN_GUIDE}) · "
        f"[Agent workflows (JSON)]({TABLEBRANCH}agent.json) · "
        f"[한국어]({TABLEBRANCH}ko/) · [日本語]({TABLEBRANCH}ja/)", "",
    ]


def profile(tasks, independent):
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
        "Eleven open-source libraries for editing and checking files. Start with a result, "
        "compare your input with the supported profile, then choose the CLI or its optional agent guide.",
        "",
        f"[Task guides]({PORTAL}) · [한국어 실행 가이드]({PORTAL}ko/) · "
        f"[Task catalog]({PORTAL}catalog.json) · [Agent skills]({ROOT}{DISCOVERY}/index.json)",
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
    for item in independent:
        output.append(f"| [{item['title']}]({item['repository']}) | [{item['intent']}]({item['skill_url']}) "
                      f"| {item['example']} [Release {item['version']}]({item['release_url']}) |")
    receipt = tasks["subtitles"]["worked_example"]["local_source"]
    available = {d for d, v in tasks.items() if v["worked_example"]["local_source"]}
    if available != {"weaving", "quilting", "subtitles", "lighting"}:
        raise ValueError("Review the offline instructions for the current source set")
    output += [
        "", *campaign_lines(), "## Try a subtitle recut offline", "",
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
    catalog = json.loads((OUTPUT.parent / "site/catalog.json").read_bytes())
    tasks = catalog["tasks"]
    independent = independent_guides(catalog["independent_releases"])
    domains = {t["domain"]: t for t in tasks}
    if len(tasks) != len(DOMAINS) or set(domains) != {row[0] for row in DOMAINS}:
        raise ValueError("The task portal and organization domain list must agree")
    campaign = {"optional_agent_skill": {"name": CAMPAIGN_SKILL}}
    guides = skill_files([*tasks, *independent, campaign])
    index_url = f"{ROOT}{DISCOVERY}/index.json"
    lines = [
        "# Agent Domain Platforms", "",
        "> Eleven experimental command-line libraries for local file workflows.", "",
        f"- [Agent Skills Discovery index]({index_url})",
        f"- [All eleven packages and their release assets]({PORTAL}libraries.json)",
        f"- [Compare the eight bundle profiles, limits and checked examples]({PORTAL}selection.json)",
        f"- [CLI versions, supported inputs, commands and checked examples]({PORTAL}catalog.json)",
        f"- [Task guides and existing-tool examples]({PORTAL}llms.txt)", "",
        *campaign_lines(),
        "## Independent releases", "",
        *(f"- [{row['title']}]({row['skill_url']}) · [{row['name']} {row['version']}]({row['release_url']}) "
          f"· `{json.dumps(row['capability_argv'])}` · {row['intent']} {row['limit']}" for row in independent),
        "", "## Check your inputs for the eight bundled libraries", "",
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
    entries += "".join(
        f"""
    <li>
      <h2>{escape(row['title'])}</h2>
      <p>{escape(row['intent'])} {escape(row['limit'])}</p>
      <p>{escape(row['example'])}</p>
      <p><a href="{row['release_url']}">Release {escape(row['version'])}</a> · <a href="{row['repository']}">Source</a> · <a href="{row['skill_url']}">Skill guide</a></p>
    </li>"""
        for row in independent
    )
    campaign_links = "\n".join(
        f'      <li><a href="{TABLEBRANCH}#{anchor}">{escape(label)}</a></li>'
        for anchor, label in CAMPAIGN_TASKS
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agent Domain Platforms | Organization</title>
  <meta name="description" content="Guides for eleven open-source file libraries and Tablebranch, a local tabletop RPG campaign tool.">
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
  <p>Eleven open-source libraries for agents that edit, validate, and export files in specific domains.</p>
  <p>Each experimental alpha has a checked example with synthetic inputs. See the result, check the input limits and review the commands before installing.</p>
  <p><a href="{index_url}">Skill index (JSON)</a> · <a href="{PORTAL}libraries.json">All 11 packages (JSON)</a> · <a href="{PORTAL}selection.json">Compare 8 bundle profiles (JSON)</a> · <a href="{PORTAL}catalog.json">Task catalog (JSON)</a> · <a href="/llms.txt">Agent reading list</a></p>
  <section>
    <h2><a href="{TABLEBRANCH}">Tablebranch for tabletop RPG campaigns</a></h2>
    <p>This independent project helps game masters check campaign records and player handouts offline.</p>
    <ul>
{campaign_links}
    </ul>
    <p><a href="{CAMPAIGN_GUIDE}">Session prep skill (MIT)</a> · <a href="{TABLEBRANCH}agent.json">Agent workflows (JSON)</a> · <a hreflang="ko" lang="ko" href="{TABLEBRANCH}ko/">한국어</a> · <a hreflang="ja" lang="ja" href="{TABLEBRANCH}ja/">日本語</a></p>
  </section>
  <h2>File libraries</h2>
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
            f"Sitemap: {TABLEBRANCH}sitemap.xml\n"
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
    catalog = json.loads((OUTPUT.parent / "site/catalog.json").read_bytes())
    rendered = profile({item["domain"]: item for item in catalog["tasks"]},
                       independent_guides(catalog["independent_releases"]))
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
