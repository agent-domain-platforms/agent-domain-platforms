# SPDX-License-Identifier: Apache-2.0
"""Create the 2 mm guide for the synthetic sample using the 0.1.0a4 capability."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="fresh project directory")
    store = parser.parse_args().store
    if store.exists():
        parser.error("choose a fresh project directory")

    def call(*args):
        process = subprocess.run(
            [sys.executable, "-m", "adp_stained_glass.cli", "--store", str(store), *args],
            capture_output=True, text=True, timeout=30, check=True,
        )
        return json.loads(process.stdout)

    fixture = Path(__file__).with_name("two-rectangles.json")
    revision = call("init", "--model", str(fixture), "--operation-id", "init")["result"]["revision"]
    area = call("area", "--ref", revision)["result"]
    request = ("export-cut-guide", "--ref", revision, "--gap-mm", "2", "--operation-id", "guide-2")
    receipt = call(*request)
    guide = receipt["result"]
    assert call(*request) == receipt
    assert call("area", "--ref", revision)["result"] == area
    assert call("status")["result"]["head"] == revision

    svg = ET.parse(guide["path"]).getroot()
    paths = {path.get("id"): path.get("d") for path in svg.findall("{http://www.w3.org/2000/svg}path")}
    assert svg.get("width") == "100mm" and svg.get("height") == "60mm"
    assert paths == {
        "left": "M 0,0 L 59,0 L 59,60 L 0,60 Z",
        "right": "M 61,0 L 100,0 L 100,60 L 61,60 Z",
    }
    assert area["piece_areas_mm2"] == {"left": 3600, "right": 2400}
    assert guide["verification"]["net_area_mm2"] == 5880
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
