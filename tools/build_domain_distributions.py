"""Build local source snapshots for the eight domain distributions."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from urllib.parse import quote

import first_checks

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / ".release-validation/unassisted-recovery/distributions"
REPOSITORY = "https://github.com/agent-domain-platforms/agent-domain-platforms"
RELEASE = "v0.1.0-alpha.10"
GUIDES = "skills-v0.1.6"
CHECKS = "97a2e0eb0d74e0ac1db9382f36e0e327d1e75ee8"
PINS = {RELEASE: CHECKS, GUIDES: "e7e458c927105c0700c9cfc2065c6bba062672b2"}
DOMAINS = {
    "quilting": {
        "repo": "quilting-patterns",
        "integration": "openpyxl-quilting",
        "integration_title": "Compare an Excel cutting list with the accepted kit in openpyxl",
        "skill": "quilt-cutting-list",
        "title": "Check a quilt pattern cutting list and fabric yardage by size",
        "tag": RELEASE,
        "summary": "Recalculate cuts, assembly counts and purchases from a new quilt grid. Extract cutting rows from a text PDF with page and line evidence for review.",
        "workflows": (
            "Compare alternative column counts around a fixed center panel.",
            "Experimental. Compare cutting rows and purchase lengths at different usable fabric widths.",
            "Recalculate cuts, assembly counts and purchases from a new quilt grid.",
            "Experimental — Extract cutting rows from a text PDF with page and line evidence for review.",
            "Audit a cutting table and inspect individual findings even when the CLI exits successfully.",
            "Resize one size, validate and select the candidate, commit and verify the exported kit.",
        ),
        "example": "adp-quilting audit examples/wrong-yardage.json",
        "expect": "Read the valid field and findings. The supplied table fails its fabric check.",
    },
    "subtitles": {
        "repo": "subtitles-recut",
        "skill": "retime-srt-cuts",
        "title": "Retime Korean and English SRT subtitles after multiple video cuts",
        "tag": RELEASE,
        "integration": "pysubs2-subtitles",
        "integration_title": "Read back both subtitle tracks with pysubs2",
        "export_requirement": "ZIP export requires an existing local output directory with hard link support.",
        "summary": "Convert a single-source 25 fps CMX 3600 edit list into deletion intervals for SRT review. Distinguish fixed offset, accumulating drift and one timing jump using supplied cue matches.",
        "workflows": (
            "Review Korean and English cue decisions by deletion interval.",
            "Experimental. Flag short remaining cues using a caller-supplied duration threshold.",
            "Convert a single-source 25 fps CMX 3600 edit list into deletion intervals for SRT review.",
            "Experimental — Distinguish fixed offset, accumulating drift and one timing jump using supplied cue matches.",
            "Apply one or more original-time deletions, review partial cues per language and validate the revised candidate.",
            "Commit the reviewed pair, retry the request with its original ID and verify the exported ZIP.",
        ),
        "example": ("adp-subtitles --state review.db propose --request-id plan-1 --video-version demo-v1 "
                    "--ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json"),
        "expect": "The four cuts flag six cues. A keep decision preserves all text and shortens the display time.",
    },
    "lighting": {
        "repo": "lighting-patch",
        "integration": "pymvr-lighting",
        "integration_title": "Match an MVR design to the handoff CSV with pymvr",
        "skill": "mvr-dmx-patch",
        "title": "Compare an MVR stage lighting design with a DMX patch CSV",
        "tag": RELEASE,
        "export_requirement": "Writing an artifact requires an existing local output directory with hard link support.",
        "summary": "Reconcile a grandMA3 Patch2PDF CSV with MVR fixtures using explicit mapping. Read single-break GDTF mode footprints to detect understated DMX ranges and hidden overlaps.",
        "workflows": (
            "Compare two patch validations against one MVR design.",
            "Experimental. Find contiguous free DMX slots within one universe.",
            "Reconcile a grandMA3 Patch2PDF CSV with MVR fixtures using explicit mapping.",
            "Experimental — Read single-break GDTF mode footprints to detect understated DMX ranges and hidden overlaps.",
            "Import both files, resolve fixture identity, inspect the proposed patch and export the review.",
            "Check a rejected update, recover the prior receipt and verify the committed CSV.",
        ),
        "example": "python examples/run_demo.py demo-output",
        "expect": "Use a fresh output directory. The demo exercises a valid patch and a rejected update.",
    },
    "publishing": {
        "repo": "publishing-pdf",
        "title": "Generate multipage product tables and fixed-layout A4 cards with Typst",
        "tag": RELEASE,
        "skill": "pdf-product-cards",
        "integration": "typst-publishing",
        "integration_title": "Typst native package and checked catalog PDF integration",
        "summary": "Reflow a four-column A4 product table while tracking row IDs and page changes. Compare approved copy and layout alternatives within a render budget.",
        "workflows": (
            "Plan cell edits from two CSV price lists with matching row IDs and order.",
            "Experimental. Move a row and inspect the resulting page breaks in a four-column PDF.",
            "Reflow a four-column A4 product table while tracking row IDs and page changes.",
            "Experimental — Compare approved copy and layout alternatives within a render budget.",
            "Update approved copy and its image binding, validate the candidate PDF, then commit and export.",
            "Swap two product cards, check glyph bounds and apply approved shorter copy after an overflow diagnostic.",
        ),
        "runtime_note": "Set up Typst 0.15.1 and the pinned Noto Sans KR font as documented in the package README.",
    },
    "weaving": {
        "repo": "weaving-wif",
        "title": "WIF weaving draft editing, drawdown and float checks",
        "tag": RELEASE,
        "skill": "wif-weaving",
        "integration": "wif-interoperability",
        "integration_title": "Bounded WIF exchange with Weave Generator",
        "summary": "Search for treadling changes that meet float limits across repeat boundaries. Edit a four- or eight-shaft WIF while preserving metadata and color assignments.",
        "workflows": (
            "Compare a source WIF with an export and an explicit list of intended edits.",
            "Experimental. Protect selected drawdown crossings during a treadling search.",
            "Search for treadling changes that meet float limits across repeat boundaries.",
            "Experimental — Edit a four- or eight-shaft WIF while preserving metadata and color assignments.",
            "Reassign the shaft for one warp end and update selected picks on the same candidate, then derive, validate and export.",
            "Check finite and repeat-boundary floats under a caller-defined policy before committing a treadling alternative.",
        ),
        "runtime_note": "Use an existing local export directory on a filesystem that supports hard links. Each axis needs a valid default color or a complete explicit per-thread color list.",
    },
    "garment": {
        "repo": "garment-patterns",
        "title": "FreeSewing Sandy skirt pattern editing and SVG export",
        "tag": RELEASE,
        "skill": "freesewing-sandy-pattern",
        "integration": "freesewing-sandy",
        "integration_title": "Direct FreeSewing Sandy regeneration and SVG comparison",
        "summary": "Change a Sandy waistband to 40 or 50 mm while preserving waist and total length. Check three explicit sizes together before exporting a pattern set.",
        "workflows": (
            "Check the physical scale of a Sandy SVG against its reference rectangle.",
            "Experimental. Change waist and waist-to-floor measurements together in a single candidate.",
            "Change a Sandy waistband to 40 or 50 mm while preserving waist and total length.",
            "Experimental — Check three explicit sizes together before exporting a pattern set.",
            "Adjust the natural waist and waist-to-floor measurements in one project, validating and committing each change.",
            "Reopen saved state, change the seam allowance between 0 mm and 10 mm, check the geometry and export the revision.",
        ),
        "runtime_note": "The archive requires Node.js 22+. Source tests use pnpm 11.25.0 and Node.js 22.13+.",
    },
    "packaging": {
        "repo": "packaging-labels",
        "title": "SVG label copy editing, PDF export and EAN-13 verification",
        "tag": RELEASE,
        "skill": "ean13-label-editing",
        "integration": "pymupdf-zxing-label",
        "integration_title": "Independent PyMuPDF and ZXing-C++ PDF readback",
        "summary": "Check left and right EAN-13 quiet zones in the rendered label PDF. Generate two SKU variants from one template and check each approval separately.",
        "workflows": (
            "Compare label font sizes against one approval and inspect PDF evidence.",
            "Experimental. Check two SKU and EAN-13 pairs for a repeated code.",
            "Check left and right EAN-13 quiet zones in the rendered label PDF.",
            "Experimental — Generate two SKU variants from one template and check each approval separately.",
            "Apply approved wording and placement, export a candidate PDF, and confirm the revision after the SVG and PDF checks pass.",
            "Check the approved minimum font size in source text and exported glyphs, then correct the candidate if validation fails.",
        ),
        "runtime_note": "Use Python 3.12 or 3.13 with compatible native PDF and barcode dependencies.",
    },
    "stained-glass": {
        "repo": "stained-glass-design",
        "title": "Stained-glass panel geometry, material area and SVG/DXF export",
        "tag": RELEASE,
        "skill": "stained-glass-panels",
        "integration": "ezdxf-stained-glass",
        "integration_title": "Native ezdxf entity and material-area readback",
        "summary": "Inspect straight PDF paths for open ends, closed contours and scale discrepancies. Split a rectangular piece vertically and track the resulting three pieces.",
        "workflows": (
            "Find seam positions within material limits for two rectangular pieces.",
            "Experimental. Generate a three-strip SVG guide with two specified seam gaps.",
            "Inspect straight PDF paths for open ends, closed contours and scale discrepancies.",
            "Experimental — Split a rectangular piece vertically and track the resulting three pieces.",
            "Move the seam, inspect material area overages, and reassign an existing material on the candidate before validating and committing.",
            "Export to SVG and DXF, check delivery status, and retry the original export operation to recover a missing or altered file.",
            "Derive an SVG shared-seam cut guide from the committed design, verify the requested gap, and recover its immutable receipt and file.",
        ),
        "runtime_note": "Use Python 3.11 or newer with the geometry and DXF dependencies.",
    },
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def digest(content):
    return hashlib.sha256(content).hexdigest()


def tracked_files(commit, *paths):
    archive = git("archive", "--format=tar", commit, "--", *paths)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tree:
        for member in tree:
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported release entry: {member.name}")
            with tree.extractfile(member) as blob:
                yield member.name, blob.read(), bool(member.mode & 0o111)


def write_file(root, path, content, executable=False):
    target = root / path
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Invalid release path: {path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(content)
    if executable:
        target.chmod(0o755)


def bullets(items):
    return "\n".join(f"- {item}" for item in items)


def worked_example(platform, config, task):
    domain = platform["domain"]
    card = task["worked_example"]
    if (task["domain"] != domain or task["version"] != platform["version"]
            or task["release_assets"] != platform["release_assets"]
            or task["optional_agent_skill"]["name"] != config["skill"]
            or task["optional_agent_skill"]["reference"] != GUIDES
            or card["input_kind"] != "synthetic"):
        raise ValueError(f"Example and package disagree for {domain}")
    example = f"examples/verified/{domain}"
    sample = f"{example}/sample"
    fields = ("question", "before", "after", "input_kind", "runner", "side_effects",
              "plan_argv", "run_argv", "verify_argv", "summary_argv", "verify_sample_argv")
    local = card["local_source"]
    if local:
        local = {key: value for key, value in local.items() if key != "source"}
        local["cwd"] = "repository-root"
        if local["cli_prefix"][-2:] != ["tools/source_cli.py", domain] or local["package_install"]:
            raise ValueError(f"Unexpected local command for {domain}")
    return {
        **{k: card[k] for k in fields},
        "local_source": local,
        "guide": f"{example}/README.md",
        "receipt": f"{sample}/workflow-result.json",
        "artifacts": [f"{sample}/{p}" for p in card["summary_files"] if p != "workflow-result.json"],
        "sha256": {f"{sample}/{k}": v["sha256"] for k, v in card["files"].items()},
    }


def readme(platform, config, release, skill_path, demo, check):
    hints = platform["selection_hints"]
    docs = platform["readme"]
    capability = platform["capability"]
    source = platform["source"]
    command = " ".join(platform["capability_argv"])
    is_garment = platform["domain"] == "garment"
    installer = "npm install --no-audit --no-fund" if is_garment else "python -m pip install"
    archive = platform["release_assets"][0]["filename"]
    asset_kind = "npm archive" if is_garment else "Python wheel"
    install = f"{installer} ./{archive}"
    tests = (
        "pnpm install --frozen-lockfile\npnpm test"
        if is_garment
        else "python -m pip install . pytest\npython -m pytest -q"
    )
    environment = "an npm consumer project" if is_garment else "an activated virtual environment"
    code_fence = chr(96) * 3
    runtime = config.get("runtime_note", "Use Python 3.11 or newer in a fresh virtual environment.")
    if "export_requirement" in config:
        runtime += " " + config["export_requirement"]
    example = ""
    if "example" in config:
        if platform["domain"] == "quilting":
            tests = 'python -m pip install ".[test]"\npython -m pytest -q'
        example = f"""## Try the included example

