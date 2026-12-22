"""Versioned JSON command line for the local migration workflow."""

import argparse
import json
import sqlite3
from importlib.resources import files

from . import __version__, migration
from .paths import absolute, check, overlap
from .store import Store

SCHEMA_VERSION = 1


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parser():
    cli = JsonParser(prog="adp-genealogy")
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities")
    for name in ("inspect", "baseline", "import", "preflight"):
        command = commands.add_parser(name)
        command.add_argument("--ged", required=True)
        command.add_argument("--media-root", required=True)
    commands.choices["preflight"].add_argument("--baseline", required=True)

    command = commands.add_parser("propose")
    command.add_argument("--revision", required=True)
    command.add_argument("--baseline", required=True)
    command.add_argument("--select", action="append", metavar="SLOT")

    commands.add_parser("validate").add_argument("--candidate", required=True)
    command = commands.add_parser("commit")
    command.add_argument("--candidate", required=True)
    command.add_argument("--validation", required=True)
    command.add_argument("--approve", required=True, metavar="CANDIDATE")

    command = commands.add_parser("export")
    command.add_argument("--revision", required=True)
    command.add_argument("--output", required=True)

    command = commands.add_parser("verify")
    command.add_argument("--artifact", required=True)
    command.add_argument("--folder")

    command = commands.add_parser("status")
    query = command.add_mutually_exclusive_group(required=True)
    query.add_argument("--ref")
    query.add_argument("--operation-id")

    for name in ("import", "propose", "validate", "commit", "export", "verify", "status"):
        commands.choices[name].add_argument("--store", required=True)
    for name in ("import", "propose", "validate", "commit", "export"):
        commands.choices[name].add_argument("--operation-id", required=True)
    return cli


def run(args):
    command = args.command
    if command == "capabilities":
        return json.loads(files("adp_genealogy").joinpath("capabilities.json").read_text(encoding="utf-8"))
    if command == "inspect":
        return migration.inspect(args.ged, args.media_root)
    if command == "baseline":
        return {"baseline": migration.baseline(args.ged, args.media_root)}
    if command == "preflight":
        return migration.preflight(args.ged, args.media_root, args.baseline)
    if command == "import" and any(overlap(args.store, path) for path in (args.ged, args.media_root)):
        raise ValueError("Store must be separate from source inputs")
    if command == "export" and overlap(args.store, args.output):
        raise ValueError("Store must be separate from the output directory")

    evidence = None
    if command == "propose":
        baseline_path = check(args.baseline)
        if overlap(args.store, baseline_path):
            raise ValueError("Store must be separate from the baseline document")
        evidence = json.loads(baseline_path.read_text(encoding="utf-8-sig"))

    store = Store(args.store, read_only=command in {"status", "verify"})
    try:
        if command == "status":
            return store.operation(args.operation_id) if args.operation_id else store.get(args.ref)
        if command == "verify":
            return migration.verify(store, args.artifact, args.folder)
        request = {key: value for key, value in vars(args).items() if key not in {"store", "operation_id"}}
        for key in {"ged", "media_root", "baseline", "output"} & request.keys():
            request[key] = str(absolute(request[key]))
        if command == "import":
            action = lambda: migration.import_source(store, args.ged, args.media_root)
        elif command == "propose":
            request["baseline_evidence_sha256"] = migration.digest_json(evidence)
            if args.select is not None:
                request["select"] = sorted(set(args.select))
            action = lambda: migration.propose(store, args.revision, evidence, args.select)
        elif command == "validate":
            action = lambda: migration.validate(store, args.candidate)
        elif command == "commit":
            if args.approve != args.candidate:
                raise ValueError("--approve must explicitly identify the exact candidate")
            action = lambda: migration.commit(store, args.candidate, args.validation)
        else:
            action = lambda: migration.export(store, args.revision, args.output)
        return store.run(args.operation_id, request, action)
    finally:
        store.db.close()


def main(argv=None):
    try:
        result = run(parser().parse_args(argv))
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": True, **result}, ensure_ascii=True))
        return 1 if result.get("valid") is False else 0
    except (OSError, ValueError, sqlite3.Error) as error:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(error)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
