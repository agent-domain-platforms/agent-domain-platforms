"""JSON command-line interface for local weaving workspaces."""
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import argparse
from importlib.metadata import version
from importlib.resources import files
import json
from pathlib import Path
import re
import sqlite3

from . import wif
from .state import Workspace, RequestError, encoded, failure, preflight, success


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise RequestError("INVALID_ARGUMENTS", message)


def _parser():
    parser = JsonParser(prog="adp-weaving", description=__doc__)
    parser.add_argument("--state", type=Path, help="local workspace directory")
    parser.add_argument("--version", action="store_true", help="show package and profile version as JSON")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("capabilities", help="return the versioned capability card")

    inspect = commands.add_parser("inspect", help="inspect a WIF input, revision, candidate or draft head")
    target = inspect.add_mutually_exclusive_group(required=True)
    target.add_argument("--input", type=Path)
    target.add_argument("--ref")
    target.add_argument("--draft")

    import_command = commands.add_parser("import", help="import as an immutable revision")
    import_command.add_argument("--input", type=Path, required=True)
    import_command.add_argument("--sha256", help="optional expected source digest")

    patch = commands.add_parser("patch", help="edit treadling from the head or a current candidate")
    patch.add_argument("--ref", required=True)
    patch.add_argument("--edits", required=True, help='JSON object such as {"4":4} (one-based picks and treadles)')

    rethread = commands.add_parser("rethread", help="change the shaft of one warp end from the head or a current candidate")
    rethread.add_argument("--ref", required=True)
    rethread.add_argument("--end", type=int, required=True, help="existing warp end (one-based)")
    rethread.add_argument("--shaft", type=int, required=True, help="target shaft (1-4)")

    derive = commands.add_parser("derive", help="persist the drawdown of an exact revision or candidate")
    derive.add_argument("--ref", required=True)

    artifact = commands.add_parser("artifact", help="read a persisted drawdown or verification report")
    artifact.add_argument("--artifact", required=True)

    verify = commands.add_parser("verify", help="persist a float report tied to this exact revision or candidate")
    verify.add_argument("--ref", required=True)
    verify.add_argument("--drawdown", help="optional existing drawdown artifact for this reference")
    verify.add_argument("--max-float", type=int, help="maximum float length in crossings")
    verify.add_argument("--periodic-ends", action="store_true")
    verify.add_argument("--periodic-picks", action="store_true")

    commit = commands.add_parser("commit", help="commit a verified candidate whose base is still the head")
    commit.add_argument("--ref", required=True)
    commit.add_argument("--evidence", required=True)

    export = commands.add_parser("export", help="write a committed WIF or a JSON artifact to a new path")
    target = export.add_mutually_exclusive_group(required=True)
    target.add_argument("--ref")
    target.add_argument("--artifact")
    export.add_argument("--out", type=Path, required=True)

    status = commands.add_parser("status", help="read the receipt of an operation ID")
    for command in (import_command, patch, rethread, derive, verify, commit, export, status):
        command.add_argument("--operation-id", required=True)
    return parser


def _parse_edits(source: str) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RequestError("DUPLICATE_EDIT", "A pick appears more than once in the edits.", pick=key)
            result[key] = value
        return result

    try:
        edits = json.loads(source, object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        if isinstance(error, RequestError):
            raise
        raise RequestError("INVALID_EDITS", "Provide edits as a JSON object of positive pick keys and integer treadles.") from None
    if not isinstance(edits, dict) or any(not re.fullmatch(r"[1-9][0-9]{0,8}", pick) or type(treadle) is not int for pick, treadle in edits.items()):
        raise RequestError("INVALID_EDITS", "Provide edits as a JSON object of positive pick keys and integer treadles.")
    return edits


def _execute(args):
    if args.version:
        return success({"name": "agent-domain-weaving", "version": version("agent-domain-weaving"), "profile": wif.PROFILE_VERSION})
    if args.command == "capabilities":
        return success(json.loads(files("agent_domain_weaving").joinpath("capability.json").read_text(encoding="utf-8")))
    if args.command is None:
        raise RequestError("COMMAND_REQUIRED", "Choose a command. Use --help to see options.")
    if args.command == "inspect" and args.input is not None:
        return success(preflight(str(args.input)))
    if args.state is None:
        raise RequestError("WORKSPACE_REQUIRED", "Pass --state DIR before the command.")

    request = {key: value for key, value in vars(args).items() if key not in {"state", "command", "operation_id", "version"}}
    if args.command == "import":
        request["input_path"] = str(request.pop("input").resolve())
        if request["sha256"] is not None and not re.fullmatch(r"[0-9a-f]{64}", request["sha256"]):
            raise RequestError("INVALID_SHA256", "Expected a lowercase 64-digit SHA-256 value.")
    if args.command == "patch":
        request["edits"] = _parse_edits(request["edits"])
    if args.command == "export":
        output = request["out"]
        request["out"] = str(output.parent.resolve() / output.name)

    workspace = Workspace(args.state)
    try:
        if args.command == "inspect":
            return success(workspace.inspect(args.ref, args.draft))
        if args.command == "artifact":
            return success(workspace.artifact(args.artifact))
        if args.command == "status":
            return success(workspace.status(args.operation_id))
        return workspace.run(args.operation_id, args.command, request)
    finally:
        workspace.close()


def main(argv=None):
    try:
        response = _execute(_parser().parse_args(argv))
    except (RequestError, wif.Rejected) as error:
        response = failure(error)
    except sqlite3.Error as error:
        response = failure(RequestError("WORKSPACE_IO_ERROR", str(error)))
    except OSError as error:
        response = failure(RequestError("FILE_IO_ERROR", str(error)))
    print(encoded(response))
    return 0 if response["ok"] else 2
