"""Build local source snapshots for the eight domain distributions."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / ".release-validation/unassisted-recovery/distributions"
REPOSITORY = "https://github.com/agent-domain-platforms/agent-domain-platforms"
ALPHA3 = "v0.1.0-alpha.3"
ALPHA4 = "v0.1.0-alpha.4"
ALPHA5 = "v0.1.0-alpha.5"
ALPHA6 = "v0.1.0-alpha.6"
ALPHA7 = "v0.1.0-alpha.7"
ALPHA8 = "v0.1.0-alpha.8"
SKILLS_TAG = "skills-v0.1.1"
PINS = {
    ALPHA3: "1f7bba9144adb5e41258e6be2a3da390a6bb956a",
    ALPHA4: "eee8986010183f4d560b5c9d9a46ac2b2a05fad7",
    ALPHA5: "5048ebf195ebd95cb10a65c9ea8b3ff9e309d1bb",
    ALPHA6: "50ef91f22600faefcc280af56d37a431d22a3446",
    ALPHA7: "a17a11d8a16fa0d82dbd6ec70ff1261b13236445",
    ALPHA8: "b941999cbf5794ce137f3d6576ff121037353f95",
    SKILLS_TAG: "ecec5faf74ed77b515f9fdfbeb12cc7b874fff85",
    "skills-v0.1.2": "50ef91f22600faefcc280af56d37a431d22a3446",
}
CATALOG_TAG = ALPHA6
DOMAINS = {
    "quilting": {
        "repo": "quilting-patterns",
        "title": "Check a quilt pattern cutting list and fabric yardage by size",
        "tag": ALPHA7,
        "summary": (
            "Audit a structured quilt pattern before cutting fabric. Compare piece counts, "
            "finished dimensions and strip yardage across sizes with a local Python CLI. "
            "In the included example, a purchase of 18 inches falls short of the required 22½ inches."
        ),
        "workflows": (
            "Audit a cutting table and inspect individual findings even when the CLI exits successfully.",
            "Resize one size, validate and select the candidate, commit and verify the exported kit.",
        ),
        "example": "adp-quilting audit examples/wrong-yardage.json",
        "expect": "Read the valid field and findings. The supplied table fails its fabric check.",
    },
    "subtitles": {
        "repo": "subtitles-recut",
        "title": "Retime Korean and English SRT subtitles after multiple video cuts",
        "tag": ALPHA8,
        "integration": "pysubs2-subtitles",
        "integration_title": "Read back both subtitle tracks with pysubs2",
        "export_requirement": "ZIP export requires an existing local output directory with hard link support.",
        "summary": (
            "Use one list of deleted time ranges to retime two subtitle tracks with different "
            "cue boundaries. Review every line that crosses a cut. Export both SRT files and "
            "a cue-by-cue JSON report from a local Python CLI."
        ),
        "workflows": (
            "Apply one or more original-time deletions, review partial cues per language and validate the revised candidate.",
            "Commit the reviewed pair, retry the request with its original ID and verify the exported ZIP.",
        ),
        "example": ("adp-subtitles --state review.db propose --request-id plan-1 --video-version demo-v1 "
                    "--ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json"),
        "expect": "The four cuts flag six cues. A keep decision preserves all text and shortens the display time.",
    },
    "lighting": {
        "repo": "lighting-patch",
        "title": "Compare an MVR stage lighting design with a DMX patch CSV",
        "tag": ALPHA7,
        "export_requirement": "Writing an artifact requires an existing local output directory with hard link support.",
        "summary": (
            "Reconcile an MVR fixture list with a venue patch by UUID or explicit mapping. "
            "Check DMX address conflicts and export a verified CSV with a local Python CLI. "
            "The workflow runs offline and sends no commands to a console."
        ),
        "workflows": (
            "Import both files, resolve fixture identity, inspect the proposed patch and export the review.",
            "Check a rejected update, recover the prior receipt and verify the committed CSV.",
        ),
        "example": "python examples/run_demo.py demo-output",
        "expect": "Use a fresh output directory. The demo exercises a valid patch and a rejected update.",
    },
    "publishing": {
        "repo": "publishing-pdf",
        "title": "Fixed-layout A4 catalog PDF generation with Typst",
        "tag": ALPHA4,
        "skill": "pdf-product-cards",
        "integration": "typst-publishing",
        "integration_title": "Typst native package and checked catalog PDF integration",
        "summary": (
            "Build and revise a one-page A4 product catalog PDF from two product "
            "records and their approved PNG images. Compose copy edits, image "
            "changes and whole-card swaps through a local JSON CLI and workspace."
        ),
        "workflows": (
            "Update approved copy and its image binding, validate the candidate PDF, then commit and export.",
            "Swap two product cards, check glyph bounds and apply approved shorter copy after an overflow diagnostic.",
        ),
        "runtime_note": "Set up Typst 0.15.1 and the pinned Noto Sans KR font as documented in the package README.",
    },
    "weaving": {
        "repo": "weaving-wif",
        "title": "WIF weaving draft editing, drawdown and float checks",
        "tag": ALPHA6,
        "skill": "wif-weaving",
        "skill_tag": "skills-v0.1.2",
        "integration": "wif-interoperability",
        "integration_title": "Bounded WIF exchange with Weave Generator",
        "summary": (
            "Edit threading and treadling in an existing four-shaft WIF 1.1 draft "
            "while preserving bytes outside the changed assignments. Derive a "
            "drawdown, audit floats on either face, and export the committed draft "
            "from a local JSON CLI."
        ),
        "workflows": (
            "Reassign the shaft for one warp end and update selected picks on the same candidate, then derive, validate and export.",
            "Check finite and repeat-boundary floats under a caller-defined policy before committing a treadling alternative.",
        ),
        "runtime_note": "Use an existing local export directory on a filesystem that supports hard links. Each axis needs a valid default color or a complete explicit per-thread color list. The skills-v0.1.2 guide selects the same weaving 0.1.0a4 archive.",
    },
    "garment": {
        "repo": "garment-patterns",
        "title": "FreeSewing Sandy skirt pattern editing and SVG export",
        "tag": ALPHA3,
        "skill": "freesewing-sandy-pattern",
        "integration": "freesewing-sandy",
        "integration_title": "Direct FreeSewing Sandy regeneration and SVG comparison",
        "summary": (
            "Regenerate a FreeSewing Sandy half-circle skirt pattern from millimetre "
            "measurements. Compose waist, waist-to-floor and seam allowance edits, "
            "check the skirt-to-waistband seam, and export pattern SVG and JSON."
        ),
        "workflows": (
            "Adjust the natural waist and waist-to-floor measurements in one project, validating and committing each change.",
            "Reopen saved state, change the seam allowance between 0 mm and 10 mm, check the geometry and export the revision.",
        ),
        "runtime_note": "The archive requires Node.js 22+. Source tests use pnpm 11.25.0 and Node.js 22.13+.",
    },
    "packaging": {
        "repo": "packaging-labels",
        "title": "SVG label copy editing, PDF export and EAN-13 verification",
        "tag": ALPHA3,
        "skill": "ean13-label-editing",
        "integration": "pymupdf-zxing-label",
        "integration_title": "Independent PyMuPDF and ZXing-C++ PDF readback",
        "summary": (
            "Revise approved wording, position and font size on a single editable "
            "SVG packaging label. Export PDF and verify dieline margins, minimum "
            "text size, and the expected EAN-13 from rendered pixels."
        ),
        "workflows": (
            "Apply approved wording and placement, export a candidate PDF, and confirm the revision after the SVG and PDF checks pass.",
            "Check the approved minimum font size in source text and exported glyphs, then correct the candidate if validation fails.",
        ),
        "runtime_note": "Use Python 3.12 or 3.13 with compatible native PDF and barcode dependencies.",
    },
    "stained-glass": {
        "repo": "stained-glass-design",
        "title": "Stained-glass panel geometry, material area and SVG/DXF export",
        "tag": ALPHA5,
        "skill": "stained-glass-panels",
        "integration": "ezdxf-stained-glass",
        "integration_title": "Native ezdxf entity and material-area readback",
        "summary": (
            "Edit a two-piece rectangular stained-glass panel in millimetres. "
            "Scale the panel, move its full-height vertical seam, reassign an "
            "existing material, and check coverage and material areas before "
            "exporting SVG/DXF designs or deriving a separate SVG cut guide "
            "with an explicit shared-seam gap."
        ),
        "workflows": (
            "Move the seam, inspect material area overages, and reassign an existing material on the candidate before validating and committing.",
            "Export to SVG and DXF, check delivery status, and retry the original export operation to recover a missing or altered file.",
            "Derive an SVG shared-seam cut guide from the committed design, verify the requested gap, and recover its immutable receipt and file.",
        ),
        "runtime_note": "Use Python 3.11 or newer with the geometry and DXF dependencies. The bundled optional skills-v0.1.1 guide selects the same glass 0.1.0a4 archive and describes export-cut-guide.",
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


def readme(platform, config, release, skill_path):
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
        else "python -m pip install .\npython -m unittest discover -s tests -v"
    )
    environment = "an npm consumer project" if is_garment else "an activated virtual environment"
    code_fence = chr(96) * 3
    runtime = config.get("runtime_note", "Use Python 3.11 or newer in a fresh virtual environment.")
    if "export_requirement" in config:
        runtime += " " + config["export_requirement"]
    example = ""
    if "example" in config:
        tests = "python -m pip install . pytest\npython -m pytest -q"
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
    skill_note = f" See the [optional Skill]({skill_path}) for agent guidance." if skill_path else ""
    asset_rows = "\n".join(
        f"| [{asset['filename']}]({asset['url']}) | {chr(96)}{asset['sha256']}{chr(96)} |"
        for asset in platform["release_assets"]
    )
    return f"""# {config['title']}

