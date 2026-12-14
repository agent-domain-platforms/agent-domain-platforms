# SPDX-License-Identifier: Apache-2.0
"""Prepare a local Alpha 9 catalog-table-a4@1 init request from four-column CSV."""

import argparse
import csv
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile
import unicodedata


PROFILE = "catalog-table-a4@1"
HEADER = ("id", "name", "price", "spec")
MAX_SOURCE_BYTES = 256 * 1024
MAX_ROWS = 100
ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}")
PRICE = re.compile(r"[0-9]{1,12}")
DISALLOWED_TEXT = {"Cc", "Cf", "Cs", "Zl", "Zp"}


class Refusal(Exception):
    def __init__(self, code, record=None, field=None):
        self.detail = {"code": code}
        if record is not None:
            self.detail["record"] = record
        if field is not None:
            self.detail["field"] = field


def regular(info):
    attrs = getattr(info, "st_file_attributes", 0)
    reparse = attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISREG(info.st_mode) and not reparse


def read_source(path):
    try:
        before = path.lstat()
        if not regular(before):
            raise Refusal("UNSAFE_SOURCE")
        if before.st_size > MAX_SOURCE_BYTES:
            raise Refusal("SOURCE_TOO_LARGE")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not regular(opened) or not os.path.samestat(before, opened):
                raise Refusal("SOURCE_CHANGED")
            raw = stream.read(MAX_SOURCE_BYTES + 1)
            after = os.fstat(stream.fileno())
        if len(raw) > MAX_SOURCE_BYTES:
            raise Refusal("SOURCE_TOO_LARGE")
        if len(raw) != opened.st_size or opened.st_size != after.st_size or opened.st_mtime_ns != after.st_mtime_ns:
            raise Refusal("SOURCE_CHANGED")
    except OSError:
        raise Refusal("SOURCE_UNREADABLE") from None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refusal("INVALID_UTF8") from None


def read_rows(text):
    csv.field_size_limit(MAX_SOURCE_BYTES)
    records = csv.reader(io.StringIO(text, newline=""), strict=True)
    rows, seen = [], set()
    try:
        if tuple(next(records, ())) != HEADER:
            raise Refusal("INVALID_HEADER", 1)
        for number, values in enumerate(records, start=2):
            if len(rows) == MAX_ROWS:
                raise Refusal("ROW_COUNT_OUT_OF_RANGE", number)
            if len(values) != len(HEADER):
                raise Refusal("WRONG_COLUMN_COUNT", number)
            row = dict(zip(HEADER, values))
            row_id = row["id"]
            if not ROW_ID.fullmatch(row_id):
                raise Refusal("INVALID_ROW_ID", number, "id")
            if row_id in seen:
                raise Refusal("DUPLICATE_ROW_ID", number, "id")
            if not PRICE.fullmatch(row["price"]):
                raise Refusal("INVALID_PRICE", number, "price")
            for field in ("name", "spec"):
                value = row[field]
                if (not value.strip() or len(value) > 256
                        or any(ch != "\n" and unicodedata.category(ch) in DISALLOWED_TEXT for ch in value)):
                    raise Refusal("INVALID_TEXT", number, field)
            rows.append(row)
            seen.add(row_id)
    except csv.Error:
        raise Refusal("MALFORMED_CSV") from None
    if not rows:
        raise Refusal("ROW_COUNT_OUT_OF_RANGE")
    return rows


def write_new(path, data):
    staged = None
    published = False
    try:
        if path.exists() or path.is_symlink():
            raise Refusal("OUTPUT_EXISTS")
        # Stage complete bytes beside the destination, then link them without replacement.
        with NamedTemporaryFile(dir=path.parent, prefix=".catalog-init-", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staged, path)
        published = True
    except FileExistsError:
        raise Refusal("OUTPUT_EXISTS") from None
    except OSError:
        raise Refusal("OUTPUT_UNWRITABLE") from None
    finally:
        if staged is not None:
            try:
                staged.unlink(missing_ok=True)
            except OSError:
                if published:
                    raise Refusal("OUTPUT_WRITTEN_CLEANUP_FAILED") from None


def emit(result):
    print(json.dumps(result, separators=(",", ":")))


class JsonParser(argparse.ArgumentParser):
    def error(self, _):
        emit({"status": "blocked", "error": {"code": "INVALID_ARGUMENTS"}})
        self.exit(2)


def main(argv=None):
    parser = JsonParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 CSV file")
    parser.add_argument("--output", required=True, type=Path, help="new local JSON file")
    args = parser.parse_args(argv)
    try:
        rows = read_rows(read_source(args.input))
        request = {"operation_id": "csv-init", "profile": PROFILE, "data": {"schema_version": 1, "rows": rows}}
        payload = (json.dumps(request, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        write_new(args.output, payload)
    except Refusal as error:
        emit({"status": "blocked", "error": error.detail})
        return 1
    except (OSError, ValueError):
        emit({"status": "blocked", "error": {"code": "LOCAL_IO_ERROR"}})
        return 1
    emit({"status": "ready_for_init", "profile": PROFILE, "row_count": len(rows)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
