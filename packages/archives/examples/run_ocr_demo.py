"""Demonstrate explicit OCR correction on original synthetic scans."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from make_fixture import make_ocr_fixture


def run(executable, root):
    source, corrections = make_ocr_fixture(root)
    store = root / "state.sqlite"
    destination = root / "delivery"

    def command(*args):
        return json.loads(subprocess.check_output(
            [executable, "--store", str(store), *map(str, args)], encoding="utf-8",
        ))

    base = command("import-batch", "--input", source, "--operation-id", "import")
    candidate = command("propose-ocr", "--base", base["revision"], "--corrections", corrections,
                        "--operation-id", "correction")["candidate"]
    check = command("validate", "--candidate", candidate, "--operation-id", "review")
    assert check["valid"] and [row["page_id"] for row in check["ocr_corrections"]] == ["p01"]
    approval = ("commit", "--candidate", candidate, "--validation", check["validation"],
                "--operation-id", "approval")
    approved = command(*approval)
    assert command(*approval)["replayed"]
    revision = approved["revision"]
    command("export", "--revision", revision, "--output", destination, "--operation-id", "export")
    verified = command("verify-export", "--revision", revision, "--output", destination)
    for original in (source / "scans").iterdir():
        assert (destination / "scans" / original.name).read_bytes() == original.read_bytes()
    assert (destination / "ocr/p01.txt").read_bytes() == (corrections / "ocr/edited-p01.txt").read_bytes()
    assert (destination / "ocr/p02.txt").read_bytes() == (source / "ocr/p02.txt").read_bytes()
    assert (source / "ocr/p01.txt").read_bytes() == b"The resu1t is x2.\n"
    return {
        "base": base["revision"], "candidate": candidate, "validation": check["validation"],
        "revision": revision, "artifact": verified["artifact"], "verified": verified["verified"],
        "images_unchanged": verified["image_count"], "ocr_unchanged": 1, "ocr_replaced": ["p01"],
        "ocr_rework_page_ids": verified["ocr_rework_page_ids"], "approval_replayed": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", default="adp-archives")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="adp-archives-ocr-demo-") as temporary:
        print(json.dumps(run(args.cli, Path(temporary).resolve()), indent=2))
