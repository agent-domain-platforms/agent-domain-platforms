# SPDX-License-Identifier: Apache-2.0
"""Compose the installed packaging CLI for a synthetic EAN-13 quiet-zone trial."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib


EAN13 = "1234567890128"
EXPECTED_MARKS = {"left": [23, 71, 25, 72], "right": [76, 71, 77, 72]}


class WorkflowError(Exception):
    """A failed command or a result that does not match the trial contract."""


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_workflow(package, out, cli):
    setup = package / "examples" / "alpha4" / "prepare.py"
    require(setup.is_file(), "The package must include examples/alpha4/prepare.py")
    metadata = tomllib.loads((package / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    require(metadata["name"] == "agent-domain-packaging", "Expected the packaging project")
    require(cli.is_file(), "The installed CLI executable is missing")
    try:
        out.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise WorkflowError("The output path already exists") from exc
    out = out.resolve()
    scratch = out / "tmp"
    scratch.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
               TMP=str(scratch), TEMP=str(scratch), TMPDIR=str(scratch))

    def launch(argv):
        return subprocess.run(argv, cwd=out, env=env, shell=False, capture_output=True,
                              encoding="utf-8", timeout=120)

    def command(name, *args, job=None, error=None):
        state_args = ["--state", str(out / job)] if job else []
        process = launch([str(cli), *state_args, name, *map(str, args)])
        require(process.returncode == (2 if error else 0), f"Unexpected exit status from {name}")
        envelope = json.loads(process.stdout)
        if error:
            require(envelope.get("ok") is False and envelope.get("error", {}).get("code") == error,
                    f"{name} did not report {error}")
            return
        require(envelope.get("ok") is True, f"{name} did not return success")
        return envelope["result"]

    capability = command("describe")
    installed = capability["version"]
    require(capability["package"] == metadata["name"] and installed == metadata["version"],
            "The installed CLI identity must match the supplied package")
    fixtures = out / "fixtures"
    process = launch([sys.executable, str(setup), str(fixtures)])
    require(process.returncode == 0, "The synthetic fixture preparation failed")

    approval = fixtures / "quiet-approval.json"
    without_rule = fixtures / "decode-only-approval.json"
    spec = json.loads(approval.read_text(encoding="utf-8"))
    del spec["barcode"]["quiet_zone"]
    without_rule.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    def examine(job, source, spec_path):
        initial = command("init", "--svg", fixtures / source, "--spec", spec_path,
                          "--operation-id", "import", job=job)
        prior = initial["committed_revision"]
        # The same neutral copy move makes each output an unconfirmed candidate.
        revision = command("patch", "--base-revision", initial["revision"], "--field", "product",
                           "--x", 36, "--operation-id", "stage", job=job)["revision"]
        artifact = command("export", "--revision", revision, "--operation-id", "render", job=job)
        path = Path(artifact["path"]).resolve()
        require(path.is_relative_to(out / job) and path.is_file(), "The exported PDF is missing from its job")
        require(path.suffix == ".pdf" and sha256(path) == artifact["artifact_sha256"], "PDF export hash mismatch")
        verdict = command("validate", "--revision", revision, "--artifact", artifact["artifact"],
                          "--operation-id", "check", job=job)
        require(verdict["artifact_sha256"] == artifact["artifact_sha256"] and verdict["revision"] == revision,
                "The validation does not bind the requested PDF and revision")
        observations = verdict["pdf"]["observations"]
        decoded = [symbol["text"] for symbol in observations["barcode_decoding"]["decoded"] if symbol["valid"]]
        require(decoded == [EAN13], f"{job} must decode the same approved EAN-13 exactly once")
        return path, revision, prior, verdict, observations

    legacy, _, _, before, legacy_observations = examine("decode-only", "quiet-blocked.svg", without_rule)
    require(before["status"] == "pass" and "barcode_quiet_zone" not in legacy_observations,
            "The marked PDF must pass when checked without a quiet-zone rule")

    clean, clean_rev, _, clean_verdict, clean_observations = examine("clean", "quiet-clean.svg", approval)
    require(clean_verdict["status"] == "pass" and clean_observations["barcode_quiet_zone"]["status"] == "pass",
            "The clean PDF must pass the quiet-zone rule")
    committed = command("commit", "--revision", clean_rev, "--validation", clean_verdict["validation"],
                        "--operation-id", "commit", job="clean")
    require(committed["committed_revision"] == clean_rev, "The clean revision must be confirmed")
    clean_hash = sha256(clean)

    blocked, blocked_rev, blocked_prior, blocked_verdict, blocked_observations = examine(
        "blocked", "quiet-blocked.svg", approval
    )
    require(sha256(legacy) == sha256(blocked), "Both policies must evaluate byte-identical marked PDFs")
    require(blocked_verdict["status"] == "fail" and blocked_observations["barcode_quiet_zone"]["status"] == "fail",
            "The quiet-zone rule must fail the marked PDF")
    issues = blocked_verdict["issues"]
    require(len(issues) == 2 and all(issue["code"] == "BARCODE_QUIET_ZONE_INTRUSION" for issue in issues),
            "Expected only the two quiet-zone errors")
    sides = {issue["observed"]["side"]: issue["bbox_mm"] for issue in issues}
    require(sides.keys() == EXPECTED_MARKS.keys(), "The left and right intrusions must be reported")
    for side, expected in EXPECTED_MARKS.items():
        box = sides[side]
        require(len(box) == 4 and all(abs(actual - reference) < 0.12
                                      for actual, reference in zip(box, expected)),
                "An intrusion was located outside the synthetic mark bounds")
    command("commit", "--revision", blocked_rev, "--validation", blocked_verdict["validation"],
            "--operation-id", "commit", job="blocked", error="VALIDATION_FAILED")
    status = command("status", job="blocked")
    require(status["committed_revision"] == blocked_prior and status["current_candidate"] == blocked_rev,
            "The rejected candidate must leave its previous state intact")
    require(command("status", job="clean")["committed_revision"] == clean_rev and sha256(clean) == clean_hash,
            "The earlier confirmed clean revision and PDF must be preserved")

    for source, name in ((clean, "clean.pdf"), (blocked, "blocked.pdf")):
        (out / name).write_bytes(source.read_bytes())
    return {
        "domain": "packaging",
        "version": installed,
        "ok": True,
        "before": {"marked_pdf": "pass", "quiet_zone_rule": "disabled", "ean13": EAN13},
        "after": {"clean_pdf": "pass", "marked_pdf": "fail", "marked_commit": "rejected",
                  "intrusions": ["left", "right"], "ean13": EAN13},
        "checks": {
            "both_pdfs_decode_the_approved_ean13": True,
            "marked_pdf_bytes_match_across_policies": True,
            "left_and_right_intrusions_match_fixture_locations": True,
            "rejected_candidate_preserved_previous_revision": True,
            "earlier_confirmed_pdf_and_revision_preserved": True,
        },
        "artifacts": ["clean.pdf", "blocked.pdf"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "out", "cli"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if not all(path.is_absolute() for path in (args.package, args.out, args.cli)):
        parser.error("--package, --out and --cli require absolute paths")
    try:
        result = run_workflow(args.package.resolve(), args.out, args.cli.resolve())
    except WorkflowError as exc:
        print(f"packaging workflow: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("packaging workflow: cannot complete the commands or read their results", file=sys.stderr)
        return 1
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
