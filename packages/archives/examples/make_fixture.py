"""Generate original scans and OCR metadata for the archive rework example."""

import argparse
import csv
import hashlib
import struct
import zlib
from pathlib import Path


def png(value, *, width=6, height=4):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">2I5B", width, height, 8, 0, 0, 0, 0)
    rows = (b"\x00" + bytes([value]) * width) * height
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def table(path, header, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header.split(","))
        writer.writerows(rows)


def make_fixture(root):
    source = root / "source"
    rework = root / "rework"
    clean = root / "empty-rework"
    (source / "scans").mkdir(parents=True)
    (source / "ocr").mkdir()
    (rework / "scans").mkdir(parents=True)
    clean.mkdir()
    expected, intake, ocr, additions = [], [], [], []
    foldout = png(30, width=18)
    for number in range(1, 41):
        page = f"p{number:02}"
        kind = {5: "blank", 30: "foldout"}.get(number, "page")
        expected.append((page, kind))
        if number == 12:
            continue
        image = foldout if number == 30 else png(255 if number == 5 else number)
        scans = [(f"s{number:02}", "page" if number == 30 else kind)]
        if number == 13:
            scans.append(("s13-extra", kind))
        for scan, claimed_kind in scans:
            name = f"{scan}.png"
            (source / "scans" / name).write_bytes(image)
            intake.append((scan, page, claimed_kind, name))
        if kind != "blank":
            name = f"{page}.txt"
            (source / "ocr" / name).write_bytes(f"Synthetic OCR for {page}\n".encode())
            ocr.append((page, hashlib.sha256(image).hexdigest(), name))
    for page, kind, image in (("p12", "page", png(12)), ("p22", "page", png(122)), ("p30", "foldout", foldout)):
        scan = f"new-{page}"
        name = f"{scan}.png"
        (rework / "scans" / name).write_bytes(image)
        additions.append((scan, page, kind, name))
    table(source / "expected.csv", "page_id,kind", expected)
    table(source / "intake.csv", "scan_id,page_id,kind,file", intake)
    table(source / "ocr.csv", "page_id,image_sha256,file", ocr)
    table(rework / "intake.csv", "scan_id,page_id,kind,file", additions)
    table(clean / "intake.csv", "scan_id,page_id,kind,file", [])
    return source, rework, clean


def make_ocr_fixture(root):
    source = root / "ocr-source"
    corrections = root / "ocr-corrections"
    (source / "scans").mkdir(parents=True)
    (source / "ocr").mkdir()
    (corrections / "ocr").mkdir(parents=True)
    pages, scans, ocr = [], [], []
    for number in (1, 2):
        page = f"p{number:02}"
        image = png(25 + number)
        (source / "scans" / f"{page}.png").write_bytes(image)
        original = b"The resu1t is x2.\n" if number == 1 else b"Unchanged OCR.\n"
        (source / "ocr" / f"{page}.txt").write_bytes(original)
        image_hash = hashlib.sha256(image).hexdigest()
        pages.append((page, "page"))
        scans.append((f"s{number:02}", page, "page", f"{page}.png"))
        ocr.append((page, image_hash, f"{page}.txt"))
    table(source / "expected.csv", "page_id,kind", pages)
    table(source / "intake.csv", "scan_id,page_id,kind,file", scans)
    table(source / "ocr.csv", "page_id,image_sha256,file", ocr)
    prior_hash = hashlib.sha256((source / "ocr" / "p01.txt").read_bytes()).hexdigest()
    table(corrections / "corrections.csv", "page_id,image_sha256,prior_ocr_sha256,file",
          [("p01", ocr[0][1], prior_hash, "edited-p01.txt")])
    (corrections / "ocr" / "edited-p01.txt").write_text("The result is x².\n", encoding="utf-8")
    return source, corrections


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    make_fixture(parser.parse_args().root)
