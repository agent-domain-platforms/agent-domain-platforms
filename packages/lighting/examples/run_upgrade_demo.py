"""Run one upgrade workflow and save JSON receipts and review files."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent


def demo(profile: str, output: Path):
    output.mkdir()
    store = output / "rig.sqlite"
    receipts = {}

    def run(label, command, *args, code=0):
        arguments = [sys.executable, "-m", "adp_lighting.cli", "--store", str(store), command]
        process = subprocess.run(arguments + list(map(str, args)), check=False,
                                 capture_output=True, encoding="utf-8")
        result = json.loads(process.stdout)
        if process.returncode != code:
            raise RuntimeError(f"{command} returned {process.returncode}: {result}")
        receipts[label] = result
        return result

    def mutate(label, command, *args, code=0):
        return run(label, command, *args, "--operation-id", label, code=code)

    def review(label, validation):
        export = mutate(f"export-{label}", "export-review", "--validation", validation)
        run(f"write-{label}", "write-artifact", "--artifact", export["artifact"],
            "--output", output / f"{label}.json")

    design = mutate("design", "import-mvr", "--file", EXAMPLES / "design-with-gdtf.mvr",
                    "--with-gdtf")["revision"]
    ma3 = profile == "patch2pdf"
    filename = "patch2pdf-ok.csv" if ma3 else "field-ok.csv"
    flags = ("--profile", "ma3-patch2pdf-v1") if ma3 else ()
    mapping = "patch2pdf-mapping.json" if ma3 else "mapping.json"
    patch = mutate("patch", "import-patch", "--file", EXAMPLES / filename, *flags)["revision"]
    candidate = mutate("propose", "propose", "--design", design, "--patch", patch,
                       "--mapping", EXAMPLES / mapping)["candidate"]
    validated = mutate("validate", "validate", "--candidate", candidate)
    assert validated["valid"]
    validation = validated["validation"]
    review("review-ok", validation)
    committed = mutate("commit", "commit", "--candidate", candidate, "--validation", validation)
    revision = committed["revision"]
    exported = mutate("export-csv", "export-csv", "--revision", revision)
    handoff = output / "handoff.csv"
    run("write-handoff", "write-artifact", "--artifact", exported["artifact"], "--output", handoff)
    run("verify", "verify-csv", "--revision", revision, "--file", handoff)

    if not ma3:
        rejected = mutate("bad-patch", "import-patch",
                          "--file", EXAMPLES / "field-understated.csv")["revision"]
        candidate = mutate("bad-proposal", "propose", "--design", design, "--patch", rejected,
                           "--base", revision)["candidate"]
        validated = mutate("bad-validation", "validate", "--candidate", candidate)
        assert not validated["valid"]
        validation = validated["validation"]
        review("review-rejected", validation)
        commit_flags = ("--candidate", candidate, "--validation", validation)
        mutate("bad-commit", "commit", *commit_flags, code=2)
        replay = run("retry-bad-commit", "commit", *commit_flags, "--operation-id", "bad-commit", code=2)
        assert replay["replayed"] and run("status", "status")["head"] == revision
        assert run("verify-after-rejection", "verify-csv", "--revision", revision,
                   "--file", handoff) == receipts["verify"]
    (output / "receipts.json").write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
    print(output.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("patch2pdf", "gdtf"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    demo(args.profile, args.output)
