"""Run the synthetic 40-page example through the installed CLI."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from make_fixture import make_fixture


def run(executable, root):
    source, rework, _ = make_fixture(root)
    output = root / "delivery"

    def command(*args, store="archive.sqlite"):
        result = subprocess.run(
            [executable, "--store", str(root / store), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8",
        )
        if result.returncode != 0:
            raise RuntimeError(result.stdout or result.stderr)
        return json.loads(result.stdout)

    imported = command("import-batch", "--input", source, "--operation-id", "intake")
    before = imported["report"]
    assert before["intake_count"] == before["expected_count"] == 40
    assert before["missing_page_ids"] == ["p12"]
    assert [item["page_id"] for item in before["duplicate_claims"]] == ["p13"]
    assert [item["page_id"] for item in before["kind_mismatches"]] == ["p30"]
    proposal = command(
        "propose", "--base", imported["revision"], "--rework", rework,
        "--remove", "s13-extra", "--remove", "s22", "--remove", "s30", "--operation-id", "repair",
    )
    candidate = proposal["candidate"]
    evidence = command("validate", "--candidate", candidate, "--operation-id", "review")
    assert evidence["valid"] and evidence["report"]["ocr_rework_page_ids"] == ["p22"]
    committed = command("commit", "--candidate", candidate, "--validation", evidence["validation"],
                        "--operation-id", "approval")
    revision = committed["revision"]
    export = command("export", "--revision", revision, "--output", output, "--operation-id", "delivery")
    check = command("verify-export", "--revision", revision, "--output", output)
    assert check["artifact"] == export["artifact"]
    handoff = command("import-batch", "--input", output, "--operation-id", "received", store="receipt.sqlite")
    assert handoff["report"] == committed["report"]
    return {
        "input_count": before["intake_count"], "missing_before": before["missing_page_ids"],
        "duplicates_before": before["duplicate_claims"], "kind_mismatches_before": before["kind_mismatches"],
        "revision": revision, "artifact": export["artifact"], "verified": check["verified"],
        "exported_scans": check["image_count"], "exported_ocr": check["ocr_count"],
        "ocr_rework_page_ids": check["ocr_rework_page_ids"],
        "handoff_reread_report_matches": handoff["report"] == committed["report"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", default="adp-archives")
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        result = run(args.cli, args.root.resolve())
    else:
        with TemporaryDirectory(prefix="adp-archives-demo-") as temporary:
            result = run(args.cli, Path(temporary).resolve())
    print(json.dumps(result, indent=2))
