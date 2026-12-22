"""Derive a mixed-evidence overlap fixture from the bundled synthetic files."""

import argparse
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

EXAMPLES = Path(__file__).resolve().parent


def generate(out: Path):
    out.mkdir()
    scene = "GeneralSceneDescription.xml"
    with ZipFile(EXAMPLES / "design-with-gdtf.mvr") as source:
        tree = ElementTree.fromstring(source.read(scene))
        mode, = [node for node in tree.iter("GDTFMode") if node.text == "Tour16"]
        mode.text = "UnlistedMode"
        with ZipFile(out / "design.mvr", "w") as target:
            for name in source.namelist():
                content = ElementTree.tostring(tree, encoding="utf-8") if name == scene else source.read(name)
                target.writestr(name, content)
    original = (EXAMPLES / "field-understated.csv").read_bytes()
    patched = original.replace(b"Wash,1,7,8", b"Wash,1,3,8", 1)
    if patched == original:
        raise RuntimeError("Bundled patch positions changed")
    (out / "field.csv").write_bytes(patched)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    generate(parser.parse_args().out)
