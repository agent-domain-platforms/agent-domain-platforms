"""Run and independently check the published four-shaft WIF example."""
# SPDX-License-Identifier: Apache-2.0

import argparse
import configparser
import hashlib
from itertools import groupby
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib


FIXTURE = Path("examples/repeat-boundary.wif")
POLICY = {"max_float": 3, "periodic_ends": True, "periodic_picks": True}
POLICY_ARGS = ("--max-float", "3", "--periodic-ends", "--periodic-picks")
FACE_WARP_VIOLATION = {
    "kind": "warp", "side": "face", "thread": 3, "start": 0,
    "length": None, "wraps": True, "unbound": True,
}


class WorkflowError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("an absolute path is required")
    return path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def numeric_edit(raw, pattern, value):
    edited, count = re.subn(pattern, rb"\g<1>" + value, raw)
    require(count == 1, "The bundled example must contain exactly one target assignment.")
    return edited


def drawdown(raw):
    """Read only the demonstration's rising-shed, four-shaft assignments."""
    wif = configparser.ConfigParser(inline_comment_prefixes=(";",), allow_no_value=True, interpolation=None)
    wif.read_string(raw.decode("ascii"))
    require(wif.getint("WEAVING", "shafts") == 4 and wif.getboolean("WEAVING", "rising shed"),
            "This example requires the bundled four-shaft rising-shed draft.")
    shafts = [wif["THREADING"].getint(str(end)) for end in range(1, 5)]
    picks = [wif["TREADLING"].getint(str(pick)) for pick in range(1, 5)]
    tied = {int(key): set(map(int, value.split(","))) for key, value in wif["TIEUP"].items()}
    return [[int(shaft in tied[treadle]) for shaft in shafts] for treadle in picks]


def repeated_longest(matrix):
    lanes = [*matrix, *zip(*matrix)]
    if any(len(set(lane)) == 1 for lane in lanes):
        return None  # A constant lane is unbounded when repeated.
    return max(sum(1 for _ in run) for lane in lanes for _, run in groupby(lane * 2))


