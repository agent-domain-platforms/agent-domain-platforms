"""Read a verified synthetic quilt kit, write its cutting list and reopen it."""
import hashlib
from io import BytesIO
from pathlib import Path
import json

from openpyxl import Workbook, load_workbook


SAMPLE = Path(__file__).resolve().parents[2] / "examples/verified/quilting/sample"
HEADER = ("Size", "Fabric", "Piece", "Count", "Width (in)", "Length (in)")


def cutting_list():
    kit = json.loads((SAMPLE / "kit.json").read_bytes())
    proof = json.loads((SAMPLE / "verified-kit.json").read_bytes())
    doc = kit["document"]
    digest = hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if (kit["sha256"] != digest or kit["artifact"] != "artifact_" + digest
            or proof["valid"] is not True or proof["artifact"] != kit["artifact"]
            or proof["revision"] != doc["revision"]
            or doc["pattern"]["profile"] != "center-panel-grid-eighth-inch-v1"):
        raise ValueError("Kit, units and verification receipt must agree")
    rows = [HEADER]
    for size in doc["pattern"]["sizes"]:
        for cut in size["cuts"]:
            if cut["size_id"] != size["id"]:
                raise ValueError("Cut assigned to the wrong size")
            rows.append((size["id"], cut["fabric_id"], cut["piece"], cut["count"],
                         cut["width"] / 8, cut["length"] / 8))
    return rows


def check_sheet(book, expected):
    stream = BytesIO()
    book.save(stream)
    stream.seek(0)
    copy = load_workbook(stream, read_only=True, data_only=False)
    try:
        if copy.sheetnames != ["Cuts"] or list(copy["Cuts"].values) != expected:
            raise ValueError("Workbook differs from the cutting list")
    finally:
        copy.close()


def main():
    rows = cutting_list()
    book = Workbook()
    book.active.title = "Cuts"
    for row in rows:
        book.active.append(row)
    check_sheet(book, rows)
    book.active["D2"] = rows[1][3] + 1
    try:
        check_sheet(book, rows)
    except ValueError as exc:
        if str(exc) != "Workbook differs from the cutting list":
            raise
    else:
        raise RuntimeError("Changed block count was accepted")
    print(json.dumps({"rows": len(rows) - 1, "first_cut": rows[1], "count_change_rejected": True}))


if __name__ == "__main__":
    main()
