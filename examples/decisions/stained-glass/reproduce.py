# SPDX-License-Identifier: Apache-2.0
"""Reproduce and read back the Alpha 9 synthetic material recovery."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from adp_stained_glass.verify_outputs import verify_dxf, verify_svg
import ezdxf


VERSION = "0.1.0a5"
LIMITS = {"amber": 4200, "blue": 6000}
AREAS = {"left": 4800, "right": 1200}
MATERIALS = {"left": "blue", "right": "blue"}
SEAM = {"id": "seam-1", "left_piece": "left", "right_piece": "right", "points_mm": [[80, 0], [80, 60]]}
SVG = "{http://www.w3.org/2000/svg}"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def report_svg(path):
    root = ET.parse(path).getroot()
    pieces = root.findall(SVG + "path")
    metadata = json.loads(root.findtext(SVG + "metadata"))
    observed = {node.get("id"): node.get("data-material-id") for node in pieces}
    require(len(pieces) == len(MATERIALS) and observed == MATERIALS, "SVG piece attributes differ")
    require(metadata["shared_seams"] == [SEAM], "SVG shared seam metadata differs")
    return {"piece_material_ids": observed, "shared_seam_metadata": metadata["shared_seams"]}


def report_dxf(path):
    drawing = ezdxf.readfile(path)
    pieces, seams, piece_count = {}, [], 0
    for entity in drawing.modelspace().query("LWPOLYLINE"):
        data = json.loads("".join(tag.value for tag in entity.get_xdata("SGPROBE") if tag.code == 1000))
        if entity.dxf.layer == "SG_PIECE_OUTER":
            require(data["role"] == "piece_outer" and entity.closed, "DXF piece is not a closed outer contour")
            piece_count += 1
            pieces[data["piece_id"]] = data["material_id"]
        elif entity.dxf.layer == "SG_SEAM":
            require(data["role"] == "shared_seam" and not entity.closed, "DXF seam must be an open polyline")
            seams.append({key: data[key] for key in ("id", "left_piece", "right_piece")}
                         | {"points_mm": [list(map(float, p)) for p in entity.get_points("xy")]})
    require(piece_count == len(MATERIALS) and pieces == MATERIALS and seams == [SEAM], "DXF identities differ")
    return {"piece_material_ids": pieces, "shared_seam_entities": seams, "insunits": drawing.units}


def run(cli, fixture, out):
    require(cli.is_file(), "use an installed CLI from the matching Alpha 9 environment")
    fixture = fixture.resolve()
    original_bytes = fixture.read_bytes()
    source = json.loads(original_bytes)
    require(source["units"] == "mm" and source["panel_size"] == [100, 60]
            and source["shared_seams"] == [{**SEAM, "points_mm": [[60, 0], [60, 60]]}],
            "use the tagged two-rectangles.json fixture")
    expected = deepcopy(source)
    expected["shared_seams"] = [SEAM]
    expected_bounds = {"left": (0, 80), "right": (80, 100)}
    for piece in expected["pieces"]:
        x0, x1 = expected_bounds[piece["id"]]
        piece["outer"] = [[x0, 0], [x1, 0], [x1, 60], [x0, 60]]
        piece["material_id"] = MATERIALS[piece["id"]]
    out.mkdir()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "TMP": str(out), "TEMP": str(out)}
    calls = []

    def invoke(command, *args, refusal=None):
        flags = [] if command == "--version" else ["--store", str(out / "store")]
        argv = [str(cli), *flags, command, *args]
        result = subprocess.run(argv, cwd=out, env=env, shell=False, capture_output=True, encoding="utf-8", timeout=45)
        payload = json.loads(result.stdout)
        calls.append({"argv": argv, "exit_code": result.returncode, "response": payload, "stderr": result.stderr})
        if refusal:
            require(result.returncode == 1 and payload["ok"] is False and payload["error"]["code"] == refusal,
                    f"expected {refusal} from {command}")
            return payload["error"]
        require(result.returncode == 0, f"{command} failed")
        if command == "--version":
            return payload
        require(payload["ok"] is True, f"{command} reported failure")
        return payload["result"]

    require(invoke("--version") == {"name": "agent-domain-stained-glass", "version": VERSION}, "CLI version differs")
    parent = invoke("init", "--model", str(fixture), "--operation-id", "init")["revision"]
    initial = invoke("area", "--ref", parent)
    require(initial["piece_areas_mm2"] == {"left": 3600, "right": 2400}, "baseline areas differ")
    moved = invoke("move-seam", "--base", parent, "--seam", "seam-1", "--x", "80", "--operation-id", "move")
    caps = ("--material-max", "amber=4200", "--material-max", "blue=6000")
    failed = invoke("validate", "--candidate", moved["candidate"], *caps, "--operation-id", "verify-move")
    require(failed["valid"] is False and failed["material_max_mm2"] == LIMITS, "expected the seam-only attempt to fail")
    require(failed["violations"] == [
        {"code": "MATERIAL_AREA_LIMIT", "material_id": "amber", "maximum_mm2": 4200, "area_mm2": 4800}
    ], "unexpected material violation")
    invoke("commit", "--candidate", moved["candidate"], "--validation", failed["validation"],
           "--operation-id", "decline-invalid", refusal="VALIDATION_FAILED")
    require(invoke("status")["head"] == parent, "failed candidate changed the current revision")
    observed_candidate = invoke("inspect", "--ref", moved["candidate"])
    require("blue" in observed_candidate["objects"]["material_ids"], "blue is not a registered material")
    repaired = invoke("reassign-material", "--base", moved["candidate"], "--piece", "left", "--material", "blue",
                      "--operation-id", "reassign")
    require(repaired["source_candidate"] == moved["candidate"] and repaired["base_revision"] == parent,
            "reassignment did not retain the candidate lineage")
    require(invoke("inspect", "--ref", repaired["candidate"])["model"] == expected, "repair changed geometry or identity")
    invoke("commit", "--candidate", repaired["candidate"], "--validation", failed["validation"],
           "--operation-id", "decline-mismatch", refusal="VALIDATION_MISMATCH")
    accepted = invoke("validate", "--candidate", repaired["candidate"], *caps, "--operation-id", "verify-repair")
    require(accepted["valid"] is True and accepted["material_max_mm2"] == LIMITS and not accepted["violations"],
            "repair did not pass the original limits")
    require(invoke("status")["head"] == parent, "validation changed the current revision")
    revision = invoke("commit", "--candidate", repaired["candidate"], "--validation", accepted["validation"],
                      "--operation-id", "commit-repair")["revision"]
    require(invoke("inspect", "--ref", revision)["model"] == expected, "committed model differs")
    require(invoke("inspect", "--ref", parent)["model"] == source, "parent revision differs")
    area = invoke("area", "--ref", revision)
    require(area["piece_areas_mm2"] == AREAS and area["material_areas_mm2"] == {"amber": 0, "blue": 6000},
            "committed areas differ")
    artifacts, scans = {}, {}
    for ext, check, labels in (("svg", verify_svg, report_svg), ("dxf", verify_dxf, report_dxf)):
        receipt = invoke("export", "--ref", revision, "--format", ext, "--operation-id", f"export-{ext}")
        path = Path(receipt["path"]).resolve()
        require(path.is_relative_to(out), "artifact escaped its output directory")
        data = path.read_bytes()
        digest = sha256(data).hexdigest()
        require(receipt["verified"] is True and receipt["sha256"] == digest, "export digest differs")
        checked = check(path, expected)
        require(checked["ok"], f"{ext} independent readback failed: {checked['errors']}")
        require(checked["metrics"]["piece_areas_mm2"] == AREAS
                and checked["metrics"]["material_areas_mm2"] == {"blue": 6000},
                f"{ext} did not measure the assigned material areas")
        with (out / f"panel.{ext}").open("xb") as file:
            file.write(data)
        artifacts[ext] = {"path": f"panel.{ext}", "sha256": digest, "reader": checked["metrics"]["reader"]}
        scans[ext] = labels(path) | {"piece_areas_mm2": checked["metrics"]["piece_areas_mm2"],
                                    "assigned_material_areas_mm2": checked["metrics"]["material_areas_mm2"]}
    require(fixture.read_bytes() == original_bytes, "input fixture changed")
    public = {"domain": "stained-glass", "release": "v0.1.0-alpha.9", "package_version": VERSION,
              "synthetic": True, "panel_mm": [100, 60], "seam_before_x_mm": 60, "seam_after_x_mm": 80,
              "limits_mm2": LIMITS, "seam_only": {"valid": False, "violation": failed["violations"][0]},
              "repair": {"piece_id": "left", "from_material": "amber", "to_material": "blue",
                         "used_rejected_candidate_as_base": True, "valid": True},
              "piece_areas_mm2": AREAS, "registered_material_areas_mm2": area["material_areas_mm2"],
              "outputs": scans, "artifacts": artifacts,
              "checks": {"invalid_commit_refused": True, "other_candidate_validation_refused": True,
                         "parent_and_fixture_preserved": True}}
    evidence = {"commands": calls, "fixture_sha256": sha256(original_bytes).hexdigest(), "public_result": public}
    return public, evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cli", type=Path, default=Path(sys.executable).with_name(
        "adp-stained-glass.exe" if os.name == "nt" else "adp-stained-glass"))
    parser.add_argument("--record-commands", action="store_true", help="save a private record with local paths in the trial directory")
    args = parser.parse_args()
    out = args.out.resolve()
    public, private = run(args.cli.resolve(), args.fixture, out)
    if args.record_commands:
        (out / "commands.json").write_text(json.dumps(private, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(public, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
