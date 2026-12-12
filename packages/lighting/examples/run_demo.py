"""Run both workflows and save their artifacts and JSON receipts."""

import json
import subprocess
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent


def demo(output: Path):
    output.mkdir()
    store = output / "rig.sqlite"
    receipts = {}

    def run(command, *args, code=0, label=None):
        process = subprocess.run(
            [sys.executable, "-m", "adp_lighting.cli", "--store", str(store), command,
             *map(str, args)],
            check=False, capture_output=True, encoding="utf-8",
        )
        result = json.loads(process.stdout)
        if process.returncode != code:
            raise RuntimeError(f"{command} failed: {result}")
        receipts[label or result.get("operation_id") or command] = result
        return result

    def review(validation, label):
        artifact = run("export-review", "--validation", validation,
                       "--operation-id", f"export-{label}")["artifact"]
        run("write-artifact", "--artifact", artifact, "--output", output / f"{label}.json",
            label=f"write-{label}")

    design = run("import-mvr", "--file", EXAMPLES / "design.mvr",
                 "--operation-id", "design")["revision"]
    patch = run("import-patch", "--file", EXAMPLES / "field-ok.csv",
                "--operation-id", "patch-ok")["revision"]
    candidate = run("propose", "--design", design, "--patch", patch,
                    "--mapping", EXAMPLES / "mapping.json",
                    "--operation-id", "propose-ok")["candidate"]
    evidence = run("validate", "--candidate", candidate, "--operation-id", "validate-ok")
    if not evidence["valid"]:
        raise RuntimeError("Expected the normal patch to validate")
    review(evidence["validation"], "review-ok")
    commit_args = ("--candidate", candidate, "--validation", evidence["validation"],
                   "--operation-id", "commit-ok")
    revision = run("commit", *commit_args)["revision"]
    replay = run("commit", *commit_args, label="retry-commit-ok")
    if not replay["replayed"] or replay["revision"] != revision:
        raise RuntimeError("Commit retry returned a different result")
    export = run("export-csv", "--revision", revision, "--operation-id", "export-ok")
    handoff = output / "handoff.csv"
    run("write-artifact", "--artifact", export["artifact"], "--output", handoff)
    run("verify-csv", "--revision", revision, "--file", handoff)

    rejected = run("import-patch", "--file", EXAMPLES / "field-rejected.csv",
                   "--operation-id", "patch-rejected")["revision"]
    candidate = run("propose", "--design", design, "--patch", rejected, "--base", revision,
                    "--operation-id", "propose-rejected")["candidate"]
    evidence = run("validate", "--candidate", candidate, "--operation-id", "validate-rejected")
    if evidence["valid"]:
        raise RuntimeError("Expected the ambiguous and overlapping patch to be blocked")
    review(evidence["validation"], "review-rejected")
    commit_args = ("--candidate", candidate, "--validation", evidence["validation"],
                   "--operation-id", "commit-rejected")
    run("commit", *commit_args, code=2)
    if not run("commit", *commit_args, code=2, label="retry-commit-rejected")["replayed"]:
        raise RuntimeError("Rejected commit retry was not replayed")
    if run("status")["head"] != revision:
        raise RuntimeError("Rejected update changed the committed head")
    (output / "receipts.json").write_text(json.dumps(receipts, indent=2), encoding="utf-8")
    print(output.resolve())


if __name__ == "__main__":
    demo(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo-output"))
