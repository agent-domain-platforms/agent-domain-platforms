# SPDX-License-Identifier: Apache-2.0
"""Prepare original synthetic inputs in a new directory; requires only stdlib."""

import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


EXAMPLES = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


def write_svg(directory, name, root):
    ET.register_namespace("", SVG[1:-1])
    (directory / name).write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))


def write_json(directory, name, spec):
    (directory / name).write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


def prepare(directory):
    directory.mkdir()
    template = EXAMPLES / "label.svg"
    approval = EXAMPLES / "approval.json"
    spec = json.loads(approval.read_text(encoding="utf-8"))
    spec["barcode"]["quiet_zone"] = {"left_modules": 11, "right_modules": 7}
    spec["copy"][0]["expected"] = "SOAP"

    root = ET.parse(template).getroot()
    write_svg(directory, "quiet-clean.svg", root)
    ET.SubElement(root, SVG + "rect", id="left_mark", x="23", y="71", width="2", height="1", fill="#000000")
    ET.SubElement(root, SVG + "rect", id="right_mark", x="76", y="71", width="1", height="1", fill="#227722")
    write_svg(directory, "quiet-blocked.svg", root)
    write_json(directory, "quiet-approval.json", spec)

    root = ET.parse(template).getroot()
    ET.SubElement(root, SVG + "text", id="sku", x="20", y="57", fill="#111111",
                  attrib={"font-family": "Helvetica", "font-size": "4"}).text = "TEMPLATE"
    write_svg(directory, "sku-template.svg", root)
    spec["barcode"]["template"] = {
        "bars_id": "barcode_bars", "hri_id": "barcode_hri",
        "body_bbox_mm": [27.25, 70, 74.75, 95],
    }
    spec["copy"].append({"id": "sku", "expected": "", "region_mm": [0, 51, 100, 62]})
    for suffix, product, quantity, barcode in (
        ("A", "LEMON REFILL", "100 g", "1234567890135"),
        ("B", "MINT REFILL", "120 g", "1234567890142"),
    ):
        sku = f"REFILL-{suffix}"
        spec["sku"] = {"id": sku, "copy_id": "sku"}
        spec["copy"][0]["expected"] = product
        spec["copy"][1]["expected"] = quantity
        spec["copy"][2]["expected"] = sku
        spec["barcode"]["expected"] = barcode
        write_json(directory, f"approval-{suffix.lower()}.json", spec)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python prepare.py NEW_OUTPUT_DIRECTORY")
    prepare(Path(sys.argv[1]))
