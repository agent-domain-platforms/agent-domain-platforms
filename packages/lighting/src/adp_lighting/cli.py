"""Versioned JSON command-line interface."""

import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from . import __version__, gdtf, workflow
from .free_slots import LAST_SLOT
from .inputs import FIELD_PROFILE, MA3_PROFILE, MAX_ARCHIVE, MAX_TABLE, MAX_UNIVERSE, InputError, integer, read_limited
from .reconcile import verify_csv
from .store import StateError, digest, open_store

OPERATION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError(message)


def arguments(argv):
    parser = JsonParser(prog="adp-lighting", description=__doc__)
    parser.add_argument("--store", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, *, write=False, refs=(), paths=()):
        subparser = commands.add_parser(name)
        if write:
            subparser.add_argument("--operation-id", required=True)
        for ref in refs:
            subparser.add_argument(f"--{ref}", required=True)
        for path in paths:
            subparser.add_argument(f"--{path}", type=Path, required=True)
        return subparser

    command("capabilities")
    mvr = command("import-mvr", write=True, paths=("file",))
    mvr.add_argument("--with-gdtf", action="store_true",
                     help="Check matched fixtures using their embedded GDTF 1.2 modes")
    patch = command("import-patch", write=True, paths=("file",))
    patch.add_argument("--profile", choices=(FIELD_PROFILE, MA3_PROFILE), default=FIELD_PROFILE,
                       help="Field CSV (default) or single-patch grandMA3 Patch2PDF CSV")
    command("inspect-gdtf", refs=("mode",), paths=("file",))
    propose = command("propose", write=True, refs=("design", "patch"))
    propose.add_argument("--base")
    propose.add_argument("--mapping", type=Path)
    command("validate", write=True, refs=("candidate",))
    command("compare-validations", refs=("before", "after"))
    command("explain-overlaps", refs=("validation",))
    command("audit-patch-identity", refs=("before", "after"))
    slots = command("suggest-free-slots", refs=("universe", "start", "width"))
    occupancy = slots.add_mutually_exclusive_group(required=True)
    occupancy.add_argument("--patch")
    occupancy.add_argument("--validation")
    command("commit", write=True, refs=("candidate", "validation"))
    command("export-review", write=True, refs=("validation",))
    command("export-csv", write=True, refs=("revision",))
    command("write-artifact", refs=("artifact",), paths=("output",))
    command("verify-csv", refs=("revision",), paths=("file",))
    command("status").add_argument("--operation-id")
    return parser.parse_args(argv)


def write_artifact(output: Path, data: bytes):
    if output.exists() or output.is_symlink():
        if output.is_symlink() or read_limited(output, len(data)) != data:
            raise StateError(f"Output already exists with different content: {output}")
        return
    temporary = tempfile.NamedTemporaryFile(dir=output.parent, delete=False)
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        try:
            os.link(temporary_path, output)
        except FileExistsError:
            if output.is_symlink() or read_limited(output, len(data)) != data:
                raise StateError(f"Output already exists with different content: {output}")
    finally:
        temporary_path.unlink(missing_ok=True)


def mutation(args):
    match args.command:
        case "import-mvr" | "import-patch":
            design = args.command == "import-mvr"
            kind = "design" if design else "patch"
            data = read_limited(args.file, MAX_ARCHIVE if design else MAX_TABLE)
            options = {}
            if design and args.with_gdtf:
                options["with_gdtf"] = True
            elif not design and args.profile != FIELD_PROFILE:
                options["profile"] = args.profile
            return {"sha256": digest(data), **options}, lambda store: workflow.import_source(
                store, kind, data, **options
            )
        case "propose":
            data = read_limited(args.mapping, MAX_TABLE) if args.mapping else b"{}"
            payload = {
                "design": args.design, "patch": args.patch, "base": args.base,
                "mapping_sha256": digest(data),
            }
            return payload, lambda store: workflow.propose(
                store, args.design, args.patch, args.base, data
            )
        case "validate":
            return {"candidate": args.candidate}, lambda store: workflow.validate(store, args.candidate)
        case "commit":
            return {"candidate": args.candidate, "validation": args.validation}, (
                lambda store: workflow.commit(store, args.candidate, args.validation)
            )
        case "export-review":
            return {"validation": args.validation}, lambda store: workflow.export(
                store, args.validation, review=True
            )
        case "export-csv":
            return {"revision": args.revision}, lambda store: workflow.export(
                store, args.revision, review=False
            )
        case _:
            raise StateError(f"Unsupported operation: {args.command}")


def execute(args):
    if args.command == "capabilities":
        card = files("adp_lighting").joinpath("capabilities.json").read_text(encoding="utf-8")
        return {"ok": True, **json.loads(card)}
    if args.command == "inspect-gdtf":
        return {"ok": True, **gdtf.inspect(read_limited(args.file, gdtf.MAX_GDTF), args.mode)}
    if args.store is None:
        raise InputError("--store is required before the command")
    operation_id = getattr(args, "operation_id", None)
    if operation_id is not None and not OPERATION_ID.fullmatch(operation_id):
        raise InputError("Invalid operation ID")

    match args.command:
        case "suggest-free-slots":
            universe = integer(args.universe, 1, MAX_UNIVERSE, "universe")
            start = integer(args.start, 1, LAST_SLOT, "start")
            width = integer(args.width, 1, LAST_SLOT, "width")
            with open_store(args.store) as store:
                return {"ok": True, **workflow.suggest_free_slots(
                    store, universe, start, width, patch=args.patch, validation=args.validation
                )}
        case "compare-validations":
            with open_store(args.store) as store:
                return {"ok": True, **workflow.compare_validations(store, args.before, args.after)}
        case "explain-overlaps":
            with open_store(args.store) as store:
                return {"ok": True, **workflow.explain_validation_overlaps(store, args.validation)}
        case "audit-patch-identity":
            with open_store(args.store) as store:
                return {"ok": True, **workflow.audit_patch_identity(store, args.before, args.after)}
        case "status":
            with open_store(args.store) as store:
                result = {"ok": True, "head": store.head()}
                if operation_id is not None:
                    result["receipt"] = store.status(operation_id)
                return result
        case "write-artifact":
            with open_store(args.store) as store:
                artifact = store.get(args.artifact, "artifact")
            content = artifact["content"].encode("utf-8")
            if digest(content) != artifact["sha256"]:
                raise StateError("Stored artifact checksum mismatch")
            write_artifact(args.output, content)
            return {"ok": True, "artifact": args.artifact, "sha256": artifact["sha256"],
                    "output": str(args.output)}
        case "verify-csv":
            with open_store(args.store) as store:
                revision = store.get(args.revision, "revision")
            data = read_limited(args.file, 32 * 1024 * 1024)
            count = verify_csv(data, revision["rows"])
            return {"ok": True, "revision": args.revision, "rows": count, "sha256": digest(data)}
        case _:
            payload, apply = mutation(args)
            with open_store(args.store, create=True) as store:
                return store.mutate(operation_id, args.command, payload, apply)


def main(argv=None):
    try:
        result = execute(arguments(argv))
    except (InputError, StateError, OSError, sqlite3.Error) as error:
        result = {"ok": False, "error": str(error)}
    print(json.dumps({"schema_version": 1, "version": __version__, **result}, sort_keys=True))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
