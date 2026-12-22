"""CSV profile, file snapshots and page-level reconciliation."""

import csv
import io
import re
from collections import Counter, defaultdict

from .paths import ArchiveError, entries, read_file, token
from .store import digest

EXPECTED = ("page_id", "kind")
INTAKE = ("scan_id", "page_id", "kind", "file")
OCR = ("page_id", "image_sha256", "file")
OCR_CORRECTIONS = ("page_id", "image_sha256", "prior_ocr_sha256", "file")
KINDS = {"page", "blank", "foldout"}
IMAGE_TYPES = {"png", "tif", "tiff", "jpg", "jpeg"}
MAX_BATCH = 512 * 1024 * 1024
MAX_ROWS = 10000


def read_rows(path, columns, key, filenames=None):
    data = read_file(path)
    csv_reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(csv_reader, [])) != columns:
        raise ArchiveError(f"{path.name}: expected CSV header {','.join(columns)}")
    rows = []
    seen = set()
    for cells in csv_reader:
        if len(cells) != len(columns) or len(rows) >= MAX_ROWS:
            raise ArchiveError(f"{path.name}:{csv_reader.line_num}: invalid or too many rows")
        row = dict(zip(columns, cells, strict=True))
        token(row["page_id"])
        token(row[key])
        if row[key] in seen:
            raise ArchiveError(f"{path.name}: duplicate {key} {row[key]}")
        seen.add(row[key])
        if "kind" in row and row["kind"] not in KINDS:
            raise ArchiveError(f"{path.name}: unsupported page kind {row['kind']!r}")
        if "image_sha256" in row and not re.fullmatch(r"[0-9a-f]{64}", row["image_sha256"]):
            raise ArchiveError(f"{path.name}: invalid image SHA-256")
        if "prior_ocr_sha256" in row and not re.fullmatch(r"[0-9a-f]{64}", row["prior_ocr_sha256"]):
            raise ArchiveError(f"{path.name}: invalid prior OCR SHA-256")
        if filenames:
            stem, dot, extension = row["file"].rpartition(".")
            if not dot or extension not in filenames:
                raise ArchiveError(f"{path.name}: unsupported filename {row['file']!r}")
            token(stem)
        rows.append(row)
    return rows, digest(data)


class Snapshot:
    def __init__(self):
        self.blobs = {}
        self.size = 0

    def attach(self, rows, folder, *, text_files=False):
        paths = entries(folder) if folder.exists() else {}
        names = {row["file"] for row in rows}
        if len(names) != len(rows) or names != paths.keys():
            raise ArchiveError(
                f"{folder.name}: filenames must match CSV exactly and be unique. "
                f"Missing: {sorted(names - paths.keys())}. Unlisted: {sorted(paths.keys() - names)}."
            )
        for row in rows:
            data = read_file(paths[row["file"]])
            if not data and not text_files:
                raise ArchiveError(f"Empty scan file: {row['file']}")
            if text_files:
                data.decode("utf-8")
            self.size += len(data)
            if self.size > MAX_BATCH:
                raise ArchiveError(f"Snapshot exceeds {MAX_BATCH} bytes")
            sha256 = digest(data)
            self.blobs[sha256] = data
            row["sha256"] = sha256
            row["size_bytes"] = len(data)


def read_batch(root):
    files = entries(root)
    snapshot = Snapshot()
    intake, intake_hash = read_rows(root / "intake.csv", INTAKE, "scan_id", IMAGE_TYPES)
    snapshot.attach(intake, root / "scans")
    expected, expected_hash = None, None
    if "expected.csv" in files:
        expected, expected_hash = read_rows(files["expected.csv"], EXPECTED, "page_id")
        if not expected:
            raise ArchiveError("An authoritative expected.csv must contain at least one page")
    ocr, ocr_hash = [], None
    if "ocr.csv" in files:
        ocr, ocr_hash = read_rows(files["ocr.csv"], OCR, "page_id", {"txt"})
    snapshot.attach(ocr, root / "ocr", text_files=True)
    return {
        "expected": expected,
        "intake": intake,
        "ocr": ocr,
        "source_csv_sha256": {"expected": expected_hash, "intake": intake_hash, "ocr": ocr_hash},
    }, snapshot.blobs


def read_rework(root):
    files = entries(root)
    if files.keys() - {"intake.csv", "scans"}:
        raise ArchiveError("A rework directory accepts intake.csv and an optional scans directory")
    intake, csv_hash = read_rows(root / "intake.csv", INTAKE, "scan_id", IMAGE_TYPES)
    snapshot = Snapshot()
    snapshot.attach(intake, root / "scans")
    return intake, csv_hash, snapshot.blobs


def read_ocr_corrections(root):
    files = entries(root)
    if files.keys() - {"corrections.csv", "ocr"}:
        raise ArchiveError("An OCR correction directory accepts only corrections.csv and ocr/")
    rows, csv_hash = read_rows(root / "corrections.csv", OCR_CORRECTIONS, "page_id", {"txt"})
    if not rows:
        raise ArchiveError("corrections.csv must contain at least one correction")
    snapshot = Snapshot()
    snapshot.attach(rows, root / "ocr", text_files=True)
    return rows, csv_hash, snapshot.blobs