After installation, start at the root of this checkout.

{code_fence}sh
cd {source}
{config['example']}
{code_fence}

{config['expect']}

"""
    integration = ""
    if "integration" in config:
        integration = f"""## Existing-tool integration example

[{config['integration_title']}](https://agent-domain-platforms.github.io/agent-domain-platforms/integrations/{config['integration']}/) provides runnable source, tested versions and explicit interoperability limits. The maintainers publish the [example source]({REPOSITORY}/tree/main/integrations/{config['integration']}) separately from this release snapshot.

"""
    links = " · ".join(f"[{Path(f).name}]({f})" for f in demo["artifacts"])
    setup = {
        "publishing": "Install Typst 0.15.1 on PATH and set ADP_FONT_DIR as described in the package guide.",
        "garment": "Install Node.js 22+ and npm first.",
        "packaging": "Check the native PDF and barcode requirements in the package guide.",
    }.get(platform["domain"], "")
    run_note = " ".join(filter(None, (
        setup, "Use a fresh output directory. The run downloads and checks the archive, "
        "installs dependencies temporarily and writes local files. It uploads nothing.",
    )))
    domain = platform["domain"]
    local = demo["local_source"]
    offline = ""
    if local:
        limitation = " Quilt PDF review needs the installed package." if domain == "quilting" else ""
        offline = f"""### Run from this source tree

With Python 3.12 and a trusted checkout, run these commands from its root. The first creates a new directory. All three run offline, without installing the package.{limitation}

{code_fence}sh
{' '.join(local['run_argv'])}
{' '.join(local['verify_argv'])}
{' '.join(local['summary_argv'])}
{code_fence}

To work on your own inputs, use `{' '.join(local['cli_prefix'])} --help` and check the [supported profile]({docs}).

"""
    recovery = {
        "publishing": "How to keep the image and card positions while fixing overflowing copy",
        "weaving": "How to check both sides of a repeating draft and preserve unedited WIF bytes",
        "garment": "How to measure the stitching line and reject a stale pattern",
        "packaging": "How to fit longer text at the approved font minimum and read the PDF barcode",
        "stained-glass": "How to keep a new seam position after a material limit fails",
    }.get(domain)
    if recovery:
        links += f" · [{recovery}]({REPOSITORY}/tree/{GUIDES}/examples/decisions/{domain})"
    task = {
        "subtitles": "Apply the same cuts to two independent tracks. Review each cue that crosses a cut and check the exported pair. A CMX 3600 edit decision list (EDL) must use a single source at 25 fps.",
        "quilting": "Use the quilt yardage calculator with rectangular cutting rows and a fixed center panel. Resize one pattern grid and check the other size against its original table.",
        "lighting": "Run offline MVR patch validation against a CSV, match fixtures and check DMX overlaps. The CLI leaves the live console alone.",
        "weaving": "Edit threading and treadling in a four- or eight-shaft WIF. Check the weaving drawdown and repeat floats on both faces before committing the change.",
        "garment": "Change the waist or length of a FreeSewing Sandy skirt. Compare the waistband attachment with the skirt stitching line in the exported SVG and JSON.",
        "publishing": "Replace approved text and images in two fixed product cards. The card profile prints SKU-A and SKU-B and requires approved 700 × 300 RGB PNGs.",
        "packaging": "Edit approved copy in a supported SVG label. Check glyph bounds and decode the existing EAN-13 barcode in the rendered PDF before accepting a revision.",
        "stained-glass": "Keep piece IDs and material assignments visible across SVG and DXF. The shared-seam workflow takes two adjacent rectangular pieces in millimetres.",
    }[domain]
    asset_rows = "\n".join(
        f"| [{asset['filename']}]({asset['url']}) | {chr(96)}{asset['sha256']}{chr(96)} |"
        for asset in platform["release_assets"]
    )
    return f"""# {config['title']}

{task}

## {demo['question']}

{demo['before']}. {demo['after']}. This example uses synthetic inputs.

{links} · [Check results]({demo['receipt']}) · [How it works]({demo['guide']})

{config['summary']}

{platform['name']} {platform['version']} is an experimental alpha. This source distribution is maintained from the [Agent Domain Platforms monorepo]({REPOSITORY}) and uses the same package and public release archives.

[Input limits and commands]({docs}) · [Agent guide]({skill_path}) · [Machine-readable index](capabilities.json)

## Check your inputs

Use [first-check.json](first-check.json) to compare your files with this version's supported inputs.
The [online guide]({check['url']}) also links to the release and examples.
Before opening files, run the version check in the JSON guide. Stop if
`{check['version_check']['json_pointer']}` is missing or differs from
`{platform['version']}`.

For a local trial, start with these synthetic source files. Source digests in the JSON guide cover the
originals. Use fresh copies and review all conditions before running each command.

{bullets([f"[{r['source']}]({source}/{r['source']}) → {r['target']}. " + ("" if r["required"] else "Optional. ") + r["note"] for r in check['sample_inputs']['files']])}

## Check the example offline

Use Python 3.12 at the root of this checkout. These commands show requirements and compare the bundled files with the saved receipt. They need no package installation.

{code_fence}sh
{' '.join(demo['plan_argv'])}
{' '.join(demo['verify_sample_argv'])}
{code_fence}

{offline}### Repeat the workflow with the release archive

{run_note}

{code_fence}sh
{' '.join(demo['run_argv'])}
{' '.join(demo['verify_argv'])}
{' '.join(demo['summary_argv'])}
{code_fence}

The summary checks the bundled run locally. It leaves out personal paths and file contents. You can [report an outcome or a blocker]({REPOSITORY}/issues/new?template=workflow.yml). Reports are public. Omit private files, paths and personal details. Agents need user permission to post.

{example}{integration}## Supported inputs

{bullets(hints['accepted_inputs'])}

## Compose operations

{bullets(config['workflows'])}

The [CLI reference and worked examples]({docs}) show how to pass state, validation, artifact and operation references between commands. The [capability contract]({capability}) defines the exact request and response fields. The [platform overview]({platform['introduction']}) describes release verification.

### Choose another workflow in these cases

{bullets(hints['choose_other_route_when'])}

## Install a verified release

{runtime}

Download the {asset_kind} listed below. Check its SHA-256 against the [published checksums]({release['checksums_url']}) and [release manifest]({release['manifest_url']}). Run these commands in {environment}. Adjust the archive path to match its download location.

{code_fence}sh
{install}
{command}
{code_fence}

| Archive | SHA-256 |
| --- | --- |
{asset_rows}

[Canonical release]({release['release_url']})

## Test this checkout

{runtime} Start at the root of the checkout.

{code_fence}sh
cd {source}
{tests}
{code_fence}

See the [package README]({docs}) for setup and the [domain index](capabilities.json) for machine-readable release information.

## Source and contributions

Package code, capability data, tests and fixtures come from the tagged release. The [reviewed setup guide]({check["setup_url"]}) may contain later documentation fixes. Contribute changes to the [canonical monorepo]({REPOSITORY}/blob/main/CONTRIBUTING.md) under {source}. The [source manifest](source-manifest.json) records source commits and file digests. To regenerate, use the recorded version of the [generator]({REPOSITORY}/blob/main/tools/build_domain_distributions.py) in a canonical checkout with the referenced tags and run the following from its root. Replace new-output-directory with a path that does not exist.

{code_fence}sh
python tools/build_domain_distributions.py --domain {platform['domain']} --output new-output-directory
{code_fence}

The generated checkout is under {config['repo']} in the output directory. Generation uses local Git objects.

[Apache-2.0 license](LICENSE) · [Package third-party notices]({source}/THIRD_PARTY_NOTICES.md)
""".encode("utf-8")


def materialize(output, platform, config, task):
    tag = config["tag"]
    demo = worked_example(platform, config, task)
    commit = PINS[tag]
    source = platform["source"]
    skill_dir = f"skills/{config['skill']}"
    skill_path = f"{skill_dir}/SKILL.md"
    example_dir = f"examples/verified/{platform['domain']}"
    catalog_tag = tag
    download = f"{REPOSITORY}/releases/download/{tag}"
    for asset in platform["release_assets"]:
        if asset["url"] != f"{download}/{asset['filename']}":
            raise ValueError(f"Unexpected archive for {tag}: {asset['url']}")
    intro = platform["introduction"]
    git("cat-file", "-e", f"{commit}:{intro}")
    platform = {**platform, "introduction": f"{REPOSITORY}/blob/{commit}/{quote(intro)}"}
    if "export_requirement" in config:
        rule = {"kind": "filesystem", "requirement": config["export_requirement"]}
        if rule not in platform["prerequisites"]:
            platform["prerequisites"] = [*platform["prerequisites"], rule]
    release = {
        "tag": tag,
        "source_commit": commit,
        "release_url": f"{REPOSITORY}/releases/tag/{tag}",
        "manifest_url": f"{download}/release-manifest.json",
        "checksums_url": f"{download}/SHA256SUMS",
    }
    index = {
        "schema_version": "1",
        "name": config["repo"],
        "status": "experimental-alpha",
        "description": config["summary"],
        "relative_paths_base": "repository-root",
        "repository": REPOSITORY,
        "distribution": release,
        "platforms": [platform],
        "optional_skill": skill_path,
        "worked_example": demo,
    }
    destination = output / config["repo"]
    manifest = {
        "schema_version": "1",
        "canonical_repository": REPOSITORY,
        "package": {"tag": tag, "commit": commit, "path": source},
        "catalog": {"tag": catalog_tag, "commit": PINS[catalog_tag], "path": "capabilities.json"},
        "skill": {"tag": GUIDES, "commit": PINS[GUIDES], "path": skill_dir},
        "example": {"tag": GUIDES, "commit": PINS[GUIDES], "path": example_dir, "catalog": "site/catalog.json"},
        "generator": {"path": "tools/build_domain_distributions.py", "sha256": digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))},
        "files": {},
    }
    files = manifest["files"]
    # Keep runtime files pinned to the release, including the original capability card.
    guide_ref = first_checks.setup_ref(tag)
    guide_commit = commit if guide_ref == tag else guide_ref
    groups = [(tag, ("LICENSE", ".gitignore", source)),
              (GUIDES, (".gitattributes", "tools/try_workflow.py", example_dir, skill_dir))]
    required = [platform["readme"], platform["capability"], f"{source}/THIRD_PARTY_NOTICES.md",
                skill_path, "tools/try_workflow.py", f"{example_dir}/run.py", demo["guide"],
                demo["receipt"], *demo["artifacts"]]
    if demo["local_source"]:
        groups.append((GUIDES, ("tools/source_cli.py",)))
        required.append("tools/source_cli.py")
    for ref, paths in groups:
        for path, content, executable in tracked_files(PINS[ref], *paths):
            source_commit = PINS[ref]
            if ref == tag and path == platform["readme"] and guide_commit != commit:
                content = git("show", f"{guide_commit}:{path}")
                source_commit = guide_commit
            write_file(destination, path, content, executable)
            files[path] = {"source_commit": source_commit, "source_path": path, "sha256": digest(content)}
    check_path = f"site/tasks/{platform['domain']}/first-check.json"
    check = json.loads(git("show", f"{CHECKS}:{check_path}"))
    if (check["domain"] != platform["domain"] or check["cwd"] != source
            or check["release_tag"] != tag or check["version"] != platform["version"]
            or check["version_check"]["expected"] != platform["version"]
            or check["version_check"]["argv"] != platform["capability_argv"]
            or check["release_install"] != first_checks.release_install(platform, tag)):
        raise ValueError(f"First check does not match the selected release for {source}")
    check["setup_url"] = f"{REPOSITORY}/blob/{guide_ref}/{platform['readme']}"
    check["sample_inputs"] = first_checks.sample_inputs(check, destination)
    for row in check["sample_inputs"]["files"]:
        item = files[f"{source}/{row['source']}"]
        if item["sha256"] != row["sha256"] or item["source_commit"] != commit:
            raise ValueError(f"Unexpected reference input in {source}")
    check_bytes = json_bytes(check)
    index["first_check"] = {"path": "first-check.json", "sha256": digest(check_bytes),
                            "guide": check["url"], "version_check": check["version_check"]}
    spec = f"docs/first-checks/inputs/{platform['domain']}.json"
    manifest["first_check"] = {
        "base_commit": CHECKS, "base_path": check_path,
        "inputs_path": spec, "inputs_sha256": digest((ROOT / spec).read_bytes()),
        "helper": "tools/first_checks.py",
        "helper_sha256": digest(Path(first_checks.__file__).read_bytes().replace(b"\\r\\n", b"\\n")),
    }
    for expected in required:
        if expected not in files:
            raise ValueError(f"Missing tagged file: {expected}")
    for path, expected in demo["sha256"].items():
        if path not in files or files[path]["sha256"] != expected:
            raise ValueError(f"Example digest mismatch for {path}")
    for path, content in (
        ("README.md", readme(platform, config, release, skill_path, demo, check)),
        ("first-check.json", check_bytes),
        ("capabilities.json", json_bytes(index)),
    ):
        write_file(destination, path, content)
        files[path] = {"sha256": digest(content)}
    manifest["files"] = dict(sorted(files.items()))
    write_file(destination, "source-manifest.json", json_bytes(manifest))
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", action="append", choices=DOMAINS, help="Repeat to select several domains. Default: all.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="New directory for the source snapshots.")
    args = parser.parse_args()
    try:
        for tag, expected in PINS.items():
            actual = git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").decode().strip()
            if actual != expected:
                raise ValueError(f"{tag} resolves to {actual}, expected {expected}")
        catalogs = {}
        site = json.loads(git("show", f"{PINS[GUIDES]}:site/catalog.json"))
        tasks = {item["domain"]: item for item in site["tasks"]}
        args.output.mkdir(parents=True)
        for domain in dict.fromkeys(args.domain or DOMAINS):
            config = DOMAINS[domain]
            tag = config["tag"]
            if tag not in catalogs:
                catalog = json.loads(git("show", f"{PINS[tag]}:capabilities.json"))
                catalogs[tag] = {item["domain"]: item for item in catalog["platforms"]}
            platforms = catalogs[tag]
            count = materialize(args.output, platforms[domain], config, tasks[domain])
            print(f"{config['repo']}: {count} files plus source manifest")
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
