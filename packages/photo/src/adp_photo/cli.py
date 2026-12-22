"""Versioned JSON CLI for local photo reconciliation."""

import argparse
import csv
from importlib.resources import files
import json
import sqlite3

from . import __version__
from .filenames import match_filenames
from .files import PhotoError
from .workflow import run


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise PhotoError("invalid_arguments", message)


def parser():
    cli = Parser(prog="adp-photo", description=__doc__)
    cli.add_argument("--workspace", help="Local state and delivery directory outside the source tree")
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities")
    filenames = commands.add_parser("match-filenames", help="Find RAW candidates by filename and scope")
    filenames.add_argument("--root", required=True)
    filenames.add_argument("--scopes", required=True)
    filenames.add_argument("--selections", action="append", required=True)

    def add(name, required=(), *, mutation=False, method=None):
        command = commands.add_parser(name)
        command.set_defaults(method=method or name)
        for option in required:
            command.add_argument(f"--{option}", required=True)
        if mutation:
            command.add_argument("--operation-id", required=True)
        return command

    add("import", ("root", "before", "after", "mapping", "xmp"), mutation=True, method="import_inputs")
    add("propose", ("source",), mutation=True)
    add("validate", ("candidate",), mutation=True)
    add("commit", ("candidate", "validation"), mutation=True).add_argument(
        "--accept-unresolved", action="store_true"
    )
    add("export", ("revision",), mutation=True)
    add("verify", ("revision",)).add_argument("--folder")
    add("status").add_argument("--operation-id")
    return cli


def main(argv=None):
    try:
        arguments = vars(parser().parse_args(argv))
        command = arguments.pop("command")
        if command == "capabilities":
            result = json.loads(files("adp_photo").joinpath("capabilities.json").read_text("utf-8"))
        elif command == "match-filenames":
            arguments.pop("workspace")
            result = match_filenames(**arguments)
        else:
            workspace = arguments.pop("workspace")
            if not workspace:
                raise PhotoError("invalid_arguments", "--workspace is required")
            method = arguments.pop("method")
            operation_id = arguments.pop("operation_id", None)
            if command == "status":
                arguments["operation_id"] = operation_id
                operation_id = None
            result = run(workspace, method, arguments, operation_id)
        print(json.dumps({"ok": True, **result}, sort_keys=True))
        return 0
    except (PhotoError, OSError, UnicodeError, csv.Error, sqlite3.Error) as error:
        code = error.code if isinstance(error, PhotoError) else "input_or_storage_error"
        print(json.dumps({"ok": False, "error": {"code": code, "message": str(error)}}))
        return 2
