"""Generate original, deterministic MVR and field-table examples."""

import csv
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

FIXTURES = (
    "bf5dfb87-4cc4-4416-8d26-e54224670201",
    "bf5dfb87-4cc4-4416-8d26-e54224670202",
    "bf5dfb87-4cc4-4416-8d26-e54224670203",
)
LAYER = "bf5dfb87-4cc4-4416-8d26-e54224670301"
POSITION = "bf5dfb87-4cc4-4416-8d26-e54224670302"
GROUP = "bf5dfb87-4cc4-4416-8d26-e54224670303"
UNKNOWN = "bf5dfb87-4cc4-4416-8d26-e54224670999"
HEADER = ("field_id", "uuid", "name", "universe", "address", "footprint")


def make_scene() -> bytes:
    root = ET.Element("GeneralSceneDescription", verMajor="1", verMinor="6",
                      provider="ADP Lighting Fixture Generator", providerVersion="1")
    scene = ET.SubElement(root, "Scene")
    aux = ET.SubElement(scene, "AUXData")
    ET.SubElement(aux, "Position", uuid=POSITION, name="Front truss")
    layers = ET.SubElement(scene, "Layers")
    layer = ET.SubElement(layers, "Layer", uuid=LAYER, name="Stage")
    children = ET.SubElement(layer, "ChildList")
    group = ET.SubElement(children, "GroupObject", uuid=GROUP, name="Lighting")
    objects = ET.SubElement(group, "ChildList")
    names = ("Wash", "Wash", "Profile")
    addresses = ("1", "1.25", "513")
    for index, (identity, name, address) in enumerate(zip(FIXTURES, names, addresses), start=1):
        fixture = ET.SubElement(objects, "Fixture", uuid=identity, name=name)
        ET.SubElement(fixture, "Position").text = POSITION
        ET.SubElement(fixture, "FixtureID").text = str(index)
        ET.SubElement(fixture, "FixtureIDNumeric").text = str(index)
        patch = ET.SubElement(fixture, "Addresses")
        ET.SubElement(patch, "Address", {"break": "0"}).text = address
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def make_files(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(directory / "design.mvr", "w") as archive:
        archive.writestr(zipfile.ZipInfo("GeneralSceneDescription.xml"), make_scene())
    good = [
        ("front-01", FIXTURES[0], "Wash", 1, 1, 8),
        ("front-02", "", "Wash", 1, 30, 8),
        ("front-03", FIXTURES[2], "Profile", 2, 1, 16),
    ]
    rejected = [
        ("front-01", FIXTURES[0], "Wash", 1, 1, 8),
        ("front-02", "", "Wash", 1, 5, 8),
        ("duplicate", FIXTURES[2], "Profile", 2, 1, 16),
        ("duplicate", "", "Spare", 2, 20, 8),
        ("unexpected", UNKNOWN, "Spare", 2, 40, 8),
    ]
    for name, rows in (("field-ok.csv", good), ("field-rejected.csv", rejected)):
        with (directory / name).open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)
    mapping = json.dumps({"front-02": FIXTURES[1]}, indent=2) + "\n"
    (directory / "mapping.json").write_bytes(mapping.encode("utf-8"))


if __name__ == "__main__":
    make_files(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
