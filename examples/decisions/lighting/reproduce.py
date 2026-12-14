"""Compare the released lighting CLI's two footprint checks on one patch."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def compare(out: Path) -> dict:
    out = out.resolve()
    out.mkdir()
    examples = Path("packages/lighting/examples")
    prefix = [sys.executable, "-I", "-S", "-B", "tools/source_cli.py", "lighting"]
    store = ("--store", out / "rig.sqlite")

    def call(command, *args, op=None, code=0):
        argv = prefix + [*map(str, store), command, *map(str, args)]
        if op is not None:
            argv += ["--operation-id", op]
        result = subprocess.run(argv, shell=False, capture_output=True, text=True, encoding="utf-8")
        if result.returncode != code:
            raise RuntimeError(f"{command} returned exit {result.returncode}: {result.stderr}")
        data = json.loads(result.stdout)
        if data.get("ok") is not (code == 0):
            raise RuntimeError(f"{command} returned an unexpected status")
        return data

    def validate(label, design, patch, *options):
        candidate = call("propose", "--design", design, "--patch", patch, *options,
                         op=f"{label}-candidate")["candidate"]
        evidence = call("validate", "--candidate", candidate, op=f"{label}-check")
        filename = f"{label}-review.json"
        artifact = call("export-review", "--validation", evidence["validation"],
                        op=f"{label}-review")["artifact"]
        call("write-artifact", "--artifact", artifact, "--output", out / filename)
        review = json.loads((out / filename).read_text(encoding="utf-8"))["report"]
        return evidence, review

    def import_patch(path, label):
        return call("import-patch", "--file", path, op=label)["revision"]

    design_file = examples / "design-with-gdtf.mvr"
    declared = call("import-mvr", "--file", design_file, op="design-declared")["revision"]
    checked = call("import-mvr", "--file", design_file, "--with-gdtf", op="design-checked")["revision"]
    baseline = import_patch(examples / "field-ok.csv", "patch-baseline")
    good, _ = validate("baseline", checked, baseline, "--mapping", examples / "mapping.json")
    if not good["valid"]:
        raise RuntimeError("The baseline failed validation")
    revision = call("commit", "--candidate", good["candidate"], "--validation", good["validation"],
                    op="baseline-commit")["revision"]
    export = call("export-csv", "--revision", revision, op="baseline-csv")
    handoff = out / "handoff.csv"
    call("write-artifact", "--artifact", export["artifact"], "--output", handoff)

    patch_file = examples / "field-understated.csv"
    patch = import_patch(patch_file, "patch-understated")
    unchecked, _ = validate("declared", declared, patch, "--base", revision)
    blocked, blocked_review = validate("gdtf", checked, patch, "--base", revision)
    commit_args = ("--candidate", blocked["candidate"], "--validation", blocked["validation"])
    call("commit", *commit_args, op="blocked-commit", code=2)
    retry = call("commit", *commit_args, op="blocked-commit", code=2)
    head = call("status")["head"]
    verified = call("verify-csv", "--revision", revision, "--file", handoff)
    preserved = head == revision and verified["sha256"] == export["sha256"] and verified["rows"] == 3

    raw = patch_file.read_bytes()
    width_path = out / "width-corrected.csv"
    repair_path = out / "repaired.csv"
    width_bytes = raw.replace(b"Wash,1,1,4", b"Wash,1,1,8", 1)
    repair_bytes = width_bytes.replace(b"Wash,1,7,8", b"Wash,1,9,8", 1)
    if raw == width_bytes or width_bytes == repair_bytes:
        raise RuntimeError("The bundled field patch has changed")
    width_path.write_bytes(width_bytes)
    repair_path.write_bytes(repair_bytes)
    width, width_review = validate("width-corrected", checked,
                                   import_patch(width_path, "patch-width"), "--base", revision)
    repaired, _ = validate("repaired", checked, import_patch(repair_path, "patch-repaired"),
                           "--base", revision)
    errors = [item for item in blocked_review["issues"] if item["severity"] == "error"]
    mismatch = next(item for item in errors if item["code"] == "gdtf_footprint_mismatch")
    overlap = next(item for item in errors if item["code"] == "address_conflict")
    width_errors = [item["code"] for item in width_review["issues"] if item["severity"] == "error"]
    if not (unchecked["valid"] and unchecked["error_count"] == 0 and not blocked["valid"]
            and blocked["error_count"] == 2 and mismatch["declared"] == 4 and mismatch["derived"] == 8
            and overlap["universe"] == 1 and overlap["overlap"] == [7, 8]
            and retry["replayed"] and preserved and not width["valid"]
            and width_errors == ["address_conflict"] and repaired["valid"] and repaired["error_count"] == 0
            and call("status")["head"] == revision):
        raise RuntimeError("An expected comparison or preservation check did not match")
    return {
        "domain": "lighting",
        "version": blocked["version"],
        "declared_only": {"valid": unchecked["valid"], "errors": unchecked["error_count"],
                          "review": "declared-review.json"},
        "gdtf_checked": {"valid": blocked["valid"], "errors": blocked["error_count"],
                         "footprint": {"declared_slots": mismatch["declared"],
                                       "gdtf_slots": mismatch["derived"], "mode": mismatch["mode"]},
                         "collision": {"universe": overlap["universe"], "slots": overlap["overlap"],
                                       "csv_records": overlap["patch_records"]},
                         "commit_exit": 2, "retry_replayed": retry["replayed"], "review": "gdtf-review.json"},
        "correction": {"width_only_valid": width["valid"], "width_only_review": "width-corrected-review.json",
                       "second_fixture_new_start_slot": 9, "repaired_valid": repaired["valid"],
                       "repaired_review": "repaired-review.json", "repaired_committed": False},
        "previous_handoff": {"preserved": preserved, "rows": verified["rows"], "file": "handoff.csv"},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    print(json.dumps(compare(parser.parse_args().out), indent=2))
