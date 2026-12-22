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
from .state import Workspace, RequestError, encoded, failure, preflight, source_bytes, success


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

    preview = commands.add_parser("preview-direct-tie", help="analyze simultaneous treadles on a four-shaft direct tie-up")
    preview.add_argument("--input", type=Path, required=True)
    preview.add_argument("--expected-lifts", help="optional JSON array of active shaft lists in pick order")
    preview.add_argument("--max-float", type=int, help="maximum float length in crossings")
    preview.add_argument("--periodic-ends", action="store_true")
    preview.add_argument("--periodic-picks", action="store_true")

    compare = commands.add_parser("compare-edits", help="check that a WIF export contains exactly the approved edits")
    compare.add_argument("--original", type=Path, required=True)
    compare.add_argument("--exported", type=Path, required=True)
    compare.add_argument("--allowed-edits", required=True, help="JSON array of section, index and value objects")

    import_command = commands.add_parser("import", help="import as an immutable revision")
    import_command.add_argument("--input", type=Path, required=True)
    import_command.add_argument("--sha256", help="optional expected source digest")

    patch = commands.add_parser("patch", help="edit treadling from the head or a current candidate")
    patch.add_argument("--ref", required=True)
    patch.add_argument("--edits", required=True, help='JSON object such as {"4":4} (one-based picks and treadles)')

    search = commands.add_parser("search", help="rank allowed treadling alternatives under a float limit")
    search.add_argument("--ref", required=True)
    search.add_argument("--choices", required=True, help='JSON picks to allowed treadles, such as {"2":[1,4]} (one-based)')
    search.add_argument("--max-float", required=True, type=int, help="maximum float length in crossings")
    search.add_argument("--periodic-ends", action="store_true")
    search.add_argument("--periodic-picks", action="store_true")
    search.add_argument("--protect", help="JSON array of one-based [pick, warp end] pairs to preserve")

    rethread = commands.add_parser("rethread", help="change the shaft of one warp end from the head or a current candidate")
    rethread.add_argument("--ref", required=True)
    rethread.add_argument("--end", type=int, required=True, help="existing warp end (one-based)")
    rethread.add_argument("--shaft", type=int, required=True, help="existing target shaft (one-based)")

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
    for command in (import_command, patch, search, rethread, derive, verify, commit, export, status):
        command.add_argument("--operation-id", required=True)
    return parser


def _parse_pick_map(source: str, error_code: str, message: str) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RequestError("DUPLICATE_EDIT", "A pick appears more than once in the edits.", pick=key)
            result[key] = value
        return result

    try:
        values = json.loads(source, object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        if isinstance(error, RequestError):
            raise
        raise RequestError(error_code, message) from None
    if not isinstance(values, dict) or any(not re.fullmatch(r"[1-9][0-9]{0,8}", pick) for pick in values):
        raise RequestError(error_code, message)
    return values


def _parse_edits(source: str) -> dict:
    message = "Provide edits as a JSON object of positive pick keys and integer treadles."
    edits = _parse_pick_map(source, "INVALID_EDITS", message)
    if any(type(treadle) is not int for treadle in edits.values()):
        raise RequestError("INVALID_EDITS", message)
    return edits


def _parse_choices(source: str) -> dict:
    message = "Provide choices as a JSON object of positive pick keys and integer treadle arrays."
    choices = _parse_pick_map(source, "INVALID_SEARCH_CHOICES", message)
    if any(not isinstance(options, list) or any(type(treadle) is not int for treadle in options)
           for options in choices.values()):
        raise RequestError("INVALID_SEARCH_CHOICES", message)
    return choices


def _parse_protected_crossings(source: str) -> tuple[tuple[int, int], ...]:
    message = "Provide a JSON array of one-based [pick, warp end] pairs."
    try:
        positions = json.loads(source)
    except (ValueError, RecursionError):
        raise RequestError("INVALID_PROTECTED_CROSSINGS", message) from None
    if not isinstance(positions, list) or any(
        not isinstance(pair, list) or len(pair) != 2 or any(type(index) is not int for index in pair)
        for pair in positions
    ):
        raise RequestError("INVALID_PROTECTED_CROSSINGS", message)
    return tuple(sorted((pick, end) for pick, end in positions))


def _parse_allowed_edits(source: str):
    def unique_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate edit field")
        return fields

    try:
        return json.loads(source, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise RequestError("INVALID_ALLOWED_EDITS", "Use a JSON array of edit objects with unique fields.") from None


def _execute(args):
    if args.version:
        return success({"name": "agent-domain-weaving", "version": version("agent-domain-weaving"), "profile": wif.PROFILE_VERSION})
    if args.command == "capabilities":
        return success(json.loads(files("agent_domain_weaving").joinpath("capability.json").read_text(encoding="utf-8")))
    if args.command is None:
        raise RequestError("COMMAND_REQUIRED", "Choose a command. Use --help to see options.")
    if args.command == "inspect" and args.input is not None:
        return success(preflight(str(args.input)))
    if args.command == "preview-direct-tie":
        expected = None
        if args.expected_lifts is not None:
            try:
                expected = json.loads(args.expected_lifts)
            except (ValueError, RecursionError):
                raise RequestError("INVALID_EXPECTED_LIFTS", "Supply a JSON array of shaft lists.") from None
            if not isinstance(expected, list):
                raise RequestError("INVALID_EXPECTED_LIFTS", "Supply a JSON array of shaft lists.")
        return success(wif.preview_direct_tie(
            source_bytes(str(args.input)), periodic_ends=args.periodic_ends,
            periodic_picks=args.periodic_picks, max_float=args.max_float, expected_lifts=expected,
        ))
    if args.command == "compare-edits":
        edits = _parse_allowed_edits(args.allowed_edits)
        original = wif.load(source_bytes(str(args.original)))
        return success(wif.compare_edits(original, source_bytes(str(args.exported)), edits))
    if args.state is None:
        raise RequestError("WORKSPACE_REQUIRED", "Pass --state DIR before the command.")

    request = {key: value for key, value in vars(args).items() if key not in {"state", "command", "operation_id", "version"}}
    if args.command == "import":
        request["input_path"] = str(request.pop("input").resolve())
        if request["sha256"] is not None and not re.fullmatch(r"[0-9a-f]{64}", request["sha256"]):
            raise RequestError("INVALID_SHA256", "Expected a lowercase 64-digit SHA-256 value.")
    if args.command == "patch":
        request["edits"] = _parse_edits(request["edits"])
    if args.command == "search":
        request["choices"] = _parse_choices(request["choices"])
        protect = request.pop("protect")
        if protect is not None:
            positions = _parse_protected_crossings(protect)
            # An empty list must retain the fingerprint of existing search receipts.
            if positions:
                request["protected"] = positions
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
