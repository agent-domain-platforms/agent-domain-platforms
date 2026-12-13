# SPDX-License-Identifier: Apache-2.0
"""Split, verify, commit and export a synthetic three-strip panel."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="fresh project store")
    store = parser.parse_args().store
    if store.exists():
        parser.error("choose a fresh project store")

    def call(*args):
        cmd = [sys.executable, "-m", "adp_stained_glass.cli", "--store", str(store), *args]
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True)
        return json.loads(completed.stdout)["result"]

    source = Path(__file__).with_name("two-rectangles.json")
    parent = call("init", "--model", str(source), "--operation-id", "init")["revision"]
    edit = ("split-piece", "--base", parent, "--piece", "left", "--x", "25",
            "--left-id", "left-a", "--right-id", "left-b", "--seam-id", "seam-split", "--operation-id", "split")
    candidate = call(*edit)
    assert call(*edit) == candidate
    assert call("status")["head"] == parent
    validation = call("validate", "--candidate", candidate["candidate"], "--operation-id", "validate")
    assert validation["valid"]
    assert validation["metrics"]["gap_area_mm2"] == validation["metrics"]["overlap_area_mm2"] == 0
    revision = call("commit", "--candidate", candidate["candidate"], "--validation", validation["validation"],
                    "--operation-id", "commit")["revision"]
    area = call("area", "--ref", revision)
    assert area["piece_areas_mm2"] == {"left-a": 1500, "left-b": 2100, "right": 2400}
    assert area["material_areas_mm2"] == {"amber": 3600, "blue": 2400}
    artifact = call("export", "--ref", revision, "--format", "svg", "--operation-id", "svg")
    assert artifact["verified"]
    print(json.dumps({"candidate": candidate, "area": area, "svg": artifact}, indent=2))


if __name__ == "__main__":
    main()
