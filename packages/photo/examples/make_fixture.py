"""Generate an original offline example in a new directory."""

import argparse
from base64 import b64decode
import csv
from pathlib import Path


JPEG = b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
    "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIy"
    "MjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAEAAQDASIA"
    "AhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAT/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEB"
    "AQAAAAAAAAAAAAAAAAAABAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCgBDFf"
    "/9k="
)

ASSETS = (
    ("cam-a", "keep", "IMG_0003", ("IMG_0003", "KEEP-renamed")),
    ("cam-a", "old-a", "IMG_0001", ("IMG_0001",)),
    ("cam-b", "old-b", "IMG_0001", ("IMG_0001",)),
    ("cam-a", "new-a", "IMG_0002", ("IMG_0002",)),
    ("cam-b", "new-b", "IMG_0002", ("IMG_0002",)),
    ("cam-a", "possible-a", "IMG_0004", ("choice-unknown",)),
    ("cam-a", "possible-b", "IMG_0005", ("choice-unknown",)),
)
SELECTION = ("session_id", "selection_id")


def table(root, name, header, rows):
    with (root / name).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def make_fixture(root, *, filenames_only=False):
    root.mkdir()
    mapping = []
    sidecars = []
    for camera, asset, stem, aliases in ASSETS:
        jpeg = f"{camera}/proof/{stem}.jpg"
        raw = f"{camera}/original/{stem}.nef"
        xmp = f"{camera}/edits/{asset}-edit.xmp"
        for path in (jpeg, raw, xmp):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
        comment = f"{camera}/{asset}".encode()
        segment = b"\xff\xfe" + (len(comment) + 2).to_bytes(2, "big") + comment
        (root / jpeg).write_bytes(JPEG[:2] + segment + JPEG[2:])
        (root / raw).write_text(f"Mock RAW bytes for {camera}/{asset}\n", encoding="utf-8")
        (root / xmp).write_text(
            '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            f'<rdf:Description rdf:about="" xmlns:adp="urn:example:photo" adp:asset="{asset}"/>'
            '</rdf:RDF></x:xmpmeta>\n',
            encoding="utf-8",
        )
        mapping.extend((camera, alias, asset, jpeg, raw) for alias in aliases)
        sidecars.append((camera, asset, xmp))
    if filenames_only:
        table(root, "scopes.csv", ("session_id", "raw_dir"), (
            ("cam-a", "cam-a/original"), ("cam-b", "cam-b/original"),
        ))
        table(root, "initial-names.csv", ("session_id", "filename"), (
            ("cam-a", "img_0001.JPG"), ("", "IMG_0002.jpeg"), ("cam-b", "IMG_0003.NEF"),
            ("", "IMG_missing.JPG"),
        ))
        table(root, "latest-names.csv", ("session_id", "filename"), (
            ("cam-a", "IMG_0002.jpg"), ("cam-b", "IMG_0002.JPEG"), ("cam-a", "IMG_0004.NEF"),
            ("cam-a", "IMG_0004.JPG"), ("cam-a", "IMG_0005.png"),
        ))
        return
    table(root, "before.csv", SELECTION, (
        ("cam-a", "IMG_0003"), ("cam-a", "IMG_0001"), ("cam-b", "IMG_0001"),
    ))
    table(root, "after.csv", SELECTION, (
        ("cam-a", "KEEP-renamed"), ("cam-a", "IMG_0002"), ("cam-b", "IMG_0002"),
        ("cam-a", "choice-unknown"),
    ))
    table(root, "mapping.csv", (*SELECTION, "asset_id", "jpeg", "raw"), mapping)
    table(root, "xmp.csv", ("session_id", "asset_id", "xmp"), sidecars)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--filenames-only", action="store_true", help="Write filenames and scopes, without mapping CSVs")
    options = parser.parse_args()
    make_fixture(options.root, filenames_only=options.filenames_only)