def apply_ocr_corrections(batch, rows):
    """Check an entire submission before changing any OCR rows."""
    scans = defaultdict(list)
    for scan in batch["intake"]:
        scans[scan["page_id"]].append(scan)
    prior_records = {record["page_id"]: record for record in batch["ocr"]}
    updates = {}
    review = []
    for row in rows:
        page = row["page_id"]
        matching = scans[page]
        current = matching[0]["sha256"] if len(matching) == 1 else None
        prior = prior_records.get(page)
        issues = []
        if not matching:
            issues.append("missing_scan")
        elif len(matching) > 1:
            issues.append("ambiguous_scan")
        elif current != row["image_sha256"]:
            issues.append("image_mismatch")
        if prior is None:
            issues.append("missing_prior_ocr")
        elif prior["sha256"] != row["prior_ocr_sha256"]:
            issues.append("prior_ocr_mismatch")
        review.append({
            "page_id": page, "issues": issues, "submitted_file": row["file"],
            "submitted_image_sha256": row["image_sha256"], "current_image_sha256": current,
            "submitted_prior_ocr_sha256": row["prior_ocr_sha256"],
            "current_prior_ocr_sha256": prior["sha256"] if prior else None,
            "prior_ocr_image_sha256": prior["image_sha256"] if prior else None,
            "replacement_ocr_sha256": row["sha256"],
        })
        if not issues:
            updates[page] = {**prior, "image_sha256": current, "sha256": row["sha256"],
                             "size_bytes": row["size_bytes"]}
    if len(updates) != len(rows):
        return batch, review
    return {**batch, "ocr": [updates.get(row["page_id"], row) for row in batch["ocr"]]}, review


def image_reuse_review(batch):
    """Find exact image copies associated with distinct claimed page IDs."""
    expected = {row["page_id"]: row["kind"] for row in batch["expected"] or []}
    by_image = defaultdict(list)
    for scan in batch["intake"]:
        by_image[scan["sha256"]].append(scan)

    findings = []
    for sha256, scans in sorted(by_image.items()):
        pages = {scan["page_id"] for scan in scans}
        if len(pages) < 2:
            continue
        if all(scan["kind"] == expected.get(scan["page_id"]) == "blank" for scan in scans):
            continue
        findings.append({
            "image_sha256": sha256,
            "page_ids": sorted(pages),
            "scans": [
                {"scan_id": scan["scan_id"], "page_id": scan["page_id"], "file": scan["file"]}
                for scan in sorted(scans, key=lambda row: (row["page_id"], row["scan_id"]))
            ],
        })
    return findings


def reconcile(batch):
    expected = batch["expected"]
    by_page = defaultdict(list)
    for scan in batch["intake"]:
        by_page[scan["page_id"]].append(scan)
    required = {row["page_id"]: row["kind"] for row in expected or []}
    missing = [page for page in required if page not in by_page]
    duplicates = [
        {"page_id": page, "scan_ids": [scan["scan_id"] for scan in scans]}
        for page, scans in sorted(by_page.items())
        if len(scans) > 1
    ]
    unexpected = [scan for scan in batch["intake"] if expected is not None and scan["page_id"] not in required]
    kind_mismatches = [
        {"page_id": scan["page_id"], "scan_id": scan["scan_id"],
         "observed_kind": scan["kind"], "expected_kind": required[scan["page_id"]]}
        for scan in batch["intake"]
        if scan["page_id"] in required and scan["kind"] != required[scan["page_id"]]
    ]
    filenames = Counter(scan["file"] for scan in batch["intake"])
    file_conflicts = sorted(name for name, count in filenames.items() if count > 1)
    byte_count = sum(row["size_bytes"] for row in batch["intake"] + batch["ocr"])
    ocr_review = []
    for record in batch["ocr"]:
        page = record["page_id"]
        scans = by_page[page]
        current = scans[0]["sha256"] if len(scans) == 1 else None
        status = "ambiguous_image" if len(scans) > 1 else "missing_image"
        if current is not None:
            status = "current" if current == record["image_sha256"] else "stale"
        ocr_review.append({**record, "status": status, "current_image_sha256": current})
    stale_pages = {record["page_id"] for record in ocr_review if record["status"] == "stale"}
    review_order = required.keys() if expected is not None else sorted(stale_pages)
    return {
        "trusted_expected": expected is not None,
        "expected_count": len(expected) if expected is not None else None,
        "intake_count": len(batch["intake"]),
        "missing_page_ids": missing,
        "duplicate_claims": duplicates,
        "unexpected_scans": unexpected,
        "kind_mismatches": kind_mismatches,
        "file_conflicts": file_conflicts,
        "file_bytes": byte_count,
        "exceeds_batch_limit": byte_count > MAX_BATCH,
        "ocr_review": ocr_review,
        "ocr_rework_page_ids": [page for page in review_order if page in stale_pages],
        "needed_evidence": [] if expected is not None else [
            "Operator-trusted expected.csv with stable page IDs, physical order and page kinds"
        ],
        "valid_for_commit": expected is not None and not (
            missing or duplicates or unexpected or kind_mismatches or file_conflicts or byte_count > MAX_BATCH
        ),
    }
