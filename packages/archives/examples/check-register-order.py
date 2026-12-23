"""Compare an Archive Scans page register and intake CSV without editing them."""

import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED = ("page_id", "kind")
INTAKE = ("scan_id", "page_id", "kind", "file")
KINDS = {"page", "blank", "foldout"}
IMAGE_EXTENSIONS = {"png", "tif", "tiff", "jpg", "jpeg"}
MAX_FILE = 64 * 1024 * 1024
MAX_ROWS = 10_000


def identifier(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ValueError(f"invalid identifier {value!r}")
    if re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", value):
        raise ValueError(f"reserved identifier {value!r}")


def read_csv(path, columns):
    expected = columns == EXPECTED
    key = "page_id" if expected else "scan_id"
    rows, seen = [], set()
    line = 1
    try:
        if not path.is_file():
            raise ValueError("expected a regular CSV file")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValueError("CSV exceeds 64 MiB")
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(reader, [])) != columns:
            raise ValueError(f"expected header {','.join(columns)}")
        for cells in reader:
            line = reader.line_num
            if len(cells) != len(columns) or len(rows) >= MAX_ROWS:
                raise ValueError("invalid field count or more than 10,000 data rows")
            row = dict(zip(columns, cells, strict=True))
            identifier(row["page_id"])
            if not expected:
                identifier(row["scan_id"])
                stem, dot, extension = row["file"].rpartition(".")
                if not dot or extension not in IMAGE_EXTENSIONS:
                    raise ValueError(f"unsupported scan filename {row['file']!r}")
                identifier(stem)
            if row["kind"] not in KINDS:
                raise ValueError(f"unsupported page kind {row['kind']!r}")
            if row[key] in seen:
                raise ValueError(f"duplicate {key} {row[key]!r}")
            seen.add(row[key])
            rows.append(row)
        if expected and not rows:
            raise ValueError("the register must list at least one page")
    except csv.Error as error:
        raise ValueError(f"{path}:{reader.line_num}: invalid CSV: {error}") from error
    except (OSError, ValueError) as error:
        raise ValueError(f"{path}:{line}: {error}") from error
    return rows


def compare(register, intake):
    kinds = {row["page_id"]: row["kind"] for row in register}
    claims = defaultdict(list)
    unregistered, kind_mismatches = [], []
    for row in intake:
        page, scan, kind = row["page_id"], row["scan_id"], row["kind"]
        claims[page].append(scan)
        if page not in kinds:
            unregistered.append({"page_id": page, "scan_id": scan})
        elif kind != kinds[page]:
            kind_mismatches.append({"page_id": page, "scan_id": scan,
                                    "expected_kind": kinds[page], "intake_kind": kind})
    missing = [page for page in kinds if page not in claims]
    duplicates = [{"page_id": page, "scan_ids": scans}
                  for page, scans in claims.items() if len(scans) > 1]
    filenames = Counter(row["file"] for row in intake)
    file_conflicts = sorted(name for name, count in filenames.items() if count > 1)
    expected_order = [page for page in kinds if len(claims.get(page, [])) == 1]
    comparable = set(expected_order)
    intake_order = [row["page_id"] for row in intake if row["page_id"] in comparable]
    differs = expected_order != intake_order
    return {
        "ok": True,
        "review_required": bool(
            differs or missing or duplicates or unregistered or kind_mismatches or file_conflicts
        ),
        "missing_page_ids": missing,
        "duplicate_claims": duplicates,
        "unregistered_claims": unregistered,
        "kind_mismatches": kind_mismatches,
        "file_conflicts": file_conflicts,
        "order": {"differs": differs, "expected_page_ids": expected_order,
                  "intake_page_ids": intake_order},
    }


def main(argv):
    try:
        if len(argv) != 2:
            raise ValueError("usage: check-register-order.py EXPECTED_CSV INTAKE_CSV")
        result = compare(read_csv(Path(argv[0]), EXPECTED), read_csv(Path(argv[1]), INTAKE))
    except ValueError as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
