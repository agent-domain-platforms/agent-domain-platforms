"""Review renamed JPEG selections against a supplied export log, without opening media."""

import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys


SELECT = ("session_id", "filename")
MAPPING = ("session_id", "selection_id", "asset_id", "jpeg", "raw")
LEDGER = (*SELECT, *MAPPING[1:])
RAW = {".arw", ".cr2", ".cr3", ".dng", ".nef", ".raf", ".rw2"}
JPEG = {".jpg", ".jpeg"}
RESERVED = re.compile(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", re.I)
DEMO_SELECTIONS = """session_id,filename
A,Portrait-07.jpg
B,Portrait-07.jpg
A,Album-12.jpeg
A,IMG_0099.jpg
"""
DEMO_LEDGER = """session_id,filename,selection_id,asset_id,jpeg,raw
A,Portrait-07.jpg,proof7,asset42,A/proofs/DSC_0042.jpg,A/raw/DSC_0042.nef
B,Portrait-07.jpg,proof8,asset42,B/proofs/DSC_0042.jpg,B/raw/DSC_0042.nef
A,Album-12.jpeg,proof9,asset43,A/proofs/DSC_0043.jpg,A/raw/DSC_0043.nef
A,Album-12.jpeg,proof10,asset44,A/proofs/DSC_0044.jpg,A/raw/DSC_0044.nef
"""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid_arguments")


def read_csv(path):
    # Check only the two caller-supplied local CSVs. Never resolve media references.
    if (path is None or ".." in path.parts or path.suffix.lower() != ".csv"
            or path.anchor.startswith(("//", "\\\\")) or (path.drive and not path.is_absolute())
            or ":" in path.as_posix()[len(path.drive):]):
        raise ValueError("unsafe_csv_path")
    path = path.absolute()
    for component in (*reversed(path.parents), path):
        info = component.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("unsafe_csv_path")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("unsafe_csv_path")
    return path.read_text(encoding="utf-8-sig")


def check_reference(value, extensions, *, basename=False):
    parts = value.split("/")
    if (basename and len(parts) != 1) or any(
        not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}", part)
        or part.endswith(".") or RESERVED.fullmatch(part.split(".", 1)[0])
        for part in parts
    ):
        raise ValueError("unsafe_reference")
    if PurePosixPath(value).suffix.lower() not in extensions:
        raise ValueError("unsupported_extension")


def table(data, header):
    reader = csv.reader(io.StringIO(data, newline=""), strict=True)
    if tuple(next(reader, ())) != header:
        raise ValueError("invalid_header")
    seen = set()
    for values in reader:
        row = tuple(values)
        if len(row) != len(header) or not all(row) or row in seen:
            raise ValueError("invalid_or_duplicate_row")
        seen.add(row)
        fields = dict(zip(header, row, strict=True))
        for column in ("session_id", "asset_id", "selection_id"):
            if column in fields:
                identifier = fields[column]
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", identifier) or RESERVED.fullmatch(identifier):
                    raise ValueError("invalid_identifier")
        check_reference(fields["filename"], JPEG, basename=True)
        yield fields
    if not seen:
        raise ValueError("empty_table")


def review(selections, ledger):
    by_name = defaultdict(list)
    assets = {}
    owners = {}
    aliases = {}
    sessions = {}
    paths = {}
    folders = set()
    for row in table(ledger, LEDGER):
        session = row["session_id"]
        identity = (session, row["asset_id"])
        pair = (row["jpeg"], row["raw"])
        check_reference(row["jpeg"], JPEG)
        check_reference(row["raw"], RAW)
        if sessions.setdefault(session.lower(), session) != session:
            raise ValueError("session_case_conflict")
        folded = (session, row["asset_id"].lower())
        if assets.setdefault(folded, (identity, pair)) != (identity, pair):
            raise ValueError("conflicting_asset")
        for path in pair:
            if path.lower() in folders:
                raise ValueError("media_directory_conflict")
            if owners.setdefault(path.lower(), identity) != identity:
                raise ValueError("conflicting_owner")
            media = PurePosixPath(path)
            for parent in media.parents:
                if parent.as_posix().lower() in owners:
                    raise ValueError("media_directory_conflict")
                folders.add(parent.as_posix().lower())
            for component in (media, *media.parents):
                spelling = component.as_posix()
                if paths.setdefault(spelling.lower(), spelling) != spelling:
                    raise ValueError("path_case_conflict")
        alias = (session, row["selection_id"])
        if aliases.setdefault(alias, identity) != identity:
            raise ValueError("conflicting_alias")
        by_name[session, row["filename"].lower()].append(row)

    results = []
    claims = Counter()
    for selection in table(selections, SELECT):
        key = selection["session_id"], selection["filename"].lower()
        candidates = by_name.get(key, [])
        if not candidates:
            status = "no_evidence"
        elif len(candidates) > 1:
            status = "ambiguous"
        else:
            status = "unique"
            claims[key[0], candidates[0]["asset_id"]] += 1
        results.append({**selection, "status": status, "candidates": candidates})

    mapping = []
    for result in results:
        if result["status"] != "unique":
            continue
        candidate = result["candidates"][0]
        if claims[candidate["session_id"], candidate["asset_id"]] > 1:
            result["status"] = "conflict"
        else:
            mapping.append({column: candidate[column] for column in MAPPING})
    counts = Counter(row["status"] for row in results)
    complete = len(mapping) == len(results)
    return {
        "ok": complete, "rows": results, "counts": dict(counts),
        "review_mapping": mapping if complete else None,
    }


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--selections", type=Path)
    parser.add_argument("--ledger", type=Path)
    try:
        args = parser.parse_args(argv)
        if args.demo and args.selections is None and args.ledger is None:
            result = review(DEMO_SELECTIONS, DEMO_LEDGER)
        elif not args.demo and args.selections and args.ledger:
            result = review(read_csv(args.selections), read_csv(args.ledger))
        else:
            raise ValueError("invalid_arguments")
    except (OSError, csv.Error, UnicodeError):
        result = {"ok": False, "error": "unreadable_input"}
    except ValueError as exc:
        result = {"ok": False, "error": str(exc)}
    print(json.dumps(result, sort_keys=True))
    if "error" in result:
        return 2
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
