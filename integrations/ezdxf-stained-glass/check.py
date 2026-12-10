"""Move a shared seam and read the accepted DXF with ezdxf."""
import hashlib
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import ezdxf
from ezdxf import units


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_dxf(path):
    drawing = ezdxf.readfile(path)
    require(drawing.units == units.MM, "DXF insertion units must be millimeters")
    require(not drawing.audit().errors, "DXF audit errors")
    expected = {
        "panel": ("SG_PANEL", True, [(0, 0), (100, 0), (100, 60), (0, 60)]),
        "left": ("SG_PIECE_OUTER", True, [(0, 0), (80, 0), (80, 60), (0, 60)]),
        "right": ("SG_PIECE_OUTER", True, [(80, 0), (100, 0), (100, 60), (80, 60)]),
        "shared_seam": ("SG_SEAM", False, [(80, 0), (80, 60)]),
    }
    areas = {}
    seen = set()
    for entity in drawing.modelspace():
        require(entity.dxftype() == "LWPOLYLINE", "Expected only straight polylines")
        tags = entity.get_xdata("SGPROBE")
        metadata = json.loads("".join(tag.value for tag in tags if tag.code == 1000))
        role = metadata["role"]
        key = metadata["piece_id"] if role == "piece_outer" else role
        require(key in expected and key not in seen, f"Unexpected or repeated entity {key}")
        seen.add(key)
        layer, closed, expected_points = expected[key]
        vertices = entity.get_points("xyb")
        require(all(bulge == 0 for _, _, bulge in vertices), f"Curved segment on {key}")
        points = [(x, y) for x, y, _ in vertices]
        require((entity.dxf.layer, entity.closed, points) == (layer, closed, expected_points),
                f"DXF geometry or layer differs for {key}")
        if role == "piece_outer":
            require(metadata["material_id"] == "blue", f"Wrong material for {key}")
            areas[key] = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2)
                                 in zip(points, points[1:] + points[:1]))) / 2
        if role == "shared_seam":
            require((metadata["id"], metadata["left_piece"], metadata["right_piece"])
                    == ("seam-1", "left", "right"), "Incorrect seam identity or incidence")
    require(seen == set(expected), "Missing expected DXF entities")
    return areas


def main(output):
    output.mkdir()
    fixture = Path(__file__).resolve().parents[2] / "packages/stained-glass/examples/two-rectangles.json"

    def call(command, *args):
        response = subprocess.run(["adp-stained-glass", "--store", str(output / "store"),
                                   command, *args], capture_output=True, text=True)
        require(response.returncode == 0, response.stdout + response.stderr)
        payload = json.loads(response.stdout)
        require(payload["ok"], payload)
        return payload["result"]

    base = call("init", "--model", str(fixture), "--operation-id", "init")["revision"]
    moved = call("move-seam", "--base", base, "--seam", "seam-1", "--x", "80",
                 "--operation-id", "move")["candidate"]
    limits = ("--material-max", "amber=4200", "--material-max", "blue=6000")
    failed = call("validate", "--candidate", moved, *limits, "--operation-id", "check-move")
    require(not failed["valid"], "The original material assignment should exceed its area cap")
    candidate = call("reassign-material", "--base", moved, "--piece", "left",
                     "--material", "blue", "--operation-id", "reassign")["candidate"]
    passed = call("validate", "--candidate", candidate, *limits, "--operation-id", "check-final")
    require(passed["valid"], "Final candidate did not pass the same area caps")
    revision = call("commit", "--candidate", candidate, "--validation", passed["validation"],
                    "--operation-id", "commit")["revision"]
    export = call("export", "--ref", revision, "--format", "dxf", "--operation-id", "dxf")
    path = Path(export["path"])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    require(digest == export["sha256"], "DXF differs from its export receipt")
    areas = check_dxf(path)
    return {"status": "pass", "adp_stained_glass": version("agent-domain-stained-glass"),
            "ezdxf": version("ezdxf"), "revision": revision, "validation": passed["validation"],
            "artifact": export["artifact"], "dxf_sha256": digest, "units": "mm", "seam_x_mm": 80,
            "entity_count": 4, "piece_areas_mm2": areas,
            "material_areas_mm2": {"amber": 0, "blue": sum(areas.values())},
            "seam_only_candidate_valid": failed["valid"]}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve()), indent=2))
