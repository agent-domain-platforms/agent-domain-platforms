# SPDX-License-Identifier: Apache-2.0
"""Machine-readable command entry points for the local domain store."""
import argparse
from importlib.resources import files
import json
from pathlib import Path
import sqlite3
import sys

from . import __version__
from .contract import ContractError, canonical, finite, identifier
from .cut_guide import normalize_gap
from .store import Store


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ContractError("INVALID_REQUEST", message)


def parser():
    cli = Parser(prog="adp-stained-glass")
    cli.add_argument("--store", type=Path, help="path to a reusable local project directory")
    cli.add_argument("--version", action="version", version=canonical({"name": "agent-domain-stained-glass", "version": __version__}))
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities", help="show this installed version's capability card")
    init = commands.add_parser("init", help="store an initial structured pattern and establish its revision")
    init.add_argument("--model", type=Path, required=True)
    inspect = commands.add_parser("inspect", help="read the head or a specific object reference")
    inspect.add_argument("--ref")
    scale = commands.add_parser("scale", help="create a uniform-scale candidate at the specified base revision")
    scale.add_argument("--base", required=True)
    scale.add_argument("--factor", type=float, required=True)
    move = commands.add_parser("move-seam", help="create a seam-move candidate using an absolute x in current model millimeters")
    move.add_argument("--base", required=True)
    move.add_argument("--seam", required=True)
    move.add_argument("--x", type=float, required=True)
    seam_range = commands.add_parser("seam-range", help="suggest a seam x that keeps the currently assigned materials")
    seam_range.add_argument("--base", metavar="REV", required=True)
    seam_range.add_argument("--seam", required=True)
    seam_range.add_argument("--material-max", action="append", required=True, metavar="MATERIAL=MM2")
    seam_range.add_argument("--target-x", type=float, help="preferred absolute x in mm, default the current seam")
    split = commands.add_parser("split-piece", help="propose one full-height vertical split of a two-rectangle revision")
    split.add_argument("--base", metavar="REV", required=True)
    split.add_argument("--piece", required=True)
    split.add_argument("--x", type=float, required=True, help="absolute split x coordinate in mm")
    split.add_argument("--left-id", required=True)
    split.add_argument("--right-id", required=True)
    split.add_argument("--seam-id", required=True)
    reassign = commands.add_parser("reassign-material", help="create a candidate changing one piece to an existing material")
    reassign.add_argument("--base", metavar="REV_OR_CAND", required=True)
    reassign.add_argument("--piece", required=True)
    reassign.add_argument("--material", required=True)
    validate = commands.add_parser("validate", help="validate an exact candidate and issue a receipt")
    validate.add_argument("--candidate", required=True)
    validate.add_argument("--material-max", action="append", default=[], metavar="MATERIAL=MM2")
    commit = commands.add_parser("commit", help="commit a candidate with matching passing validation and current base")
    commit.add_argument("--candidate", required=True)
    commit.add_argument("--validation", required=True)
    area = commands.add_parser("area", help="compute projected piece/material areas for a committed revision")
    area.add_argument("--ref", required=True)
    export = commands.add_parser("export", help="export and independently reread the current revision")
    export.add_argument("--ref", required=True)
    export.add_argument("--format", choices=("svg", "dxf"), required=True)
    cut_guide = commands.add_parser("export-cut-guide", help="export a separate verified SVG guide with a user-set shared-seam gap")
    cut_guide.add_argument("--ref", metavar="REV", required=True)
    cut_guide.add_argument("--gap-mm", metavar="G", required=True, type=normalize_gap,
                           help="total gap in mm, applied as half to each facing edge")
    strip_guide = commands.add_parser("export-strip-cut-guide", help="export a verified SVG guide for a committed three-strip panel")
    strip_guide.add_argument("--ref", metavar="REV", required=True)
    strip_guide.add_argument("--seam-gap", action="append", metavar="SEAM=MM", required=True,
                             help="total gap in mm, supplied once for each seam")
    for command in (init, scale, move, split, reassign, validate, commit, export, cut_guide, strip_guide):
        command.add_argument("--operation-id", required=True)
    pdf = commands.add_parser("inspect-pdf", help="read selected straight vector paths in a PDF without a project store")
    linework = commands.add_parser("inspect-linework", help="check a local PDF region for line connectivity and overlaps")
    for reader in (pdf, linework):
        reader.add_argument("--pdf", type=Path, required=True)
        reader.add_argument("--page", type=int, required=True, help="one-based page number")
        reader.add_argument("--region-mm", nargs=4, type=float, required=True, metavar=("X0", "Y0", "X1", "Y1"),
                            help="axis-aligned region in scaled page mm, measured from its lower-left corner")
        reader.add_argument("--scale", type=float, default=1.0,
                            help="caller-specified multiplier on PDF physical size, default 1")
    pdf.add_argument("--outline", metavar="CLOSED_ID", help="closed outline ID for the optional reference comparison")
    pdf.add_argument("--reference-mm", type=float, nargs=2, metavar=("WIDTH", "HEIGHT"),
                     help="caller-supplied comparison dimensions, with --outline")
    linework.add_argument("--near-mm", type=float, required=True, metavar="MM",
                          help="flag unconnected endpoints within this scaled-mm distance of another segment (0 disables)")
    status = commands.add_parser("status", help="read current head/artifact freshness or an immutable request receipt")
    status.add_argument("--operation-id")
    return cli


