"""Check the three installed Python entry points using the repository examples."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(sys.executable).parent
if os.name != "nt":
    BIN = Path(sys.prefix) / "bin"


def run(name, *args, status=0):
    exe = BIN / ("adp-" + name + (".exe" if os.name == "nt" else ""))
    result = subprocess.run([str(exe), *map(str, args)], cwd=ROOT / "packages" / name,
                            capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    if result.returncode != status:
        raise RuntimeError(f"{name} {args}: {result.stdout[:600]} {result.stderr[:600]}")
    return json.loads(result.stdout)


def quilt(tmp):
    for name in ["valid-original", "valid-revised", "wrong-count", "wrong-size", "wrong-yardage"]:
        result = run("quilting", "audit", f"examples/{name}.json")
        assert result["valid"] == name.startswith("valid")

    def edit(op, *args):
        return run("quilting", "--store", tmp / "q.sqlite", op, *args, "--operation-id", op)

    base = edit("init", "examples/valid-original.json")["revision"]
    candidate = edit("propose", base, "examples/resize-small.json")["candidate"]
    proof = edit("validate", candidate)["validation"]
    edit("select", candidate, proof)
    revision = edit("commit", candidate, proof)["revision"]
    assert revision != base and edit("commit", candidate, proof)["revision"] == revision
    kit = tmp / "kit.json"
    kit.write_text(json.dumps(edit("export", revision)), encoding="utf-8")
    run("quilting", "verify-export", kit)


def subtitles(tmp):
    def edit(op, *args, key=None):
        return run("subtitles", "--state", tmp / "s.sqlite", op, "--request-id", key or op, *args)["result"]

    proposal = edit("propose", "--ko", "examples/ko.srt", "--en", "examples/en.srt",
                    "--cuts", "examples/cuts.json", "--video-version", "demo-v1")
    initial = proposal["candidate_id"]
    assert proposal["pending"]
    edit("validate", "--candidate", initial, key="pending")
    candidate = edit("resolve", "--candidate", initial, "--decisions", "examples/decisions.json")["candidate_id"]
    assert candidate != initial
    proof = edit("validate", "--candidate", candidate)["validation_id"]
    args = ["commit", "--candidate", candidate, "--validation", proof]
    revision = edit(*args)["revision_id"]
    assert edit(*args)["revision_id"] == revision
    output = tmp / "recut.zip"
    artifact = edit("export", "--revision", revision, "--out", output)["artifact_id"]
    run("subtitles", "--state", tmp / "s.sqlite", "verify", "--artifact", artifact, "--bundle", output)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        tracks = [name for name in archive.namelist() if name.endswith(".srt")]
        assert len(tracks) == 2 and all(b"-->" in archive.read(name) for name in tracks)


def lighting(tmp):
    def edit(op, *args, key=None, status=0):
        return run("lighting", "--store", tmp / "l.sqlite", op, *args, "--operation-id", key or op, status=status)

    design = edit("import-mvr", "--file", "examples/design.mvr")["revision"]
    for case in ("rejected", "ok"):
        patch = edit("import-patch", "--file", f"examples/field-{case}.csv", key="patch-"+case)["revision"]
        candidate = edit("propose", "--design", design, "--patch", patch, "--mapping",
                         "examples/mapping.json", key="plan-"+case)["candidate"]
        proof = edit("validate", "--candidate", candidate, key="check-"+case)
        assert proof["valid"] == (case == "ok")
        args = ["commit", "--candidate", candidate, "--validation", proof["validation"]]
        if not proof["valid"]:
            assert not edit(*args, key="blocked", status=2)["ok"]
            continue
        revision = edit(*args)["revision"]
        assert edit(*args)["revision"] == revision
        artifact = edit("export-csv", "--revision", revision)["artifact"]
        output = tmp / "approved.csv"
        run("lighting", "--store", tmp / "l.sqlite", "write-artifact", "--artifact", artifact, "--output", output)
        run("lighting", "--store", tmp / "l.sqlite", "verify-csv", "--revision", revision, "--file", output)
        with output.open(encoding="utf-8-sig", newline="") as stream:
            assert len(list(csv.DictReader(stream))) == 3


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions for these checks.")
    with tempfile.TemporaryDirectory() as temp:
        for domain, test in [("quilting", quilt), ("subtitles", subtitles), ("lighting", lighting)]:
            card = run(domain, "capabilities")
            assert card.get("result", card)["version"] == "0.1.0a1"
            test(Path(temp))
            print(f"PASS {domain} installed workflow, commit replay and export")
