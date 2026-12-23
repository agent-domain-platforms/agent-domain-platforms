# SPDX-License-Identifier: Apache-2.0
"""Compare the design area check with fixed-placement geometry on synthetic sheets."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


SVG = "{http://www.w3.org/2000/svg}"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_piece_sizes(svg):
    root = ET.fromstring(svg)
    require(root.tag == SVG + "svg" and root.get("data-sg-probe") == "1",
            "Expected the package's ordinary design SVG.")
    require(all(root.get(axis, "").endswith("mm") for axis in ("width", "height")),
            "Expected explicit mm in the SVG.")
    size = tuple(Fraction(root.get(axis).removesuffix("mm")) for axis in ("width", "height"))
    require(size == (70, 30) and tuple(map(Fraction, root.get("viewBox", "").split())) == (0, 0, *size),
            "Expected the fixture's 1:1 mm viewport.")
    paths = root.findall(SVG + "path")
    require(len(paths) == 2, "Expected both fixture contours.")
    pieces = {}
    for path in paths:
        tokens = path.get("d", "").split()
        require(tokens[::2] == ["M", "L", "L", "L", "Z"], "Expected a four-edge closed contour.")
        points = [tuple(map(Fraction, pair.split(","))) for pair in tokens[1::2]]
        xs, ys = zip(*points)
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        require(set(points) == {(x0, y0), (x1, y0), (x1, y1), (x0, y1)}
                and all((a[0] == b[0]) != (a[1] == b[1]) for a, b in zip(points, points[1:] + points[:1])),
                "Expected an axis-aligned rectangular piece.")
        pieces[path.get("data-material-id")] = (x1 - x0, y1 - y0)
    require(pieces == {"amber": (40, 30), "blue": (30, 30)}, "The SVG differs from the example model.")
    return pieces


def fixed_placement(piece, sheet, inset):
    """Center the given orientation once and compare each edge at the requested inset."""
    inset = Fraction(inset)
    spare_per_edge = [(stock - part) / 2 for part, stock in zip(piece, sheet)]
    usable_x, usable_y = (stock - 2 * inset for stock in sheet)
    edge_shortfall = [max(inset - spare, 0) for spare in spare_per_edge]
    return {
        "inset_mm": float(inset),
        "usable_mm": [float(usable_x), float(usable_y)],
        "usable_area_mm2": float(usable_x * usable_y),
        "piece_lower_xy_mm": list(map(float, spare_per_edge)),
        "edge_shortfall_mm": list(map(float, edge_shortfall)),
        "axis_shortfall_mm": [float(2 * deficit) for deficit in edge_shortfall],
        "fits": not any(edge_shortfall),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="fresh project store")
    store = parser.parse_args().store.resolve()
    if store.exists():
        parser.error("choose a fresh project store")

    def call(*args):
        command = [sys.executable, "-m", "adp_stained_glass.cli", "--store", str(store), *args]
        completed = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=30)
        require(completed.returncode == 0, completed.stdout or completed.stderr)
        response = json.loads(completed.stdout)
        require(response["ok"] is True, response)
        return response["result"]

    model = Path(__file__).with_name("stock-clearance-panel.json")
    source_bytes = model.read_bytes()
    original = call("init", "--model", str(model), "--operation-id", "init")["revision"]
    baseline = call("inspect", "--ref", original)
    candidate = call("scale", "--base", original, "--factor", "1", "--operation-id", "keep-design")["candidate"]
    area = call("validate", "--candidate", candidate, "--material-max", "amber=1680",
                "--material-max", "blue=1156", "--operation-id", "gross-area")
    usage = area["metrics"]["material_areas_mm2"]
    require(area["valid"] is True and usage == {"amber": 1200, "blue": 900}
            and area["material_max_mm2"] == {"amber": 1680, "blue": 1156}, "The design area gate differs.")
    export = ("export", "--ref", original, "--format", "svg", "--operation-id", "design-svg")
    receipt = call(*export)
    svg_path = Path(receipt["path"])
    svg = svg_path.read_bytes()
    require(receipt["verified"] is True and sha256(svg).hexdigest() == receipt["sha256"], "The SVG receipt differs.")
    pieces = read_piece_sizes(svg)

    a = [fixed_placement(pieces["amber"], (48, 35), v) for v in ("0", "1", "2.49", "2.5", "2.51")]
    b = [fixed_placement(pieces["amber"], (56, 30), v) for v in ("0", "0.01", "1")]
    blue = fixed_placement(pieces["blue"], (34, 34), "1")
    require([r["fits"] for r in a] == [True, True, True, True, False] and a[-1]["axis_shortfall_mm"] == [0, 0.02]
            and [r["fits"] for r in b] == [True, False, False] and b[-1]["axis_shortfall_mm"] == [0, 2]
            and blue["fits"], "The synthetic clearance boundary differs.")
    require(call(*export) == receipt and svg_path.read_bytes() == svg, "The design export retry changed the artifact.")
    require(call("inspect", "--ref", original) == baseline and source_bytes == model.read_bytes(),
            "The original model or revision changed.")
    print(json.dumps({
        "projected_area": {"valid": area["valid"], "areas_mm2": usage, "caps_mm2": area["material_max_mm2"]},
        "amber_48x35": a, "amber_56x30": b, "blue_34x34_at_1_mm": blue,
        "source_svg": {"path_from_store": svg_path.relative_to(store).as_posix(), "sha256": receipt["sha256"]},
        "head_unchanged": True, "export_retry_identical": True,
    }, indent=2))


if __name__ == "__main__":
    main()
