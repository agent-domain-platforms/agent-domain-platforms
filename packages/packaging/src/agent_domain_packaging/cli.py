# SPDX-License-Identifier: Apache-2.0
"""One JSON response per CLI invocation, with errors on the same channel."""

import argparse
import json
import math
import sqlite3
import sys
from importlib.resources import files
from pathlib import Path

from .approval import audit_sku_ean13, read_approval
from .font_comparison import compare_font_sizes
from .sheet_layout import check_sheet_layout
from .state import Rejected, Store, digest


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise Rejected("INVALID_ARGUMENT", message)


def finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError("Use a finite numeric value")
    return number


def parser():
    root = JsonParser(prog="adp-packaging", description="Composable local label operations")
    root.add_argument("--state", type=Path, help="Directory for one label job")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("describe", help="Return package capabilities without opening state")
    status = commands.add_parser("status", help="Query job state or a recorded operation receipt")
    status.add_argument("--operation-id")
    inspect = commands.add_parser("inspect", help="Read the current or a named historical revision")
    inspect.add_argument("--revision")
    init = commands.add_parser("init", help="Import one editable SVG plus approval specification")
    init.add_argument("--svg", type=Path, required=True)
    init.add_argument("--spec", type=Path, required=True)
    derive = commands.add_parser("derive-sku", help="Derive an unconfirmed SKU candidate from a label template")
    derive.add_argument("--svg", type=Path, required=True, help="Readonly canonical SVG template")
    derive.add_argument("--spec", type=Path, required=True, help="External ApprovalSpec for exactly this SKU")
    derive.add_argument("--sku", required=True, help="Expected SKU identifier, matched against ApprovalSpec")
    audit = commands.add_parser("audit-sku-ean13", help="Check two ApprovalSpecs for a shared EAN-13")
    audit.add_argument("--spec", type=Path, action="append", required=True,
                       help="Repeat for each of two distinct SKU ApprovalSpec v1 JSON files")
    sheet = commands.add_parser("check-sheet-layout", help="Check clipping and overlap for a declared label sheet grid")
    sheet.add_argument("--spec", type=Path, required=True, help="Read-only sheet layout JSON in millimetres")
    patch = commands.add_parser("patch", help="Change text, position, or font size in one named copy field")
    patch.add_argument("--base-revision", required=True)
    patch.add_argument("--field", required=True)
    patch.add_argument("--text")
    patch.add_argument("--x", type=finite)
    patch.add_argument("--y", type=finite)
    patch.add_argument("--font-size-mm", type=finite, help="Effective font size in page millimetres")
    compare = commands.add_parser("compare-font-sizes", help="Evaluate proof sizes against one revision without editing the job")
    compare.add_argument("--revision", required=True)
    compare.add_argument("--field", required=True, help="Declared editable copy field")
    compare.add_argument("--font-size-mm", type=finite, action="append", required=True,
                         help="Repeat for each effective font size in page millimetres")
    compare.add_argument("--out", type=Path, required=True, help="Separate directory for the result and passing proofs")
    export = commands.add_parser("export", help="Render the current revision to an immutable PDF artifact")
    validate = commands.add_parser("validate", help="Compare source and exported PDF with the approval specification")
    validate.add_argument("--artifact", required=True)
    commit = commands.add_parser("commit", help="Confirm a current revision using its passing validation")
    commit.add_argument("--validation", required=True)
    discard = commands.add_parser("discard", help="Return to the last committed revision")
    for command in (export, validate, commit, discard):
        command.add_argument("--revision", required=True)
    for command in (init, derive, patch, export, validate, commit, discard):
        command.add_argument("--operation-id", required=True)
    return root


def input_files(args):
    if args.svg.stat().st_size > 1_000_000:
        raise Rejected("UNSUPPORTED_INPUT", f"{args.svg.name} exceeds the 1000000-byte input limit")
    try:
        _, spec = read_approval(args.spec)
    except ValueError as exc:
        raise Rejected("UNSUPPORTED_INPUT", str(exc)) from exc
    return args.svg.read_bytes(), spec


def dispatch(args):
    if args.command == "describe":
        card = files("agent_domain_packaging").joinpath("capability.json")
        return {"ok": True, "result": json.loads(card.read_text(encoding="utf-8"))}
    if args.command == "audit-sku-ean13":
        if args.state is not None:
            raise Rejected("INVALID_ARGUMENT", "Run audit-sku-ean13 with approval files only, without --state")
        return {"ok": True, "result": audit_sku_ean13(args.spec)}
    if args.command == "check-sheet-layout":
        if args.state is not None:
            raise Rejected("INVALID_ARGUMENT", "Run check-sheet-layout with one sheet spec, without --state")
        return {"ok": True, "result": check_sheet_layout(args.spec)}
    if args.state is None:
        raise Rejected("INVALID_ARGUMENT", "Pass --state DIRECTORY before the command")
    store = Store(args.state)
    if args.command == "inspect":
        return {"ok": True, "result": store.inspect(args.revision)}
    if args.command == "status":
        return {"ok": True, "result": store.status(args.operation_id)}
    if args.command == "compare-font-sizes":
        result = compare_font_sizes(store, args.revision, args.field, args.font_size_mm, args.out)
        return {"ok": True, "result": result}
    if args.command in ("init", "derive-sku"):
        svg, spec = input_files(args)
        request = {"svg_sha256": digest(svg), "spec": spec}
        if args.command == "derive-sku":
            request["sku"] = args.sku
            action = lambda db: store.derive_sku(db, svg, spec, args.sku)
        else:
            action = lambda db: store.init(db, svg, spec)
    elif args.command == "patch":
        request = {"base_revision": args.base_revision, "field": args.field,
                   "text": args.text, "x": args.x, "y": args.y}
        # Preserve the alpha.1 fingerprint and receipts when no size was requested.
        if args.font_size_mm is not None:
            request["font_size_mm"] = args.font_size_mm
        action = lambda db: store.patch(db, **request)
    elif args.command == "validate":
        request = {"revision": args.revision, "artifact_id": args.artifact}
        action = lambda db: store.validate(db, **request)
    elif args.command == "commit":
        request = {"revision": args.revision, "validation_id": args.validation}
        action = lambda db: store.commit(db, **request)
    else:
        request = {"revision": args.revision}
        revision_action = store.export if args.command == "export" else store.discard
        action = lambda db: revision_action(db, **request)

    response = store.run(args.operation_id, args.command, request, action)
    if args.command == "export" and response["ok"]:
        try:
            store.materialize(response["result"]["artifact"])
        except (OSError, Rejected) as exc:
            details = exc.error if isinstance(exc, Rejected) else {"code": "ARTIFACT_DELIVERY_FAILED", "message": str(exc)}
            return {"ok": False, "operation_id": args.operation_id, "receipt_available": True, "error": details}
    return response


def main(argv=None):
    try:
        response = dispatch(parser().parse_args(argv))
    except Rejected as exc:
        response = {"ok": False, "error": exc.error}
    except (OSError, sqlite3.Error, ValueError) as exc:
        response = {"ok": False, "error": {"code": "EXECUTION_ERROR", "message": str(exc)}}
    except Exception as exc:
        response = {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": str(exc)}}
    # ASCII escaping keeps the JSON contract stable on non-UTF-8 terminals.
    print(json.dumps(response, allow_nan=False, ensure_ascii=True), file=sys.stdout)
    return 0 if response["ok"] else 2
