"""Export a complete bundle and reread it independently from disk."""

import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory

from .batch import EXPECTED, INTAKE, OCR, read_batch, reconcile
from .paths import ArchiveError, entries, read_file
from .store import digest, encode

PROFILE = "archive-scan-csv-v1"


def csv_bytes(columns, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, columns, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def json_bytes(value):
    return (encode(value) + "\n").encode("utf-8")


def bundle_contents(store, revision_ref):
    revision = store.get(revision_ref, "revision")
    if revision["stage"] != "committed":
        raise ArchiveError("Export requires a committed revision")
    state = revision["state"]
    generated = {
        "expected.csv": csv_bytes(EXPECTED, state["expected"]),
        "intake.csv": csv_bytes(INTAKE, state["intake"]),
        "ocr.csv": csv_bytes(OCR, state["ocr"]),
        "review.json": json_bytes(reconcile(state)),
    }
    blobs = {f"scans/{row['file']}": row["sha256"] for row in state["intake"]}
    blobs.update({f"ocr/{row['file']}": row["sha256"] for row in state["ocr"]})
    file_hashes = {name: digest(data) for name, data in generated.items()} | blobs
    generated["manifest.json"] = json_bytes({
        "profile": PROFILE, "object": revision["object"], "revision": revision_ref,
        "candidate": revision["candidate"], "validation": revision["validation"], "files": file_hashes,
    })
    return state, generated, blobs


def verify_bundle(store, revision_ref, root):
    state, generated, blobs = bundle_contents(store, revision_ref)
    directories = {name.split("/")[0] for name in blobs}
    files = entries(root)
    if files.keys() != generated.keys() | directories:
        raise ArchiveError("Export root entries differ from the committed bundle")
    for name, data in generated.items():
        if digest(read_file(files[name])) != digest(data):
            raise ArchiveError(f"Export content differs: {name}")
    observed, _ = read_batch(root)
    if any(observed[key] != state[key] for key in ("expected", "intake", "ocr")):
        raise ArchiveError("Reread page identities, order, byte hashes or OCR bindings differ")
    report = reconcile(observed)
    if not report["valid_for_commit"]:
        raise ArchiveError("Reread bundle failed page reconciliation")
    return {
        "revision": revision_ref, "artifact": f"bundle:{digest(generated['manifest.json'])}",
        "verified": True, "image_count": len(observed["intake"]), "ocr_count": len(observed["ocr"]),
        "ocr_rework_page_ids": report["ocr_rework_page_ids"],
    }


def export_bundle(store, operation_id, revision_ref, destination):
    def materialize():
        if destination.exists():
            return {**verify_bundle(store, revision_ref, destination), "output": str(destination)}
        _, generated, blobs = bundle_contents(store, revision_ref)
        with TemporaryDirectory(prefix=".adp-archives-", dir=destination.parent) as temporary:
            stage = Path(temporary) / "bundle"
            stage.mkdir()
            for name, data in generated.items():
                (stage / name).write_bytes(data)
            for name, sha256 in blobs.items():
                path = stage / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(store.blob(sha256))
            result = verify_bundle(store, revision_ref, stage)
            if destination.exists():
                return {**verify_bundle(store, revision_ref, destination), "output": str(destination)}
            stage.rename(destination)
        return {**result, "output": str(destination)}

    receipt = store.mutate(
        operation_id, "export", {"revision": revision_ref, "output": str(destination)}, materialize
    )
    if receipt["replayed"]:
        materialize()
    return receipt
