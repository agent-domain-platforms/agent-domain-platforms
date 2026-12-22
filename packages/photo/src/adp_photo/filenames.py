"""Read-only filename candidates from explicitly scoped local RAW directories."""

from collections import Counter, defaultdict
from pathlib import Path
import stat

from .files import PhotoError, digest, directory, json_bytes, path_stat, relative, token
from .reconcile import JPEG_SUFFIXES, RAW_SUFFIXES, csv_table


PROFILE = "filename-raw-candidates-v1"
SCOPES = ("session_id", "raw_dir")
SELECTIONS = ("session_id", "filename")
STATUSES = ("matched", "missing", "ambiguous", "conflict", "invalid")


def scope_directories(root, rows):
    if not rows:
        raise PhotoError("invalid_csv", "Declare at least one RAW scope")
    session_spellings = {}
    by_path = {}
    for row in rows:
        session = token(row["session_id"])
        if session_spellings.setdefault(session.casefold(), session) != session:
            raise PhotoError("conflicting_evidence", f"Case collision in scope session IDs: {session}")
        raw_dir = relative(row["raw_dir"]).as_posix()
        key = raw_dir.casefold()
        if key in by_path:
            raise PhotoError("conflicting_evidence", f"RAW directory is declared more than once: {raw_dir}")
        by_path[key] = row

    for key, row in by_path.items():
        if any(parent.as_posix() in by_path for parent in Path(key).parents):
            raise PhotoError("conflicting_evidence", f"RAW scopes overlap: {row['raw_dir']}")
        directory(root / row["raw_dir"])
    return set(session_spellings.values())


def raw_inventory(root, scopes):
    inventory = []
    spellings = defaultdict(set)
    for scope in scopes:
        pending = [root / scope["raw_dir"]]
        while pending:
            for entry in pending.pop().iterdir():
                info = path_stat(entry)
                if info is None:
                    raise PhotoError("input_changed", f"Entry disappeared while scanning: {entry}")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(entry)
                elif stat.S_ISREG(info.st_mode) and entry.suffix.lower() in RAW_SUFFIXES:
                    raw = relative(entry.relative_to(root).as_posix()).as_posix()
                    inventory.append({"session_id": scope["session_id"], "raw": raw})
                    for component in (Path(raw), *Path(raw).parents):
                        spelling = component.as_posix()
                        spellings[spelling.casefold()].add(spelling)
                elif entry.suffix.lower() in RAW_SUFFIXES:
                    raise PhotoError("unsafe_path", f"Expected regular RAW file: {entry}")
    inventory.sort(key=lambda item: (item["session_id"], item["raw"]))
    collisions = {key for key, values in spellings.items() if len(values) > 1}
    return inventory, collisions


def lookup_selection(row, sessions, index, collisions):
    session = row["session_id"]
    name = row["filename"]
    path = relative(name)
    if len(path.parts) != 1:
        raise PhotoError("unsafe_path", f"Selection must be a filename or stem: {name!r}")
    suffix = path.suffix.lower()
    result = {
        "session_id": session or None, "filename": name, "match": None,
        "candidates": [], "other_session_candidates": [],
    }
    if session and token(session) not in sessions:
        return {**result, "status": "invalid", "reason": "unknown_session"}
    if suffix and suffix not in JPEG_SUFFIXES | RAW_SUFFIXES:
        return {**result, "status": "invalid", "reason": "unsupported_extension"}
    same_stem = index.get(path.stem.casefold(), ())
    if suffix in RAW_SUFFIXES:
        same_stem = [item for item in same_stem if Path(item["raw"]).suffix.lower() == suffix]
    matches = [item for item in same_stem if not session or item["session_id"] == session]
    result["candidates"] = matches
    if not matches:
        result["other_session_candidates"] = list(same_stem)
        return {**result, "status": "missing",
                "reason": "outside_session" if same_stem else "no_matching_raw"}
    if any(
        component.as_posix().casefold() in collisions
        for item in matches for component in (Path(item["raw"]), *Path(item["raw"]).parents)
    ):
        return {**result, "status": "conflict", "reason": "case_colliding_raw_paths"}
    if len(matches) > 1:
        return {**result, "status": "ambiguous", "reason": "multiple_raw_candidates"}
    return {**result, "status": "matched", "reason": "unique_within_scope", "match": matches[0]}


def selection_report(root, name, sessions, index, collisions):
    rows, source_hash = csv_table(
        root, name, SELECTIONS, allow_empty={"session_id"}, allow_duplicates=True
    )
    results = [lookup_selection(row, sessions, index, collisions) for row in rows]
    assigned = Counter(result["match"]["raw"] for result in results if result["match"] is not None)
    for result in results:
        match = result["match"]
        if match is not None and assigned[match["raw"]] > 1:
            result.update(status="conflict", reason="repeated_raw_in_list", match=None)
    counts = Counter(result["status"] for result in results)
    return {
        "path": name, "sha256": source_hash, "rows": results,
        "counts": {status: counts[status] for status in STATUSES},
    }


def match_filenames(root, scopes, selections):
    root = directory(root)
    names = [scopes, *selections]
    if len({name.casefold() for name in names}) != len(names):
        raise PhotoError("invalid_input", "Supply different scope and selection CSV paths")
    scope_rows, scope_hash = csv_table(root, scopes, SCOPES)
    sessions = scope_directories(root, scope_rows)
    inventory, collisions = raw_inventory(root, scope_rows)
    index = defaultdict(list)
    for item in inventory:
        index[Path(item["raw"]).stem.casefold()].append(item)
    report = {
        "profile": PROFILE,
        "scopes": {"path": scopes, "sha256": scope_hash, "rows": scope_rows},
        "inventory": {"raw_count": len(inventory), "paths_sha256": digest(json_bytes(inventory))},
        "lists": [selection_report(root, name, sessions, index, collisions) for name in selections],
    }
    return {"report": f"filename-report-{digest(json_bytes(report))}", **report}