def read_model(path):
    def unique_pairs(pairs):
        output = {}
        for key, value in pairs:
            if key in output:
                raise ValueError(f"Duplicate JSON key {key!r}.")
            output[key] = value
        return output

    def reject_constant(token):
        raise ValueError(f"Invalid JSON number {token!r}.")

    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs,
                          parse_constant=reject_constant)
        canonical(data)  # Reject nonfinite values produced by exponent overflow.
        return data
    except OSError as exc:
        raise ContractError("INPUT_READ_FAILED", "Could not read the JSON input file.", path=str(path), reason=str(exc)) from exc
    except (ValueError, RecursionError) as exc:
        raise ContractError("INVALID_JSON", "Input is not a valid finite JSON document.", path=str(path), reason=str(exc)) from exc


def limits(values):
    result = {}
    for raw in values:
        key, separator, value = raw.partition("=")
        try:
            maximum = float(value)
        except ValueError:
            maximum = None
        if not separator or not identifier(key) or key in result or not finite(maximum) or maximum < 0:
            raise ContractError("INVALID_REQUEST", "Enter unique material limits as MATERIAL=nonnegative_finite_mm2.", value=raw)
        result[key] = maximum
    return result


def seam_gaps(values):
    result = {}
    for raw in values:
        seam, separator, gap = raw.partition("=")
        if not separator or not identifier(seam) or seam in result:
            raise ContractError("INVALID_CUT_GAP", "Enter unique seam gaps as SEAM=MM.", value=raw)
        result[seam] = normalize_gap(gap)
    return dict(sorted(result.items()))


def execute(args):
    values = vars(args).copy()
    command = values.pop("command").replace("-", "_")
    path = values.pop("store")
    if command == "capabilities":
        card = files("adp_stained_glass").joinpath("capability.json").read_text(encoding="utf-8")
        return {"ok": True, "result": json.loads(card)}
    if command == "inspect_pdf":
        from .pdf_preflight import inspect_pdf
        return {"ok": True, "result": inspect_pdf(**values)}
    if command == "inspect_linework":
        from .linework import inspect_linework
        return {"ok": True, "result": inspect_linework(**values)}
    if path is None:
        raise ContractError("INVALID_REQUEST", "Set --store to a local project directory before the command.")
    store = Store(path)
    if command in ("validate", "seam_range"):
        values["material_max"] = limits(values["material_max"])
    if command in ("inspect", "area", "status", "seam_range"):
        return {"ok": True, "result": store.read(command, **values)}
    operation_id = values.pop("operation_id")
    if command == "init":
        values["model"] = read_model(values["model"])
    if command == "export_strip_cut_guide":
        values["gap_mm_by_seam"] = seam_gaps(values.pop("seam_gap"))
    for field in ("x", "factor"):
        if field in values and not finite(values[field]):
            raise ContractError("INVALID_REQUEST", f"{field} must be finite.")
    return store.write(command, operation_id, **values)


def main(argv=None):
    try:
        response = execute(parser().parse_args(argv))
    except ContractError as exc:
        response = {"ok": False, "error": exc.error}
    except (OSError, sqlite3.Error) as exc:
        response = {"ok": False, "error": {"code": "LOCAL_IO_ERROR", "message": str(exc), "details": {"retryable": True}}}
    print(canonical(response))
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
