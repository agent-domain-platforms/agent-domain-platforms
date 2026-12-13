"""Read back a reviewed recut with a separate SRT parser. Run in a fresh venv."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import pysubs2

EXAMPLES = Path(__file__).resolve().parents[2] / "packages" / "subtitles" / "examples"
CLI = Path(sys.executable).parent / ("adp-subtitles.exe" if os.name == "nt" else "adp-subtitles")
# Expected original cue numbers and new timestamps in milliseconds.
EXPECTED = {
    "ko": [(1, 1000, 2000), (3, 2000, 2500), (4, 2550, 3100), (6, 5800, 6650)],
    "en": [(1, 900, 1900), (3, 2000, 3600), (5, 4000, 5800), (7, 5800, 6350)],
}


def check(work):
    def cli(*args, error=None):
        proc = subprocess.run(
            [str(CLI), "--state", "recut.db", *map(str, args)], cwd=work,
            capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
        )
        if proc.returncode != (2 if error else 0):
            raise RuntimeError(proc.stderr or proc.stdout)
        reply = json.loads(proc.stdout)
        if error:
            assert not reply["ok"] and reply["error"]["code"] == error, reply
            return
        assert reply["ok"], reply
        return reply["result"]

    plan = cli("propose", "--ko", EXAMPLES / "ko.srt", "--en", EXAMPLES / "en.srt",
               "--cuts", EXAMPLES / "cuts.json", "--video-version", "demo-v1",
               "--request-id", "plan")
    # For this second review, keep both final cues across the fourth deletion.
    decisions = json.loads((EXAMPLES / "decisions.json").read_text(encoding="utf-8"))
    decisions["en:7"] = "keep"
    assert len(plan["pending"]) == 6 and set(plan["pending"]) == set(decisions)
    candidate = plan["candidate_id"]
    first = cli("validate", "--candidate", candidate, "--request-id", "initial")
    assert first["valid"] is False
    cli("commit", "--candidate", candidate, "--validation", first["validation_id"],
        "--request-id", "early", error="UNRESOLVED_BOUNDARIES")
    assert cli("status")["current_revision"] is None
    (work / "review.json").write_text(json.dumps(decisions), encoding="utf-8")
    resolved = cli("resolve", "--candidate", candidate, "--decisions", "review.json",
                   "--request-id", "resolve")["candidate_id"]
    evidence = cli("validate", "--candidate", resolved, "--request-id", "final")
    assert evidence["valid"] is True
    commit = ("commit", "--candidate", resolved, "--validation", evidence["validation_id"],
              "--request-id", "commit")
    receipt = cli(*commit)
    assert cli(*commit) == receipt
    revision = receipt["revision_id"]
    export = cli("export", "--revision", revision, "--out", "pair.zip", "--request-id", "export")
    assert cli("verify", "--artifact", export["artifact_id"], "--bundle", "pair.zip")["verified"]
    with ZipFile(work / "pair.zip") as bundle:
        assert bundle.testzip() is None
        assert json.loads(bundle.read("review.json"))["revision_id"] == revision
        for lang, rows in EXPECTED.items():
            name = lang + ".srt"
            before = pysubs2.load(str(EXAMPLES / name), encoding="utf-8", format_="srt")
            after = pysubs2.SSAFile.from_string(bundle.read(name).decode("utf-8"), format_="srt")
            expected = [(start, end, before[n - 1].plaintext) for n, start, end in rows]
            actual = [(cue.start, cue.end, cue.plaintext) for cue in after]
            assert actual == expected, (lang, actual, expected)
    print(json.dumps({"reader": "pysubs2", "reviewed": len(decisions), "verified": True,
                      "cues": {lang: len(rows) for lang, rows in EXPECTED.items()}}))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
