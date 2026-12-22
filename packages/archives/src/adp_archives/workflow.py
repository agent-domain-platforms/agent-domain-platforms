"""Snapshot, candidate, validation and approval operations."""

from .batch import apply_ocr_corrections, read_ocr_corrections, read_rework, reconcile
from .paths import ArchiveError


def import_batch(store, operation_id, root, batch, blobs):
    def apply():
        if store.head() is not None:
            raise ArchiveError("This store already tracks a batch. Use a separate store for another batch.")
        store.put_blobs(blobs)
        store.record_source(root)
        object_ref = store.put("batch", {"import": batch})
        revision = store.put("revision", {"object": object_ref, "state": batch, "stage": "imported"})
        store.set_head(revision)
        return {"object": object_ref, "revision": revision, "report": reconcile(batch)}

    return store.mutate(operation_id, "import-batch", {"source": str(root), "state": batch}, apply)


def require_current(store, base):
    if base != store.head():
        raise ArchiveError("Stale base revision. Read status and propose against the current head.")
    return store.get(base, "revision")


def propose(store, operation_id, base, root, removals):
    additions, intake_hash, blobs = read_rework(root)
    request = {"base": base, "source": str(root), "remove": sorted(removals),
               "add": additions, "rework_csv_sha256": intake_hash}

    def apply():
        revision = require_current(store, base)
        batch = revision["state"]
        active = {scan["scan_id"]: scan for scan in batch["intake"]}
        if set(removals) - active.keys():
            raise ArchiveError("A requested removal is absent from the base revision")
        used_ids = {scan["scan_id"] for scan in additions} & active.keys()
        if used_ids:
            raise ArchiveError(f"Replacement scan IDs must differ from the base: {sorted(used_ids)}")
        kept = [scan for scan in batch["intake"] if scan["scan_id"] not in removals]
        amended = kept + additions
        if batch["expected"] is not None:
            positions = {page["page_id"]: index for index, page in enumerate(batch["expected"])}
            amended.sort(key=lambda scan: positions.get(scan["page_id"], len(positions)))
        state = {**batch, "intake": amended}
        store.put_blobs(blobs)
        store.record_source(root)
        change = {key: value for key, value in request.items() if key != "source"}
        candidate = store.put("candidate", {"base": base, "object": revision["object"],
                                            "state": state, "change": change})
        return {"candidate": candidate, "base_revision": base, "object": revision["object"]}

    return store.mutate(operation_id, "propose", request, apply)


def propose_ocr(store, operation_id, base, root):
    rows, csv_hash, blobs = read_ocr_corrections(root)
    change = {"rows": rows, "corrections_csv_sha256": csv_hash}

    def apply():
        revision = require_current(store, base)
        state, _ = apply_ocr_corrections(revision["state"], rows)
        store.put_blobs(blobs)
        store.record_source(root)
        candidate = store.put("candidate", {
            "type": "ocr_correction", "base": base, "object": revision["object"],
            "state": state, "change": change,
        })
        return {"candidate": candidate, "base_revision": base, "object": revision["object"]}

    return store.mutate(operation_id, "propose-ocr", {"base": base, "source": str(root), **change}, apply)


def validation_body(candidate_ref, candidate, base):
    report = reconcile(candidate["state"])
    evidence = {"candidate": candidate_ref, "base_revision": candidate["base"], "report": report}
    if candidate.get("type") == "ocr_correction":
        state, review = apply_ocr_corrections(base["state"], candidate["change"]["rows"])
        if state != candidate["state"] or base["object"] != candidate["object"]:
            raise ArchiveError("Stored OCR candidate does not match its base and submission")
        evidence["ocr_corrections"] = review
        report["valid_for_commit"] = report["valid_for_commit"] and not any(row["issues"] for row in review)
    return evidence


def validate(store, operation_id, candidate_ref):
    def apply():
        candidate = store.get(candidate_ref, "candidate")
        base = require_current(store, candidate["base"])
        evidence = validation_body(candidate_ref, candidate, base)
        validation = store.put("validation", evidence)
        return {**evidence, "validation": validation, "valid": evidence["report"]["valid_for_commit"]}

    return store.mutate(operation_id, "validate", {"candidate": candidate_ref}, apply)


def commit(store, operation_id, candidate_ref, validation_ref):
    def apply():
        candidate = store.get(candidate_ref, "candidate")
        base = require_current(store, candidate["base"])
        evidence = store.get(validation_ref, "validation")
        if evidence != validation_body(candidate_ref, candidate, base):
            raise ArchiveError("Validation does not match this candidate and its current evidence")
        if not evidence["report"]["valid_for_commit"]:
            if candidate.get("type") == "ocr_correction":
                raise ArchiveError("OCR candidate has unresolved page or correction findings")
            raise ArchiveError("Candidate has unresolved page reconciliation findings")
        revision = store.put("revision", {
            "object": candidate["object"], "stage": "committed", "parent": candidate["base"],
            "candidate": candidate_ref, "validation": validation_ref, "state": candidate["state"],
        })
        store.set_head(revision)
        result = {"revision": revision, "object": candidate["object"], "report": evidence["report"]}
        if "ocr_corrections" in evidence:
            result["ocr_corrections"] = evidence["ocr_corrections"]
        return result

    return store.mutate(operation_id, "commit", {"candidate": candidate_ref, "validation": validation_ref}, apply)
