"""Load the declared CSV profile and compute a selection delta by identity."""

from collections import defaultdict
import csv
import io

from .files import PhotoError, digest, file_digest, relative, source_file, token


SELECTION = ("session_id", "selection_id")
MAPPING = (*SELECTION, "asset_id", "jpeg", "raw")
SIDECARS = ("session_id", "asset_id", "xmp")
JPEG_SUFFIXES = {".jpg", ".jpeg"}
RAW_SUFFIXES = {".arw", ".cr2", ".cr3", ".dng", ".nef", ".raf", ".rw2"}


def csv_table(root, name, columns, *, allow_empty=(), allow_duplicates=False):
    data = source_file(root, name).read_bytes()
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(reader, ())) != columns:
        raise PhotoError("invalid_csv", f"{name} requires header {','.join(columns)}")
    rows = []
    seen = set()
    for row in reader:
        if len(row) != len(columns) or any(
            not value and column not in allow_empty for column, value in zip(columns, row, strict=True)
        ):
            raise PhotoError("invalid_csv", f"{name} line {reader.line_num} has missing or extra cells")
        values = tuple(row)
        if not allow_duplicates and values in seen:
            raise PhotoError("invalid_csv", f"{name} line {reader.line_num} duplicates a row")
        seen.add(values)
        rows.append(dict(zip(columns, row, strict=True)))
    return rows, digest(data)


def capture(root, inputs):
    tables = {}
    table_hashes = {}
    for name, schema in (("before", SELECTION), ("after", SELECTION),
                         ("mapping", MAPPING), ("xmp", SIDECARS)):
        tables[name], table_hashes[name] = csv_table(root, inputs[name], schema)

    spellings = {}

    def portable_path(value, suffixes):
        path = relative(value)
        if path.suffix.lower() not in suffixes:
            raise PhotoError("unsupported_media", f"Unsupported extension: {value}")
        for component in (path, *path.parents):
            spelling = component.as_posix()
            previous = spellings.setdefault(spelling.casefold(), spelling)
            if previous != spelling:
                raise PhotoError("conflicting_evidence", f"Case collision: {value}")
        return value

    assets = {}
    media_owners = {}
    asset_spellings = {}
    aliases = defaultdict(list)
    for row in tables["mapping"]:
        key = (token(row["session_id"]), token(row["asset_id"]))
        folded = tuple(part.casefold() for part in key)
        if asset_spellings.setdefault(folded, key) != key:
            raise PhotoError("conflicting_evidence", f"Asset identity case collision: {key}")
        alias = token(row["selection_id"])
        jpeg = portable_path(row["jpeg"], JPEG_SUFFIXES)
        raw = portable_path(row["raw"], RAW_SUFFIXES)
        pair = {"jpeg": jpeg, "raw": raw}
        if assets.setdefault(key, pair) != pair:
            raise PhotoError("conflicting_evidence", f"Conflicting JPEG–RAW evidence for {key}")
        for path in (jpeg, raw):
            if media_owners.setdefault(path.casefold(), key) != key:
                raise PhotoError("conflicting_evidence", f"Multiple assets claim {path}")
        aliases[(key[0], alias)].append(key)

    for row in tables["xmp"]:
        key = (token(row["session_id"]), token(row["asset_id"]))
        path = portable_path(row["xmp"], {".xmp"})
        if key not in assets or "xmp" in assets[key] or path.casefold() in media_owners:
            raise PhotoError("conflicting_evidence", f"Invalid or conflicting XMP evidence for {key}")
        assets[key]["xmp"] = path
        media_owners[path.casefold()] = key

    media = {}
    for files in assets.values():
        for name in files.values():
            path = source_file(root, name, optional=True)
            media[name] = file_digest(path) if path is not None else None

    def resolve(side):
        known = {}
        pending = []
        for row in tables[side]:
            key = (token(row["session_id"]), token(row["selection_id"]))
            options = sorted(aliases.get(key, ()))
            if len(options) != 1:
                pending.append({
                    **row, "side": side,
                    "reason": "ambiguous_mapping" if options else "no_explicit_mapping",
                    "candidate_asset_ids": [asset_id for _, asset_id in options],
                })
                continue
            asset = options[0]
            if asset in known:
                raise PhotoError("conflicting_evidence", f"Multiple {side} rows resolve to {asset}")
            files = assets[asset]
            known[asset] = {
                **row, "asset_id": asset[1], "files": files,
                "missing_files": [path for path in files.values() if media[path] is None],
                "evidence": "session_id_and_explicit_jpeg_raw_mapping",
            }
        return known, pending

    before, before_pending = resolve("before")
    after, after_pending = resolve("after")
    kept = before.keys() & after.keys()
    added = after.keys() - before.keys()
    withdrawn = before.keys() - after.keys()
    unresolved = before_pending + after_pending
    for side, changes, other_pending in (
        ("after", added, before_pending), ("before", withdrawn, after_pending)
    ):
        possible = {
            (record["session_id"], asset_id)
            for record in other_pending for asset_id in record["candidate_asset_ids"]
        }
        records = after if side == "after" else before
        unresolved.extend(
            {**records[key], "side": side, "reason": "ambiguous_other_revision"}
            for key in sorted(changes & possible)
        )
        changes.difference_update(possible)
    for side, records in (("before", before), ("after", after)):
        unresolved.extend(
            {**record, "side": side, "reason": "missing_mapped_input"}
            for record in records.values() if record["missing_files"]
        )
    additions = [after[key] for key in sorted(added) if not after[key]["missing_files"]]
    output_sessions = {}
    for item in additions:
        session = item["session_id"]
        previous = output_sessions.setdefault(session.casefold(), session)
        if previous != session:
            raise PhotoError(
                "conflicting_evidence",
                f"Handoff session folders collide on case-insensitive filesystems: "
                f"{previous!r} and {session!r}. Use distinct session IDs across the CSVs.",
            )

    return {
        "inputs": inputs, "table_sha256": table_hashes, "media_sha256": media,
        "delta": {
            "retained": [
                {**after[key], "previous_selection_id": before[key]["selection_id"]}
                for key in sorted(kept)
            ],
            "added": additions,
            "withdrawn": [before[key] for key in sorted(withdrawn) if not before[key]["missing_files"]],
            "unresolved": unresolved,
        },
    }
