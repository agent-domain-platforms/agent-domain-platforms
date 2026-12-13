"""Generate original GDTF, MVR and Patch2PDF-shaped regression inputs."""

import csv
import io
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from make_fixtures import FIXTURES, HEADER, make_scene

PROFILE = "ADP@DemoFixture.gdtf"
CSV_HEADER = ("type", "fid", "cid", "isMultipatch", "stage", "universe",
              "address", "universeAddress", "fixtureName", "fixtureType", "fixtureMode")


def archive(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as output:
        for name, data in entries.items():
            output.writestr(zipfile.ZipInfo(name), data)
    return buffer.getvalue()


def gdtf_xml() -> bytes:
    root = ET.Element("GDTF", DataVersion="1.2")
    fixture = ET.SubElement(root, "FixtureType", Name="DemoFixture", Manufacturer="ADP",
                            FixtureTypeID="bf5dfb87-4cc4-4416-8d26-e54224670401")
    geometries = ET.SubElement(fixture, "Geometries")
    ET.SubElement(geometries, "Geometry", Name="Base")
    modes = ET.SubElement(fixture, "DMXModes")
    for mode_name, offsets in (("Tour8", ("1,2", "8", "None")), ("Tour16", ("1", "15,16"))):
        mode = ET.SubElement(modes, "DMXMode", Name=mode_name, Geometry="Base")
        channels = ET.SubElement(mode, "DMXChannels")
        for attribute, offset in zip(("Dimmer", "Pan", "Tilt"), offsets):
            channel = ET.SubElement(channels, "DMXChannel", Offset=offset, Geometry="Base")
            logical = ET.SubElement(channel, "LogicalChannel", Attribute=attribute)
            ET.SubElement(logical, "ChannelFunction", Name=attribute, Attribute=attribute)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def write_rows(path: Path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def make_files(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    profile = archive({"description.xml": gdtf_xml()})
    scene = ET.fromstring(make_scene())
    modes = ("Tour8", "Tour8", "Tour16")
    for fixture, mode in zip(scene.iter("Fixture"), modes):
        ET.SubElement(fixture, "GDTFSpec").text = PROFILE
        ET.SubElement(fixture, "GDTFMode").text = mode
    ET.indent(scene)
    scene_xml = ET.tostring(scene, encoding="utf-8", xml_declaration=True)
    (directory / PROFILE).write_bytes(profile)
    (directory / "design-with-gdtf.mvr").write_bytes(
        archive({"GeneralSceneDescription.xml": scene_xml, PROFILE: profile})
    )
    ids = ("0101", "102", "103")
    rows = [
        ("Fixture", fid, "-", "false", "Tour", str(universe), f"{address:03}",
         f"{universe}.{address:03}", name, "DemoFixture", mode)
        for fid, name, mode, (universe, address) in zip(
            ids, ("Wash", "Wash", "Profile"), modes, ((1, 1), (1, 30), (2, 1))
        )
    ]
    write_rows(directory / "patch2pdf-ok.csv", CSV_HEADER, rows)
    (directory / "patch2pdf-mapping.json").write_text(
        json.dumps(dict(zip(("101", "102", "103"), FIXTURES)), indent=2) + "\n", encoding="utf-8"
    )
    write_rows(directory / "field-understated.csv", HEADER, [
        ("front-01", FIXTURES[0], "Wash", 1, 1, 4),
        ("front-02", FIXTURES[1], "Wash", 1, 7, 8),
        ("front-03", FIXTURES[2], "Profile", 2, 1, 16),
    ])


if __name__ == "__main__":
    make_files(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
