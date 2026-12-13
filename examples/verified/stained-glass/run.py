# SPDX-License-Identifier: Apache-2.0
"""Run and independently check a synthetic stained-glass split."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET


SVG = "{http://www.w3.org/2000/svg}"
PANEL = (0, 0, 100, 60)
BEFORE_PIECES = {"left": 3600, "right": 2400}
AFTER_PIECES = {
    "left-a": ("amber", (0, 0, 25, 60)),
    "left-b": ("amber", (25, 0, 60, 60)),
    "right": ("blue", (60, 0, 100, 60)),
}
MATERIAL_AREAS = {"amber": 3600, "blue": 2400}
SEAMS = {
    "seam-1": {"id": "seam-1", "left_piece": "left-b", "right_piece": "right", "points_mm": [[60, 0], [60, 60]]},
    "seam-split": {"id": "seam-split", "left_piece": "left-a", "right_piece": "left-b", "points_mm": [[25, 0], [25, 60]]},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(token):
    value = Decimal(token)
    require(value.is_finite(), "output contains a non-finite coordinate")
    return value


def rectangle(points):
    require(len(points) == 4, "rectangular contour needs four vertices")
    xs, ys = zip(*points)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    require(x0 < x1 and y0 < y1 and set(points) == {(x0, y0), (x0, y1), (x1, y0), (x1, y1)},
            "contour does not bound a positive rectangle")
    require(all((a[0] == b[0]) != (a[1] == b[1]) for a, b in zip(points, points[1:] + points[:1])),
            "contour edges are crossed or non-rectangular")
    return x0, y0, x1, y1


def piece_areas(pieces):
    require(pieces == AFTER_PIECES, "exported piece coordinates or materials differ from the task")
    return {piece: int((x1 - x0) * (y1 - y0)) for piece, (_, (x0, y0, x1, y1)) in pieces.items()}


def read_svg(path):
    root = ET.parse(path).getroot()
    require(root.tag == SVG + "svg", "expected an SVG document")
    for attr, expected in (("width", 100), ("height", 60)):
        value = root.get(attr, "")
        require(value.endswith("mm") and number(value[:-2]) == expected, "SVG physical dimensions differ")
    require(tuple(map(number, root.get("viewBox", "").split())) == PANEL, "SVG viewBox has the wrong scale")
    require(all(node.tag in {SVG + "desc", SVG + "metadata", SVG + "path"} and len(node) == 0 for node in root),
            "unexpected SVG drawing element")
    require(not any("transform" in node.attrib for node in root.iter()), "unexpected SVG transform")
    pieces = {}
    for node in root.findall(SVG + "path"):
        tokens = node.get("d", "").split()
        require(len(tokens) == 9 and tokens[::2] == ["M", "L", "L", "L", "Z"],
                "SVG contour must use a closed four-vertex path")
        points = [tuple(map(number, token.split(","))) for token in tokens[1::2]]
        require(all(len(point) == 2 for point in points), "SVG coordinate must have two dimensions")
        piece = node.get("id")
        require(piece not in pieces, "duplicate SVG piece")
        pieces[piece] = (node.get("data-material-id"), rectangle(points))
    metadata = root.findall(SVG + "metadata")
    require(len(metadata) == 1, "expected one SVG metadata element")
    seams = json.loads(metadata[0].text)["shared_seams"]
    require(len(seams) == len(SEAMS) and {s["id"]: s for s in seams} == SEAMS, "SVG seam identities differ")
    return piece_areas(pieces)


def section(pairs, name):
    starts = [i + 2 for i in range(len(pairs) - 1)
              if pairs[i:i + 2] == [(0, "SECTION"), (2, name)]]
    require(len(starts) == 1, f"expected one DXF {name} section")
    end = pairs.index((0, "ENDSEC"), starts[0])
    return pairs[starts[0]:end]


def value(row, code, default=None):
    matches = [text for key, text in row if key == code]
    require(len(matches) <= 1, f"duplicate DXF group {code}")
    return matches[0] if matches else default


def read_dxf(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    require(len(lines) % 2 == 0, "DXF must have paired group codes and values")
    pairs = [(int(code), text.strip()) for code, text in zip(lines[::2], lines[1::2])]
    header = section(pairs, "HEADER")
    unit = header.index((9, "$INSUNITS"))
    require(header[unit + 1] == (70, "4"), "DXF does not declare millimeters")
    geometry = section(pairs, "ENTITIES")
    starts = [i for i, (code, _) in enumerate(geometry) if code == 0]
    require(geometry and starts and starts[0] == 0, "missing DXF entities")
    panels, pieces, seams = [], {}, {}
    for start, end in zip(starts, starts[1:] + [len(geometry)]):
        require(geometry[start] == (0, "LWPOLYLINE"), "unexpected DXF entity")
        row = geometry[start + 1:end]
        require(all(number(text) == 0 for code, text in row if code in (38, 40, 41, 42, 43)),
                "DXF has a nonzero elevation, width or bulge")
        require(tuple(number(value(row, code, default)) for code, default in ((210, "0"), (220, "0"), (230, "1"))) ==
                (0, 0, 1), "unexpected DXF extrusion")
        points = []
        for index, (code, text) in enumerate(row):
            if code == 10:
                require(index + 1 < len(row) and row[index + 1][0] == 20, "unpaired DXF point")
                points.append((number(text), number(row[index + 1][1])))
        require(len(points) == int(value(row, 90)) == sum(code == 20 for code, _ in row), "DXF vertex count differs")
        closed = bool(int(value(row, 70, "0")) & 1)
        start_data = row.index((1001, "SGPROBE"))
        data = json.loads("".join(text for code, text in row[start_data + 1:] if code == 1000))
        layer = value(row, 8)
        if layer == "SG_PANEL":
            require(closed and data["role"] == "panel", "expected a closed DXF panel")
            panels.append(rectangle(points))
        elif layer == "SG_PIECE_OUTER":
            piece = data["piece_id"]
            require(closed and data["role"] == "piece_outer" and piece not in pieces,
                    "expected one closed DXF contour per piece")
            pieces[piece] = (data["material_id"], rectangle(points))
        elif layer == "SG_SEAM":
            seam = data["id"]
            require(not closed and data["role"] == "shared_seam" and seam not in seams, "unexpected DXF seam")
            seams[seam] = {key: data[key] for key in ("id", "left_piece", "right_piece")}
            seams[seam]["points_mm"] = [list(point) for point in points]
        else:
            raise ValueError("unexpected DXF layer")
    require(panels == [PANEL], "DXF panel dimensions differ")
    require(seams == SEAMS, "DXF seam coordinates or incidences differ")
    return piece_areas(pieces)


def run(package, out, cli):
    require(all(path.is_absolute() for path in (package, out, cli)), "--package, --out and --cli must be absolute paths")
    require(not out.exists() and not out.is_symlink(), "--out must be a new directory")
    require(not out.resolve().is_relative_to(package.resolve()), "--out must be outside the package")
    source = package / "examples" / "two-rectangles.json"
    require(source.is_file() and cli.is_file(), "expected the package fixture and installed executable")
    version = tomllib.loads((package / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    original = json.loads(source.read_bytes())
    out.mkdir()
    out = out.resolve()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "TMP": str(out), "TEMP": str(out), "TMPDIR": str(out)}

    def invoke(command, *args, stateful=True):
        prefix = ("--store", str(out / "store")) if stateful else ()
        process = subprocess.run(
            [str(cli), *prefix, command, *args], cwd=out, env=env, shell=False,
            capture_output=True, encoding="utf-8", timeout=45,
        )
        payload = json.loads(process.stdout)
        require(process.returncode == 0, f"{command} failed ({payload.get('error', {}).get('code', 'unknown')})")
        if not stateful:
            return payload
        require(payload["ok"] is True, f"{command} reported failure")
        return payload["result"]

    installed = invoke("--version", stateful=False)
    require(installed == {"name": "agent-domain-stained-glass", "version": version}, "CLI and package versions differ")
    parent = invoke("init", "--model", str(source), "--operation-id", "init")["revision"]
    before = invoke("area", "--ref", parent)
    require(before["piece_areas_mm2"] == BEFORE_PIECES and before["material_areas_mm2"] == MATERIAL_AREAS,
            "synthetic source areas differ")
    split = invoke("split-piece", "--base", parent, "--piece", "left", "--x", "25", "--left-id", "left-a",
                   "--right-id", "left-b", "--seam-id", "seam-split", "--operation-id", "split")
    lineage = split["operation"]
    require(lineage["source_piece"] == "left" and lineage["child_pieces"] == ["left-a", "left-b"]
            and lineage["material_id"] == "amber", "split lineage differs")
    check = invoke("validate", "--candidate", split["candidate"], "--operation-id", "validate")
    require(check["valid"] is True and check["metrics"]["gap_area_mm2"] == check["metrics"]["overlap_area_mm2"] == 0,
            "candidate validation did not certify zero gap and overlap")
    committed = invoke("commit", "--candidate", split["candidate"], "--validation", check["validation"],
                       "--operation-id", "commit")
    revision = committed["revision"]
    require(committed["previous_revision"] == parent and invoke("inspect", "--ref", parent)["model"] == original,
            "previous revision was not preserved")
    after = invoke("area", "--ref", revision)
    expected = piece_areas(AFTER_PIECES)
    require(after["piece_areas_mm2"] == expected and after["material_areas_mm2"] == before["material_areas_mm2"],
            "committed model areas differ")
    artifacts = []
    for extension, read in (("svg", read_svg), ("dxf", read_dxf)):
        receipt = invoke("export", "--ref", revision, "--format", extension, "--operation-id", f"export-{extension}")
        artifact = Path(receipt["path"]).resolve()
        require(artifact.is_relative_to(out) and artifact.is_file(), "export path is outside the trial")
        data = artifact.read_bytes()
        require(receipt["verified"] is True and sha256(data).hexdigest() == receipt["sha256"], "export receipt mismatch")
        require(read(artifact) == after["piece_areas_mm2"], f"{extension} area does not match the committed model")
        filename = f"panel.{extension}"
        with (out / filename).open("xb") as output:
            output.write(data)
        artifacts.append(filename)

    def area_summary(report):
        areas = report["piece_areas_mm2"]
        return {"piece_count": len(areas), "piece_areas_mm2": areas,
                "panel_area_mm2": sum(areas.values()), "material_areas_mm2": report["material_areas_mm2"]}

    return {"domain": "stained-glass", "version": version, "ok": True,
            "before": area_summary(before), "after": area_summary(after),
            "checks": {"previous_revision_preserved": True, "piece_lineage": True, "zero_gap_and_overlap": True,
                       "material_areas_preserved": True, "svg_geometry_and_units": True, "dxf_geometry_and_units": True,
                       "export_digests": True},
            "artifacts": artifacts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "out", "cli"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(args.package, args.out, args.cli)
    except (ArithmeticError, OSError, ValueError, KeyError, TypeError, IndexError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        print(f"stained-glass workflow failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