{config['summary']}

{platform['name']} {platform['version']} is an experimental alpha. This source distribution is maintained from the [Agent Domain Platforms monorepo]({REPOSITORY}) and uses the same package and public release archives.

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

See the [package README]({docs}) for setup and the [domain index](capabilities.json) for machine-readable release information.{skill_note}

## Source and contributions

The checked-in package source, tests and fixtures come from the tagged monorepo release. Contribute changes to the [canonical monorepo]({REPOSITORY}/blob/main/CONTRIBUTING.md) under {source}. The [source manifest](source-manifest.json) records source commits and file digests. To regenerate, use the recorded version of the [generator]({REPOSITORY}/blob/main/tools/build_domain_distributions.py) in a canonical checkout with the referenced tags and run the following from its root. Replace new-output-directory with a path that does not exist.

{code_fence}sh
python tools/build_domain_distributions.py --domain {platform['domain']} --output new-output-directory
{code_fence}

The generated checkout is under {config['repo']} in the output directory. Generation uses local Git objects.

[Apache-2.0 license](LICENSE) · [Package third-party notices]({source}/THIRD_PARTY_NOTICES.md)
""".encode("utf-8")


def materialize(output, platform, config):
    tag = config["tag"]
    skill_tag = config.get("skill_tag", SKILLS_TAG)
    commit = PINS[tag]
    source = platform["source"]
    skill_dir = f"skills/{config['skill']}" if config.get("skill") else None
    skill_path = f"{skill_dir}/SKILL.md" if skill_dir else None
    catalog_tag = catalog_for(tag)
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
    }
    destination = output / config["repo"]
    manifest = {
        "schema_version": "1",
        "canonical_repository": REPOSITORY,
        "package": {"tag": tag, "commit": commit, "path": source},
        "catalog": {"tag": catalog_tag, "commit": PINS[catalog_tag], "path": "capabilities.json"},
        "generator": {"path": "tools/build_domain_distributions.py", "sha256": digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))},
        "files": {},
    }
    files = manifest["files"]
    groups = [(tag, ("LICENSE", ".gitignore", ".gitattributes", source))]
    required = [platform["readme"], platform["capability"], f"{source}/THIRD_PARTY_NOTICES.md"]
    if skill_dir:
        manifest["skill"] = {"tag": skill_tag, "commit": PINS[skill_tag], "path": skill_dir}
        groups.append((skill_tag, (skill_dir,)))
        required.append(skill_path)
    for ref, paths in groups:
        for path, content, executable in tracked_files(PINS[ref], *paths):
            write_file(destination, path, content, executable)
            files[path] = {"source_commit": PINS[ref], "source_path": path, "sha256": digest(content)}
    for expected in required:
        if expected not in files:
            raise ValueError(f"Missing tagged file: {expected}")
    for path, content in (
        ("README.md", readme(platform, config, release, skill_path)),
        ("capabilities.json", json_bytes(index)),
    ):
        write_file(destination, path, content)
        files[path] = {"sha256": digest(content)}
    manifest["files"] = dict(sorted(files.items()))
    write_file(destination, "source-manifest.json", json_bytes(manifest))
    return len(files)


def catalog_for(tag):
    return tag if tag in (ALPHA7, ALPHA8) else CATALOG_TAG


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
        args.output.mkdir(parents=True)
        for domain in dict.fromkeys(args.domain or DOMAINS):
            config = DOMAINS[domain]
            tag = catalog_for(config["tag"])
            if tag not in catalogs:
                catalog = json.loads(git("show", f"{PINS[tag]}:capabilities.json"))
                catalogs[tag] = {item["domain"]: item for item in catalog["platforms"]}
            platforms = catalogs[tag]
            count = materialize(args.output, platforms[domain], config)
            print(f"{config['repo']}: {count} files plus source manifest")
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
