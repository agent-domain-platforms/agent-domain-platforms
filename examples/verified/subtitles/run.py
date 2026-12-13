"""Exercise the released subtitle CLI on its redistributable four-cut example."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile


LANGUAGES = ("ko", "en")
BOUNDARIES = ["ko:3", "ko:5", "ko:6", "en:2", "en:5", "en:7"]
CUTS = [(2000, 3000), (5000, 6200), (8000, 9000), (9200, 9350)]
DECISIONS = {"ko:3": "keep", "ko:5": "drop", "ko:6": "keep",
             "en:2": "drop", "en:5": "keep", "en:7": "drop"}


class WorkflowError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def read_json(path):
    return json.loads(path.read_bytes())


def call_cli(cli_command, out, *arguments, error=None):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    reply = subprocess.run([*cli_command, *arguments], cwd=out, env=env, shell=False,
                           capture_output=True, check=False, timeout=30)
    expected = 2 if error else 0
    require(reply.returncode == expected, "Unexpected subtitle CLI exit status")
    body = json.loads(reply.stdout)
    require(isinstance(body, dict) and body.get("ok") is (error is None), "Unexpected CLI response")
    if error is not None:
        require(body["error"]["code"] == error, "Unexpected subtitle CLI rejection")
        return body["error"]
    return body["result"]


def read_srt(data):
    """Read the plain SRT returned by the fixture and export, independently of the CLI."""
    text = data.decode("utf-8-sig").replace("\r\n", "\n").strip("\n")
    result = []
    for block in re.split(r"\n{2,}", text):
        number, timestamps, *lines = block.split("\n")
        start, end = timestamps.split(" --> ")
        result.append({"number": int(number), "start_ms": milliseconds(start),
                       "end_ms": milliseconds(end), "lines": lines})
    return result


def milliseconds(stamp):
    hours, minutes, seconds, ms = map(int, re.split("[:,]", stamp))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms


def expected_rows(sources):
    rows = []
    for language, cues in sources.items():
        for cue in cues:
            cue_id = f"{language}:{cue['number']}"
            start, end = cue["start_ms"], cue["end_ms"]
            removed_inside = sum(max(0, min(end, stop) - max(start, first)) for first, stop in CUTS)
            removed_before = sum(max(0, min(start, stop) - first) for first, stop in CUTS)
            mapped = [start - removed_before, end - removed_before - removed_inside]
            if removed_inside == end - start:
                classification = "deleted"
            elif removed_inside:
                classification = "boundary"
            else:
                classification = "moved" if removed_before else "kept"
            rows.append({"cue_id": cue_id, "language": language, "classification": classification,
                         "source": cue, "decision": None,
                         "proposed_time_ms": None if classification == "deleted" else mapped,
                         "output_time_ms": mapped if classification in {"kept", "moved"} else None})
    return rows


def read_bundle(bundle, artifact, resolved, revision):
    require(hashlib.sha256(bundle.read_bytes()).hexdigest() == artifact["sha256"], "ZIP checksum mismatch")
    with zipfile.ZipFile(bundle) as archive:
        require(sorted(archive.namelist()) == ["en.srt", "ko.srt", "review.json"], "Unexpected ZIP members")
        table = json.loads(archive.read("review.json"))
        require(table["rows"] == resolved["rows"] and table["cuts"] == resolved["cuts"]
                and table["revision_id"] == revision, "Review table differs from the committed revision")
        emitted = {}
        for language in LANGUAGES:
            cues = read_srt(archive.read(f"{language}.srt"))
            rows = [row for row in table["rows"]
                    if row["language"] == language and row["output_time_ms"] is not None]
            expected = [
                {"number": position, "start_ms": row["output_time_ms"][0],
                 "end_ms": row["output_time_ms"][1], "lines": row["source"]["lines"]}
                for position, row in enumerate(rows, 1)
            ]
            require(cues == expected, "SRT text or timing differs on reread")
            emitted[language] = len(cues)
    return emitted


def run(package, out, cli_command):
    fixture = package / "examples"
    originals = {name: (fixture / name).read_bytes()
                 for name in ("ko.srt", "en.srt", "cuts.json", "decisions.json")}
    cuts = [{"start_ms": start, "end_ms": end} for start, end in CUTS]
    require(json.loads(originals["cuts.json"]) == cuts, "Unexpected cut fixture")
    require(json.loads(originals["decisions.json"]) == DECISIONS, "Unexpected decision fixture")
    sources = {lang: read_srt(originals[f"{lang}.srt"]) for lang in LANGUAGES}
    source_counts = {language: len(cues) for language, cues in sources.items()}
    require(source_counts == {"ko": 6, "en": 7}, "Unexpected source cue counts")

    capabilities = call_cli(cli_command, out, "capabilities")
    version = capabilities["version"]
    package_capabilities = read_json(package / "src/agent_domain_subtitles/capabilities.json")
    require(capabilities["domain_id"] == "subtitles-recut" and capabilities == package_capabilities
            and isinstance(version, str), "Installed CLI differs from the package capability")

    def command(*arguments, error=None):
        return call_cli(cli_command, out, "--state", "review.db", *arguments, error=error)

    plan = command("propose", "--request-id", "plan", "--video-version", "demo-v1",
                   "--ko", fixture / "ko.srt", "--en", fixture / "en.srt", "--cuts", fixture / "cuts.json")
    rows = expected_rows(sources)
    require(plan["rows"] == rows and plan["cuts"] == cuts and plan["pending"] == BOUNDARIES,
            "Proposal differs from independent retiming")
    candidate = plan["candidate_id"]
    pending = command("validate", "--request-id", "check-pending", "--candidate", candidate)
    require(pending["valid"] is False and pending["pending"] == BOUNDARIES, "Expected six unresolved boundaries")
    blocked = command("commit", "--request-id", "premature", "--candidate", candidate,
                      "--validation", pending["validation_id"], error="UNRESOLVED_BOUNDARIES")
    require(blocked["details"]["pending"] == BOUNDARIES
            and command("status")["current_revision"] is None, "Expected blocked commit to preserve the empty head")

    resolved = command("resolve", "--request-id", "decide", "--candidate", candidate,
                       "--decisions", fixture / "decisions.json")
    for row in rows:
        decision = DECISIONS.get(row["cue_id"])
        row["decision"] = decision
        if decision == "keep":
            row["output_time_ms"] = row["proposed_time_ms"]
    require(resolved["rows"] == rows and resolved["cuts"] == cuts and resolved["pending"] == [],
            "Resolved proposal differs from the reviewed decisions")
    candidate = resolved["candidate_id"]
    evidence = command("validate", "--request-id", "check-resolved", "--candidate", candidate)
    require(evidence["valid"] is True and evidence["pending"] == [], "Resolved validation failed")
    commit_args = ("commit", "--request-id", "commit", "--candidate", candidate,
                   "--validation", evidence["validation_id"])
    revision = command(*commit_args)
    require(command(*commit_args) == revision and command("status")["current_revision"] == revision["revision_id"],
            "Commit replay differs from the first commit")
    artifact = command("export", "--request-id", "export", "--revision", revision["revision_id"], "--out", "recut.zip")
    verified = command("verify", "--artifact", artifact["artifact_id"], "--bundle", "recut.zip")
    require(verified["verified"] is True and verified["sha256"] == artifact["sha256"], "CLI ZIP verification failed")
    emitted = read_bundle(out / "recut.zip", artifact, resolved, revision["revision_id"])
    require(emitted == {"ko": 4, "en": 3}, "Unexpected exported cue counts")
    require(all((fixture / name).read_bytes() == data for name, data in originals.items()), "Input fixture changed")

    sample = next(row for row in rows if row["cue_id"] == "ko:6")
    original_time = [sample["source"]["start_ms"], sample["source"]["end_ms"]]
    require(original_time == [9000, 10000] and sample["output_time_ms"] == [5800, 6650], "Sample timing differs")
    return {
        "domain": "subtitles", "version": version, "ok": True,
        "before": {"cuts": len(cuts), "source_cues": source_counts, "boundary_ids": BOUNDARIES,
                   "boundary_count": len(BOUNDARIES), "validation_valid": False, "commit_error": blocked["code"],
                   "ko_6_ms": original_time, "ko_6_text": "\n".join(sample["source"]["lines"])},
        "after": {"validation_valid": True, "boundary_count": 0, "emitted_cues": emitted,
                  "ko_6_ms": sample["output_time_ms"], "ko_6_text": "\n".join(sample["source"]["lines"])},
        "checks": {"proposal_matches_independent_retime": True, "unresolved_commit_blocked": True,
                   "resolved_candidate_valid": True, "commit_replay_matches": True,
                   "zip_verified_and_reread": True, "source_and_cue_text_preserved": True},
        "artifacts": ["recut.zip"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True, help="absolute package directory")
    parser.add_argument("--out", type=Path, required=True, help="absolute path to a new output directory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cli", type=Path, help="absolute path to the installed adp-subtitles executable")
    mode.add_argument("--source-cli", type=Path, help="absolute path to tools/source_cli.py in a trusted checkout")
    args = parser.parse_args()
    try:
        cli_path = args.cli if args.cli is not None else args.source_cli
        require(all(path.is_absolute() for path in (args.package, args.out, cli_path)), "Use absolute paths")
        require(args.package.is_dir() and cli_path.is_file(), "Missing package directory or CLI path")
        cli_command = [str(cli_path)] if args.cli is not None else [
            sys.executable, "-I", "-S", "-B", str(cli_path), "subtitles",
        ]
        require(not args.out.resolve().is_relative_to(args.package.resolve()), "Output must be outside the package")
        args.out.mkdir()
        result = run(args.package, args.out, cli_command)
    except FileExistsError:
        print("Output directory already exists", file=sys.stderr)
        return 2
    except WorkflowError as error:
        print(error, file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile):
        print("Could not complete or verify the subtitle example", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
