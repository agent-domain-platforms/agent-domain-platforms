"""Domain operations applied within one store transaction."""

from .free_slots import free_range
from .gdtf import attach_footprints
from .identity_audit import audit_bindings
from .inputs import FIELD_PROFILE, MA3_PROFILE, parse_ma3_patch, parse_mapping, parse_mvr, parse_patch
from .patch_comparison import explain_overlaps, patch_delta
from .reconcile import compare, handoff_rows, render_csv, verify_csv
from .store import StateError, Store, digest, encode


def import_source(
    store: Store, kind: str, data: bytes, *, with_gdtf: bool = False, profile: str = FIELD_PROFILE
) -> dict:
    if kind == "design":
        parsed = parse_mvr(data, with_gdtf=with_gdtf)
        if with_gdtf:
            attach_footprints(data, parsed["fixtures"])
    elif profile == MA3_PROFILE:
        parsed = parse_ma3_patch(data)
    else:
        parsed = {"rows": parse_patch(data)}
    source_hash = digest(data)
    ref = store.put(kind, {"source_sha256": source_hash, **parsed})
    return {"revision": ref, "source_sha256": source_hash}


def propose(store: Store, design: str, patch: str, base: str | None, data: bytes) -> dict:
    if store.head() != base:
        raise StateError("Candidate base does not equal the current committed head")
    store.get(design, "design")
    store.get(patch, "patch")
    candidate = store.put("candidate", {
        "design": design, "patch": patch, "base_revision": base, "mapping": parse_mapping(data),
    })
    return {"candidate": candidate, "base_revision": base}


def validation_body(store: Store, candidate_ref: str) -> dict:
    candidate = store.get(candidate_ref, "candidate")
    design = store.get(candidate["design"], "design")
    patch = store.get(candidate["patch"], "patch")
    report = compare(design["fixtures"], patch["rows"], candidate["mapping"])
    if "profile" in patch:
        report["patch_source"] = {key: value for key, value in patch.items() if key != "rows"}
    return {"candidate": candidate_ref, "inputs": candidate, "report": report}


def validate(store: Store, candidate_ref: str) -> dict:
    body = validation_body(store, candidate_ref)
    report = body["report"]
    validation = store.put("validation", body)
    return {
        "validation": validation, "candidate": candidate_ref,
        "valid": report["valid"], "counts": report["counts"],
        "error_count": sum(issue["severity"] == "error" for issue in report["issues"]),
    }


def checked_validation(store: Store, ref: str) -> dict:
    evidence = store.get(ref, "validation")
    try:
        expected = validation_body(store, evidence["candidate"])
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise StateError(f"Invalid stored validation inputs: {ref}") from error
    if encode(evidence) != encode(expected):
        raise StateError(f"Stored validation differs from its candidate and inputs: {ref}")
    return evidence


def compare_validations(store: Store, before: str, after: str) -> dict:
    old = checked_validation(store, before)
    new = old if before == after else checked_validation(store, after)
    design = old["inputs"]["design"]
    if design != new["inputs"]["design"]:
        raise StateError("Comparison requires the same design revision")
    return {
        "design": design,
        "before": {"candidate": old["candidate"], "validation": before, "valid": old["report"]["valid"]},
        "after": {"candidate": new["candidate"], "validation": after, "valid": new["report"]["valid"]},
        **patch_delta(old["report"], new["report"]),
    }


def explain_validation_overlaps(store: Store, ref: str) -> dict:
    evidence = checked_validation(store, ref)
    return {
        "validation": ref, "design": evidence["inputs"]["design"],
        "patch": evidence["inputs"]["patch"], "valid": evidence["report"]["valid"],
        **explain_overlaps(evidence["report"]),
    }


def audit_patch_identity(store: Store, before: str, after: str) -> dict:
    old = checked_validation(store, before)
    new = old if before == after else checked_validation(store, after)
    design = old["inputs"]["design"]
    if design != new["inputs"]["design"]:
        raise StateError("Identity audit requires the same design revision")
    if not old["report"]["valid"] or not new["report"]["valid"]:
        raise StateError("Identity audit requires two valid reports with complete fixture matches")
    profile = old["report"].get("patch_source", {}).get("profile", FIELD_PROFILE)
    if profile != new["report"].get("patch_source", {}).get("profile", FIELD_PROFILE):
        raise StateError("Identity audit requires the same patch profile")
    return {
        "design": design, "profile": profile,
        "before": {"validation": before, "patch": old["inputs"]["patch"]},
        "after": {"validation": after, "patch": new["inputs"]["patch"]},
        **audit_bindings(old["report"]["matches"], new["report"]["matches"]),
    }


def suggest_free_slots(
    store: Store, universe: int, start: int, width: int, *, patch: str | None, validation: str | None
) -> dict:
    if validation is not None:
        report = checked_validation(store, validation)["report"]
        uncertain = any(
            issue["severity"] == "error"
            and issue["code"] not in {"address_conflict", "gdtf_footprint_mismatch"}
            for issue in report["issues"]
        )
        occupied = [
            (match["patch"]["address"],
             match.get("footprint_check", {}).get("overlap_checked_footprint", match["patch"]["footprint"]))
            for match in report["matches"] if match["patch"]["universe"] == universe
        ]
        source = {"validation": validation}
    else:
        rows = store.get(patch, "patch")["rows"]
        occupied = [(row["address"], row["footprint"]) for row in rows if row["universe"] == universe]
        uncertain = False
        source = {"patch": patch}
    candidate, reason = free_range(None if uncertain else occupied, start, width)
    return {**source, "universe": universe, "start": start, "width": width,
            "candidate": candidate, "reason": reason}


def commit(store: Store, candidate_ref: str, validation_ref: str) -> dict:
    candidate = store.get(candidate_ref, "candidate")
    evidence = store.get(validation_ref, "validation")
    if evidence["candidate"] != candidate_ref:
        raise StateError("Validation belongs to a different candidate")
    if store.head() != candidate["base_revision"]:
        raise StateError("Stale candidate base. Propose against the current committed revision.")
    if not evidence["report"]["valid"]:
        raise StateError("Validation has blocking issues. Export the review and revise the inputs.")
    revision = store.put("revision", {
        "candidate": candidate_ref, "validation": validation_ref,
        "parent": candidate["base_revision"],
        "rows": handoff_rows(evidence["report"]["matches"]),
    })
    store.set_head(revision)
    return {"revision": revision, "candidate": candidate_ref, "validation": validation_ref}


def export(store: Store, ref: str, *, review: bool) -> dict:
    if review:
        evidence = store.get(ref, "validation")
        content = encode({"validation": ref, **evidence}) + "\n"
        media_type = "application/json"
    else:
        revision = store.get(ref, "revision")
        content = render_csv(revision["rows"])
        verify_csv(content.encode("utf-8"), revision["rows"])
        media_type = "text/csv"
    checksum = digest(content.encode("utf-8"))
    artifact = store.put("artifact", {
        "source": ref, "media_type": media_type, "sha256": checksum, "content": content,
    })
    return {"artifact": artifact, "source": ref, "media_type": media_type, "sha256": checksum}
