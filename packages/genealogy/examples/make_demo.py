"""Create a private test tree using fictional names and generated one-pixel PNGs."""

import argparse
import shutil
import struct
import zlib
from pathlib import Path

GEDCOM = """0 HEAD
1 GEDC
2 VERS 7.0
0 @I1@ INDI
1 NAME Nari /Example/
1 OBJE @A@
1 BIRT
2 DATE 1 JAN 1900
2 OBJE @B@
0 @I2@ INDI
1 NAME Min /Example/
1 EVEN
2 TYPE Local festival
2 OBJE @A@
1 OBJE @C@
1 OBJE @D@
0 @A@ OBJE
1 FILE media/east/photo.png
2 FORM image/png
0 @B@ OBJE
1 FILE media/west/photo.png
2 FORM image/png
0 @C@ OBJE
1 FILE media/healthy.png
2 FORM image/png
0 @D@ OBJE
1 FILE media/missing.png
2 FORM image/png
0 TRLR
"""


def png(color):
    def chunk(tag, payload):
        return (
            struct.pack(">I", len(payload)) + tag + payload
            + struct.pack(">I", zlib.crc32(tag + payload))
        )
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes((0, *color))))
        + chunk(b"IEND", b"")
    )


def create(root):
    root.mkdir()
    before = root / "before"
    before.mkdir()
    for name, color in {
        "east/photo.png": (20, 90, 230),
        "west/photo.png": (210, 125, 20),
        "healthy.png": (40, 180, 80),
        "missing.png": (150, 20, 210),
    }.items():
        path = before / "media" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(png(color))
    (before / "family.ged").write_bytes(GEDCOM.replace("\n", "\r\n").encode("utf-8-sig"))
    after = root / "after"
    shutil.copytree(before, after)
    east, west = after / "media/east/photo.png", after / "media/west/photo.png"
    first, second = east.read_bytes(), west.read_bytes()
    east.write_bytes(second)
    west.write_bytes(first)
    (after / "media/missing.png").unlink()
    return before, after


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the generated inputs")
    create(parser.parse_args().output)
