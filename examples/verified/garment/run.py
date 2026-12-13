# SPDX-License-Identifier: Apache-2.0
"""Run and independently measure the supported synthetic Sandy height edit."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.etree import ElementTree

SVG = "{http://www.w3.org/2000/svg}"
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def near(actual, expected, tolerance, label):
    require(abs(actual - expected) <= tolerance,
            f"{label}: expected {expected} mm, observed {actual} mm")


def run_cli(node, cli, workdir, command, **flags):
    args = [node, str(cli), command]
    for key, value in flags.items():
        args.extend(("--" + key.replace("_", "-"), str(value)))
    env = {**os.environ, "TEMP": str(workdir), "TMP": str(workdir), "TMPDIR": str(workdir),
           "NODE_DISABLE_COMPILE_CACHE": "1"}
    result = subprocess.run(args, cwd=workdir, env=env, shell=False, capture_output=True,
                            encoding="utf-8", timeout=45, check=False)
    if result.returncode:
        raise ValueError(f"{command} failed with exit code {result.returncode}")
    envelope = json.loads(result.stdout)
    require(envelope.get("ok") is True and envelope.get("command") == command,
            f"{command} did not return a successful CLI response")
    return envelope["result"]


def endpoints(path, topology):
    """Read the absolute SVG path subset used by the two reference outlines."""
    tokens = re.findall(f"{NUMBER}|[A-Za-z]", path)
    leftover = re.sub(f"{NUMBER}|[A-Za-z]|[\\s,]", "", path)
    require(not leftover, "Unexpected SVG path syntax")
    operations = []
    for command in topology:
        token, *tokens = tokens
        require(token == command or command == "Z" and token == "z",
                "Unexpected SVG reference outline topology")
        count = {"M": 2, "L": 2, "C": 6, "Z": 0}[command]
        coordinates = list(map(float, tokens[:count]))
        require(len(coordinates) == count and all(map(math.isfinite, coordinates)),
                "Invalid SVG path coordinate")
        operations.append(tuple(zip(coordinates[::2], coordinates[1::2])))
        tokens = tokens[count:]
    require(not tokens, "Extra SVG path operations")
    return operations


def cubic_length(start, control_a, control_b, end):
    def speed(t):
        u = 1 - t
        return math.hypot(*(3*u*u*(a-s) + 6*u*t*(b-a) + 3*t*t*(e-b)
                            for s, a, b, e in zip(start, control_a, control_b, end)))

    steps = 256
    return (speed(0) + speed(1) +
            sum((4 if i % 2 else 2) * speed(i / steps) for i in range(1, steps))) / (3 * steps)


def svg_geometry(file, overlap):
    root = ElementTree.parse(file).getroot()
    require(root.tag == SVG + "svg", "Expected an SVG root")
    _, _, width, height = map(float, root.attrib["viewBox"].split())
    for name, span in (("width", width), ("height", height)):
        value = root.attrib[name]
        require(value.endswith("mm") and span > 0, "Expected a positive SVG scale in mm")
        near(float(value[:-2]), span, 1e-6, f"SVG {name} scale")
    parents = {child: parent for parent in root.iter() for child in parent}

    def reference_path(part, topology):
        groups = [node for node in root.iter(SVG + "g")
                  if node.get("id", "").endswith(f"-part-sandy.{part}")]
        require(len(groups) == 1, f"Expected exactly one SVG {part} group")
        paths = [node for node in groups[0].findall(SVG + "path") if node.get("class") == "fabric"]
        require(len(paths) == 1, f"Expected exactly one SVG {part} stitching outline")
        node = paths[0]
        while node is not None:
            transform = node.get("transform")
            require(transform is None or re.fullmatch(rf"translate\({NUMBER},\s*{NUMBER}\)", transform),
                    "Expected translation-only SVG placement")
            node = parents.get(node)
        return endpoints(paths[0].attrib["d"], topology)

    skirt = reference_path("skirt", "MCCLCCLZ")
    band = reference_path("waistband", "MLLLLZ")
    radial = math.dist(skirt[2][-1], skirt[3][-1])
    near(math.dist(skirt[5][-1], skirt[6][-1]), radial, 0.02, "SVG second radial edge")
    height = math.dist(band[0][-1], band[1][-1]) / 2
    return {
        "waistband_height_mm": height,
        "skirt_radial_mm": radial,
        "nominal_length_mm": radial + height,
        "waistband_attachment_mm": math.dist(band[1][-1], band[2][-1]) - overlap,
        "skirt_waist_stitch_mm": 2 * (cubic_length(skirt[3][-1], *skirt[4]) +
                                    cubic_length(skirt[4][-1], *skirt[5])),
    }


def read_bundle(folder, revision, expected, overlap_ratio):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    for key in ("revision_id", "artifact_id", "validation_id", "settings"):
        require(manifest[key] == revision[key], f"Export manifest has a different {key}")
    files = ("pattern.json", "pattern.svg")
    require(set(manifest["files"]) == set(files), "Unexpected export manifest payloads")
    for name in files:
        digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        require(digest == manifest["files"][name], f"Export hash differs for {name}")

    parts = json.loads((folder / "pattern.json").read_text(encoding="utf-8"))["parts"]
    skirt = parts["sandy.skirt"]["points"]
    band = parts["sandy.waistband"]["points"]

    def coords(points, name):
        return points[name]["x"], points[name]["y"]

    def distance(points, name, other):
        return math.dist(coords(points, name), coords(points, other))

    height = distance(band, "bottomLeft", "topLeft") / 2
    radial = distance(skirt, "ex2", "in2")
    near(distance(skirt, "ex2Flipped", "in2Flipped"), radial, 1e-6, "JSON second radial edge")
    attachment = distance(band, "bottomLeft", "buttonNotch")
    overlap = distance(band, "buttonNotch", "bottomRight")
    near(overlap, expected["waistband_attachment_mm"] * overlap_ratio, 1e-6, "JSON waistband overlap")
    dimensions = {"waistband_height_mm": height, "skirt_radial_mm": radial,
                  "nominal_length_mm": radial + height, "waistband_attachment_mm": attachment}
    svg = svg_geometry(folder / "pattern.svg", overlap)
    for key, value in expected.items():
        near(dimensions[key], value, 1e-6, f"JSON {key}")
        near(svg[key], value, 0.02, f"SVG {key}")
    near(svg["skirt_waist_stitch_mm"], attachment, 0.05, "SVG unfolded waist stitching")
    return {**{key: round(value, 6) for key, value in dimensions.items()},
            "svg": {key: round(value, 6) for key, value in svg.items()}}


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("an absolute path is required")
    return path


def workflow(package, out, cli):
    fixture = package / "examples" / "sandy.json"
    metadata = json.loads((package / "package.json").read_text(encoding="utf-8"))
    settings = json.loads(fixture.read_text(encoding="utf-8"))
    require(metadata["name"] == "agent-domain-garment", "Unexpected package name")
    require(settings["profile"] == "sandy-straight-v1" and settings["unit"] == "mm" and
            settings["measurements"]["waist"] == 760 and
            settings["measurements"]["waistToFloor"] == 1030 and
            "waistband_finished_height_mm" not in settings, "Unexpected Sandy example settings")
    require(cli.is_file() and cli.name == "adp-garment.mjs", "Expected the installed adp-garment.mjs")
    node = shutil.which("node")
    require(node is not None, "Node.js was not found on PATH")
    node = str(Path(node).resolve())
    out.mkdir()
    state = out / "project.json"

    def call(command, operation, **flags):
        return run_cli(node, cli, out, command, state=state, operation_id=operation, **flags)

    version = run_cli(node, cli, out, "version")["version"]
    require(version == metadata["version"], "Installed CLI and package version differ")
    base = call("init", "init", input=fixture)
    require(base["settings"] == settings, "Initialization changed the example settings")
    call("export", "export-before", revision=base["revision_id"], out=out / "before")

    edit = call("edit", "edit-height", base=base["revision_id"],
                field="waistband_finished_height_mm", value=50)
    candidate = edit["candidate_id"]
    draft = call("regenerate", "draft", candidate=candidate)
    checked = call("validate", "validate", candidate=candidate, artifact=draft["artifact_id"])
    require(checked["passed"] is True and checked["artifact_id"] == draft["artifact_id"],
            "CLI did not validate the regenerated artifact")
    final = call("commit", "commit", candidate=candidate, validation=checked["validation_id"])
    require(final["parent_revision"] == base["revision_id"] and
            final["settings"] == {**settings, "waistband_finished_height_mm": 50},
            "Committed revision changed settings beyond the requested height")
    call("export", "export-after", revision=final["revision_id"], out=out / "after")

    common = {"nominal_length_mm": 515, "waistband_attachment_mm": 760}
    overlap_ratio = settings["waistband_overlap_ratio"]
    before = read_bundle(out / "before", base, {**common, "waistband_height_mm": 40,
                         "skirt_radial_mm": 475}, overlap_ratio)
    after = read_bundle(out / "after", final, {**common, "waistband_height_mm": 50,
                        "skirt_radial_mm": 465}, overlap_ratio)
    return {
        "domain": "garment", "version": version, "ok": True, "before": before, "after": after,
        "checks": {"cli_validation_passed": True, "bound_export_hashes_verified": True,
                   "only_waistband_height_setting_changed": True,
                   "json_and_svg_geometry_verified": True, "total_and_waist_attachment_preserved": True},
        "artifacts": [f"{phase}/{name}" for phase in ("before", "after")
                      for name in ("pattern.svg", "pattern.json", "manifest.json")],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=absolute_path)
    parser.add_argument("--out", required=True, type=absolute_path, help="New directory with an existing parent")
    parser.add_argument("--cli", required=True, type=absolute_path)
    options = parser.parse_args()
    try:
        report = workflow(options.package, options.out, options.cli)
    except FileExistsError:
        print("Garment workflow requires a new output directory.", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, IndexError, TypeError, ElementTree.ParseError,
            subprocess.SubprocessError) as error:
        print(f"Garment workflow failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, allow_nan=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
