"""Machine-readable command line interface."""

import argparse
from importlib.resources import files
import json
from pathlib import Path
import sqlite3
import sys

from .audit import audit, verify_export
from .contract import QuiltError, parse_json
from .store import QuiltStore


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise QuiltError("invalid_arguments", message)


def parser():
    root = JsonParser(prog="adp-quilting", description="Audit and revise structured quilt pattern tables.")
    root.add_argument("--store", help="Path to a local SQLite file for stateful commands")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities", help="show the installed capability card")
    commands.add_parser("audit", help="recompute and compare the three tables").add_argument("pattern")
    commands.add_parser("verify-export", help="check an exported JSON bundle").add_argument("export_file")
    commands.add_parser("inspect", help="read the head or a saved object").add_argument("ref", nargs="?")
    commands.add_parser("status", help="read an operation receipt").add_argument("operation_id")
    for command, inputs in (
        ("init", ("pattern",)),
        ("propose", ("base", "size")),
        ("validate", ("candidate",)),
        ("select", ("candidate", "validation")),
        ("commit", ("candidate", "validation")),
        ("export", ("revision",)),
    ):
        child = commands.add_parser(command)
        child.add_argument("--operation-id", required=True)
        for name in inputs:
            child.add_argument(name)
    return root


def read_json(path):
    try:
        source = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
    except UnicodeError as exc:
        raise QuiltError("invalid_input", "Input must be UTF-8 JSON.", path=path) from exc
    return parse_json(source.removeprefix("\ufeff"))


def dispatch(args):
    options = vars(args).copy()
    command = options.pop("command")
    store_path = options.pop("store")
    if command == "capabilities":
        return parse_json(files("adp_quilting").joinpath("capabilities.json").read_text(encoding="utf-8"))
    if command == "audit":
        return audit(read_json(args.pattern))
    if command == "verify-export":
        return verify_export(read_json(args.export_file))
    if not store_path:
        raise QuiltError("store_required", "Provide --store PATH before the command.")
    store = QuiltStore(store_path)
    if command == "inspect":
        return store.inspect(args.ref)
    if command == "status":
        return store.status(args.operation_id)
    for name in ("pattern", "size"):
        if name in options:
            options[name] = read_json(options[name])
    return store.run(command, **options)


def main(argv=None):
    try:
        result = dispatch(parser().parse_args(argv))
    except QuiltError as exc:
        print(json.dumps({"error": exc.record}))
        return 2
    except (OSError, sqlite3.Error) as exc:
        print(json.dumps({"error": {"code": "local_io_error", "detail": str(exc)}}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
