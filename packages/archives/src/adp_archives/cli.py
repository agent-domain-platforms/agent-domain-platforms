"""Command line entry point with JSON responses."""

import argparse
import csv
import json
import sqlite3
from importlib.resources import files

from . import __version__
from .batch import image_reuse_review, read_batch, reconcile
from .bundle import export_bundle, verify_bundle
from .paths import ArchiveError, safe_path, separate, token
from .store import open_store
from .workflow import commit, import_batch, propose, propose_ocr, validate


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise ArchiveError(message)


def parser():
    root = JsonParser(prog="adp-archives")
    root.add_argument("--store", help="Local SQLite store outside the input and export directories")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities")
    commands.add_parser("import-batch").add_argument("--input", required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("--revision")
    audit.add_argument("--check-image-reuse", action="store_true",
                       help="Report identical image bytes assigned to different page IDs")
    proposal = commands.add_parser("propose")
    proposal.add_argument("--base", required=True)
    proposal.add_argument("--rework", required=True)
    proposal.add_argument("--remove", action="append", default=[], metavar="SCAN_ID")
    ocr = commands.add_parser("propose-ocr")
    ocr.add_argument("--base", required=True)
    ocr.add_argument("--corrections", required=True)
    commands.add_parser("validate").add_argument("--candidate", required=True)
    approval = commands.add_parser("commit")
    approval.add_argument("--candidate", required=True)
    approval.add_argument("--validation", required=True)
    for name in ("export", "verify-export"):
        command = commands.add_parser(name)
        command.add_argument("--revision", required=True)
        command.add_argument("--output", required=True)
    for name in ("import-batch", "propose", "propose-ocr", "validate", "commit", "export"):
        commands.choices[name].add_argument("--operation-id", required=True)
    commands.add_parser("status").add_argument("--operation-id")
    return root


def run(args):
    command = args.command
    if command == "capabilities":
        return json.loads(files("adp_archives").joinpath("capabilities.json").read_text(encoding="utf-8"))
    if not args.store:
        raise ArchiveError("--store is required before the command")
    store_path = safe_path(args.store)
    operation_id = getattr(args, "operation_id", None)
    if operation_id is not None:
        token(operation_id)
    if command == "import-batch":
        source = safe_path(args.input)
        separate(store_path, source)
        batch, blobs = read_batch(source)
        with open_store(store_path, initialize=True, write=True) as store:
            return import_batch(store, operation_id, source, batch, blobs)
    writes = command in {"propose", "propose-ocr", "validate", "commit", "export"}
    with open_store(store_path, write=writes) as store:
        if command == "status":
            result = {"head": store.head()}
            if operation_id is not None:
                result["receipt"] = store.receipt(operation_id)
            return result
        if command == "audit":
            ref = args.revision or store.head()
            revision = store.get(ref, "revision")
            state = revision["state"]
            result = {"revision": ref, "object": revision["object"], "report": reconcile(state)}
            if args.check_image_reuse:
                result["image_reuse_review"] = image_reuse_review(state)
            return result
        if command == "propose":
            source = safe_path(args.rework)
            separate(store_path, source)
            removals = [token(value) for value in args.remove]
            if len(set(removals)) != len(removals):
                raise ArchiveError("Repeated --remove scan ID")
            return propose(store, operation_id, args.base, source, removals)
        if command == "propose-ocr":
            source = safe_path(args.corrections)
            separate(store_path, source)
            return propose_ocr(store, operation_id, args.base, source)
        if command == "validate":
            return validate(store, operation_id, args.candidate)
        if command == "commit":
            return commit(store, operation_id, args.candidate, args.validation)
        output = safe_path(args.output)
        separate(store_path, output)
        for source in store.sources():
            separate(safe_path(source), output)
        if command == "export":
            return export_bundle(store, operation_id, args.revision, output)
        return verify_bundle(store, args.revision, output)


def main(argv=None):
    try:
        result = {"ok": True, **run(parser().parse_args(argv))}
        code = 0
    except (ArchiveError, UnicodeError, csv.Error, OSError, sqlite3.Error) as error:
        result = {"ok": False, "error": str(error)}
        code = 2
    print(json.dumps(result, ensure_ascii=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