def run(package, output, cli, *, from_source=False):
    require(not output.exists() and not output.is_symlink(), "Output already exists. Choose a new directory.")
    package = package.resolve(strict=True)
    require(not output.resolve().is_relative_to(package), "Choose an output directory outside the package.")
    cli = cli.resolve(strict=True)
    if from_source:
        require(cli.is_file(), "The source CLI path must refer to the shared launcher script.")
        cli_prefix = [sys.executable, "-I", "-S", "-B", str(cli), "weaving"]
    else:
        require(cli.is_file(), "The CLI path must refer to the installed executable.")
        cli_prefix = [str(cli)]
    with (package / "pyproject.toml").open("rb") as input_metadata:
        project = tomllib.load(input_metadata)["project"]
    require(project["name"] == "agent-domain-weaving", "The package root must be the weaving package.")
    source = package / FIXTURE
    original = source.read_bytes()
    threading = rb"(?m)(^\[THREADING\]\r?\n1=1\r?\n2=2\r?\n3=)3(?=\r?$)"
    treadling = rb"(?m)(^\[TREADLING\]\r?\n1=1\r?\n2=)2(?=\r?$)"
    threaded = numeric_edit(original, threading, b"1")
    rejected_matrix = drawdown(numeric_edit(threaded, treadling, b"1"))
    require([row[3] for row in rejected_matrix] == [1, 1, 1, 1] and repeated_longest(rejected_matrix) is None,
            "Independent calculation did not reproduce the unbounded face warp.")
    expected = numeric_edit(threaded, treadling, b"4")
    expected_matrix = drawdown(expected)
    longest = repeated_longest(expected_matrix)
    require(longest == 3, "Independent calculation did not reproduce the three-crossing limit.")

    output.mkdir()
    output = output.resolve()
    with TemporaryDirectory(prefix=".workspace-", dir=output) as state:
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}

        def invoke(*args, use_state=True):
            command = [*cli_prefix, *(["--state", str(state)] if use_state else []), *map(str, args)]
            result = subprocess.run(command, cwd=output, env=environment, shell=False, capture_output=True,
                                    encoding="utf-8", timeout=60, check=False)
            response = json.loads(result.stdout)
            require(isinstance(response, dict), "The CLI did not return a JSON object.")
            if result.returncode != 0 or response.get("ok") is not True:
                code = response.get("error", {}).get("code", "CLI_ERROR")
                raise WorkflowError(f"The {args[0]} command failed ({code}).")
            return response["result"]

        # Source checkouts do not need installed distribution metadata. The
        # capability card carries the selected source package's version.
        identity = invoke("capabilities" if from_source else "--version", use_state=False)
        require(identity["name"] == project["name"] and identity["version"] == project["version"],
                "The CLI version must match the supplied package root." if from_source else
                "The installed CLI version must match the supplied package root.")
        origin = invoke("import", "--input", source, "--sha256", digest(original), "--operation-id", "load")
        branch = invoke("rethread", "--ref", origin["ref"], "--end", 3, "--shaft", 1, "--operation-id", "thread")
        require(branch["sha256"] == digest(threaded), "The threading candidate bytes differ from the expected edit.")
        plan = invoke("search", "--ref", branch["ref"], "--choices", '{"2":[1,4]}', *POLICY_ARGS,
                      "--operation-id", "search")
        require(plan["input_ref"] == branch["ref"] and plan["sha256"] == branch["sha256"]
                and plan["policy"] == POLICY and plan["evaluated"] == 2
                and plan["passing"] == [{"edits": {"2": 4}, "changed_picks": 1, "changed_cells": 3, "longest_float": 3}]
                and plan["rejected"] == [{"edits": {"2": 1}, "first_violation": FACE_WARP_VIOLATION}],
                "Search did not reproduce the expected options and float violation.")
        head = invoke("inspect", "--draft", origin["draft_id"])
        require(head["ref"] == origin["ref"], "Search changed the committed revision.")

        selected = plan["passing"][0]["edits"]
        candidate = invoke("patch", "--ref", plan["input_ref"], "--edits", json.dumps(selected),
                           "--operation-id", "apply")
        require(candidate["sha256"] == digest(expected), "The selected candidate bytes differ from the expected edit.")
        matrix = invoke("derive", "--ref", candidate["ref"], "--operation-id", "drawdown")
        require(matrix["data"]["matrix"] == expected_matrix, "The CLI and independent drawdowns disagree.")
        proof = invoke("verify", "--ref", candidate["ref"], "--drawdown", matrix["artifact_id"], *POLICY_ARGS,
                       "--operation-id", "verify")
        report = proof["data"]
        require(proof["ref"] == candidate["ref"] and proof["sha256"] == candidate["sha256"]
                and report["policy"] == POLICY and report["passed"] is True and report["violations"] == []
                and all(item["unbound"] is False for item in report["runs"])
                and max(item["length"] for item in report["runs"]) == longest,
                "The selected candidate did not pass the expected float policy.")
        committed = invoke("commit", "--ref", candidate["ref"], "--evidence", proof["artifact_id"],
                           "--operation-id", "commit")
        head = invoke("inspect", "--draft", origin["draft_id"])
        require(head["ref"] == committed["ref"] and head["sha256"] == digest(expected),
                "The recorded head does not match the selected candidate.")
        edited_path = output / "edited.wif"
        report_path = output / "float-check.json"
        invoke("export", "--ref", committed["ref"], "--out", edited_path, "--operation-id", "export-wif")
        invoke("export", "--artifact", proof["artifact_id"], "--out", report_path, "--operation-id", "export-check")
    edited = edited_path.read_bytes()
    require(edited == expected and len(edited) == len(original) and source.read_bytes() == original,
            "Export altered bytes outside the two identified tokens or changed the source.")
    require(json.loads(report_path.read_text(encoding="ascii")) == proof, "The exported float report differs.")
    offsets = [index for index, (before, after) in enumerate(zip(original, edited)) if before != after]
    require(len(offsets) == 2, "Exactly two numeric bytes must change.")
    comparison_path = output / "byte-check.json"
    comparison = {
        "original_sha256": digest(original), "edited_sha256": digest(edited), "size_bytes": len(edited),
        "changed_bytes": [{"offset": index, "before": chr(original[index]), "after": chr(edited[index])}
                          for index in offsets],
        "independent_drawdown": expected_matrix, "independent_longest_float": longest,
    }
    comparison_path.write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")
    return {
        "domain": "weaving", "version": identity["version"], "ok": True,
        "before": {"fixture": FIXTURE.as_posix(), "warp_end": 3, "shaft": 3, "pick": 2, "treadle": 2},
        "after": {"warp_end": 3, "shaft": 1, "pick": 2, "treadle": 4, "max_float_crossings": longest,
                  "rejected_treadle": 1, "rejected_reason": "unbounded face warp float at end 4"},
        "checks": {"search_left_head_unchanged": True, "independent_drawdown_matches": True,
                   "float_policy_passed": True, "selected_candidate_committed": True,
                   "only_target_bytes_changed": True, "original_unchanged": True},
        "artifacts": [edited_path.name, report_path.name, comparison_path.name],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=absolute_path, help="absolute weaving package root")
    parser.add_argument("--out", required=True, type=absolute_path, help="absolute path to a new output directory")
    runner = parser.add_mutually_exclusive_group(required=True)
    runner.add_argument("--cli", type=absolute_path, help="absolute installed adp-weaving executable")
    runner.add_argument("--source-cli", type=absolute_path, help="absolute tools/source_cli.py launcher script")
    args = parser.parse_args()
    try:
        result = run(args.package, args.out, args.source_cli or args.cli, from_source=args.source_cli is not None)
    except WorkflowError as error:
        print(str(error), file=sys.stderr)
        return 1
    except FileExistsError:
        print("Output already exists. Choose a new directory.", file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, configparser.Error, subprocess.TimeoutExpired):
        print("The workflow could not read its inputs or validate the local CLI response.", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
