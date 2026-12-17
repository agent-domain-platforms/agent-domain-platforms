"""Exercise the lighting CLI with the bundled synthetic rig."""

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def workflow(package: Path, out: Path, cli: Path, *, from_source: bool = False) -> dict:
    with (package / "pyproject.toml").open("rb") as source:
        project = tomllib.load(source)["project"]
    version = project.get("version")
    require(project.get("name") == "agent-domain-lighting" and isinstance(version, str) and version,
            "Expected a versioned lighting package")
    examples = package / "examples"
    fixtures = ("design.mvr", "field-ok.csv", "field-rejected.csv", "mapping.json")
    mode = "--source-cli" if from_source else "--cli"
    require(cli.is_file(), f"{mode} must point to an existing file")
    prefix = [sys.executable, "-I", "-S", "-B", str(cli), "lighting"] if from_source else [str(cli)]
    require(all((examples / name).is_file() for name in fixtures),
            "--package must contain the bundled lighting examples")
    try:
        out.mkdir()
    except FileExistsError:
        raise RuntimeError("--out already exists; choose a new directory") from None
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMP": str(out),
        "TEMP": str(out),
        "TMPDIR": str(out),
    }

    def call(command, *arguments, operation=None, expected=0):
        argv = [*prefix, command] if command == "capabilities" else [
            *prefix, "--store", "rig.sqlite", command,
        ]
        argv.extend(map(str, arguments))
        if operation is not None:
            argv.extend(("--operation-id", operation))
        process = subprocess.run(argv, cwd=out, env=env, shell=False, check=False,
                                 capture_output=True, encoding="utf-8", timeout=60)
        require(process.returncode == expected, f"{command} returned an unexpected exit code")
        result = json.loads(process.stdout)
        require(isinstance(result, dict) and result.get("ok") is (expected == 0),
                f"{command} returned an unexpected JSON status")
        return result

    def review(validation, filename):
        artifact = call("export-review", "--validation", validation,
                        operation=filename)["artifact"]
        call("write-artifact", "--artifact", artifact, "--output", filename)
        return json.loads((out / filename).read_text(encoding="utf-8"))["report"]

    capability = call("capabilities")
    require(capability.get("domain") == "lighting-patch"
            and capability.get("package") == project["name"]
            and capability.get("version") == version,
            "The lighting CLI must match the package name and version in pyproject.toml")
    design = call("import-mvr", "--file", examples / "design.mvr", operation="design")["revision"]
    good = call("import-patch", "--file", examples / "field-ok.csv", operation="patch-good")["revision"]
    candidate = call("propose", "--design", design, "--patch", good,
                     "--mapping", examples / "mapping.json", operation="propose-good")["candidate"]
    accepted = call("validate", "--candidate", candidate, operation="validate-good")
    require(accepted.get("valid") is True and accepted.get("counts", {}).get("matched") == 3,
            "Expected three validated fixture matches")
    initial = review(accepted["validation"], "review-ok.json")
    basis = {match["patch"]["field_id"]: match["basis"] for match in initial["matches"]}
    require(basis == {"front-01": "uuid", "front-02": "mapping", "front-03": "uuid"},
            "The fixture identity evidence differs from the example")
    revision = call("commit", "--candidate", candidate, "--validation", accepted["validation"],
                    operation="commit-good")["revision"]
    artifact = call("export-csv", "--revision", revision, operation="export-handoff")["artifact"]
    call("write-artifact", "--artifact", artifact, "--output", "handoff.csv")
    handoff = out / "handoff.csv"
    original = handoff.read_bytes()
    with handoff.open(encoding="utf-8", newline="") as stream:
        rows = [(r["field_id"], r["layer"], r["position"], r["universe"], r["address"], r["footprint"])
                for r in csv.DictReader(stream)]
    require(rows == [
        ("front-01", "Stage", "Front truss", "1", "1", "8"),
        ("front-02", "Stage", "Front truss", "1", "30", "8"),
        ("front-03", "Stage", "Front truss", "2", "1", "16"),
    ], "The handoff does not match the expected fixture locations and addresses")

    bad = call("import-patch", "--file", examples / "field-rejected.csv",
               operation="patch-bad")["revision"]
    candidate = call("propose", "--design", design, "--patch", bad,
                     "--base", revision, operation="propose-bad")["candidate"]
    rejected = call("validate", "--candidate", candidate, operation="validate-bad")
    require(rejected.get("valid") is False, "The conflicting patch unexpectedly validated")
    report = review(rejected["validation"], "review-rejected.json")
    conflicts = [issue for issue in report["issues"] if issue["code"] == "address_conflict"]
    require(any(issue["universe"] == 1 and issue["overlap"] == [5, 8]
                and issue["patch_records"] == [2, 3] for issue in conflicts),
            "The expected conflict at universe 1 slots 5–8 was not found")
    failure = call("commit", "--candidate", candidate, "--validation", rejected["validation"],
                   operation="commit-bad", expected=2)
    require("blocking issues" in failure.get("error", ""), "The commit failed for an unexpected reason")
    head = call("status")
    verified = call("verify-csv", "--revision", revision, "--file", "handoff.csv")
    require(head["head"] == revision and handoff.read_bytes() == original
            and verified["rows"] == 3 and verified["sha256"] == hashlib.sha256(original).hexdigest(),
            "Rejected update failed to preserve the verified handoff")

    return {
        "domain": "lighting",
        "version": capability["version"],
        "ok": True,
        "before": {"handoff_rows": 3, "matched_by_uuid": 2, "matched_by_mapping": 1},
        "after": {
            "valid": False,
            "commit_blocked": True,
            "conflict": {"universe": 1, "slots": [5, 8]},
            "preserved_handoff_rows": 3,
        },
        "checks": {
            "verified_handoff": True,
            "matched_by_uuid_and_mapping": True,
            "located_address_overlap": True,
            "blocked_conflicting_update": True,
            "preserved_committed_revision_and_csv": True,
        },
        "artifacts": ["handoff.csv", "review-ok.json", "review-rejected.json"],
    }


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("expected an absolute path")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=absolute_path, required=True)
    parser.add_argument("--out", type=absolute_path, required=True)
    launch = parser.add_mutually_exclusive_group(required=True)
    launch.add_argument("--cli", type=absolute_path, help="installed lighting CLI executable")
    launch.add_argument("--source-cli", type=absolute_path, help="trusted tools/source_cli.py launcher")
    args = parser.parse_args()
    try:
        result = workflow(args.package, args.out, args.source_cli or args.cli,
                          from_source=args.source_cli is not None)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        print("The example could not complete or returned malformed workflow data.", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
