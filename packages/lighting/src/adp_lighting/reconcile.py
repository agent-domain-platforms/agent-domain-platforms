"""Deterministic fixture matching and field patch validation."""

import csv
import io
from collections import defaultdict

from .inputs import MAX_FIXTURES, InputError

HANDOFF_FIELDS = (
    "fixture_uuid", "design_name", "layer_uuid", "layer",
    "position_uuid", "position", "field_id", "universe", "address", "footprint",
)


def index_by(rows: list[dict], key: str) -> dict[str, list[dict]]:
    index = defaultdict(list)
    for row in rows:
        if row[key]:
            index[row[key]].append(row)
    return index


def compare(design: list[dict], patch: list[dict], mapping: dict[str, str]) -> dict:
    issues = []
    matched = []
    widths = {row["record"]: row["footprint"] for row in patch}

    def issue(code, severity="error", **details):
        issues.append({"code": code, "severity": severity, **details})

    by_uuid = index_by(design, "uuid")
    patch_ids = index_by(patch, "field_id")
    patch_uuids = index_by(patch, "uuid")
    design_names = index_by(design, "name")
    for rows_by_key, code in (
        (by_uuid, "duplicate_design_uuid"),
        (patch_ids, "duplicate_field_id"),
        (patch_uuids, "duplicate_patch_uuid"),
        (design_names, "same_design_name"),
        (index_by(patch, "name"), "same_patch_name"),
    ):
        severity = "info" if code.startswith("same_") else "error"
        for key, rows in rows_by_key.items():
            if len(rows) > 1:
                issue(code, severity, value=key, records=[row["record"] for row in rows])

    for field_id in sorted(mapping.keys() - patch_ids.keys()):
        issue("mapping_field_missing", field_id=field_id, uuid=mapping[field_id])

    claimed = defaultdict(list)
    provisional = []
    for field in patch:
        field_id = field["field_id"]
        explicit = mapping.get(field_id)
        given = field["uuid"]
        context = {"field_id": field_id, "patch_record": field["record"]}
        if len(patch_ids[field_id]) > 1 or (given and len(patch_uuids[given]) > 1):
            continue
        if explicit and given and explicit != given:
            issue("conflicting_identity", csv_uuid=given, mapped_uuid=explicit, **context)
            continue
        identity = given or explicit
        if not identity:
            suggestions = design_names.get(field["name"], [])
            issue(
                "identity_required",
                candidate_uuids=[row["uuid"] for row in suggestions[:10]],
                candidate_count=len(suggestions),
                **context,
            )
            continue
        targets = by_uuid.get(identity, [])
        if len(targets) != 1:
            code = "unknown_design_uuid" if not targets else "ambiguous_design_uuid"
            issue(code, uuid=identity, **context)
            continue
        claimed[identity].append(field["record"])
        basis = "uuid+mapping" if given and explicit else ("uuid" if given else "mapping")
        provisional.append((targets[0], field, basis))

    for identity, records in claimed.items():
        if len(records) > 1:
            issue("multiple_fields_for_fixture", uuid=identity, patch_records=records)

    for fixture, field, basis in provisional:
        if len(claimed[fixture["uuid"]]) != 1:
            continue
        match = {"design": fixture, "patch": field, "basis": basis}
        matched.append(match)
        if "gdtf" in fixture or field["footprint"] is None:
            finding = check_footprint(fixture, field, issue)
            if finding is not None:
                match["footprint_check"] = finding
                widths[field["record"]] = max(field["footprint"] or 0, finding["gdtf_footprint"])
        previous = (fixture["universe"], fixture["address"])
        current = (field["universe"], field["address"])
        if previous != current:
            issue(
                "address_added" if previous[0] is None else "address_changed",
                "info", uuid=fixture["uuid"], patch_record=field["record"],
                previous=list(previous), proposed=list(current),
            )

    paired = {row["design"]["uuid"] for row in matched}
    paired_records = {row["patch"]["record"] for row in matched}
    for fixture in design:
        if fixture["uuid"] not in paired:
            issue("design_fixture_unpaired", uuid=fixture["uuid"], design_record=fixture["record"])

    # The prior interval with the greatest endpoint is a conflict witness.
    # Keeping one witness per new interval bounds the report for dense patches.
    active = None
    active_end = None
    for field in sorted(patch, key=lambda row: (row["universe"], row["address"], row["record"])):
        width = widths[field["record"]]
        if width is None:
            continue
        end = field["address"] + width - 1
        if end > 512:
            issue("footprint_crosses_universe", patch_record=field["record"],
                  universe=field["universe"], address=field["address"], footprint=width)
        if active is None or field["universe"] != active["universe"]:
            active, active_end = field, end
            continue
        if field["address"] <= active_end:
            issue(
                "address_conflict", universe=field["universe"],
                patch_records=[active["record"], field["record"]],
                overlap=[field["address"], min(end, active_end)],
            )
        if end > active_end:
            active, active_end = field, end

    return {
        "valid": not any(item["severity"] == "error" for item in issues),
        "counts": {"design": len(design), "patch": len(patch), "matched": len(matched)},
        "matches": matched,
        "unpaired_design": [row for row in design if row["uuid"] not in paired],
        "unpaired_patch": [row for row in patch if row["record"] not in paired_records],
        "issues": issues,
    }


def check_footprint(fixture: dict, field: dict, issue) -> dict | None:
    context = {"uuid": fixture["uuid"], "patch_record": field["record"]}
    evidence = fixture.get("gdtf")
    if evidence is None:
        issue("gdtf_check_required", **context, message="Import the MVR with --with-gdtf")
        return None
    if "source_mode" in field and field["source_mode"] != fixture["gdtf_mode"]:
        issue("gdtf_mode_mismatch", **context, csv_mode=field["source_mode"],
              design_mode=fixture["gdtf_mode"])
        return None
    if "error" in evidence:
        issue(evidence["error"], **context, mode=fixture["gdtf_mode"],
              resource=fixture["gdtf_resource"], message=evidence["message"])
        return None
    if "source_fixture_type" in field and field["source_fixture_type"] != evidence["fixture_type"]:
        issue("gdtf_fixture_type_mismatch", **context, csv_type=field["source_fixture_type"],
              gdtf_type=evidence["fixture_type"])
        return None
    declared = field["footprint"]
    expected = evidence["footprint"]
    if declared is not None and declared != expected:
        issue("gdtf_footprint_mismatch", **context, declared=declared, derived=expected,
              mode=fixture["gdtf_mode"])
    return {
        "mode": fixture["gdtf_mode"],
        "resource": fixture["gdtf_resource"],
        "fixture_type": evidence["fixture_type"],
        "source_sha256": evidence["source_sha256"],
        "csv_footprint": declared,
        "gdtf_footprint": expected,
        "overlap_checked_footprint": max(declared or 0, expected),
    }


def handoff_rows(matches: list[dict]) -> list[dict]:
    rows = []
    for match in sorted(matches, key=lambda row: row["design"]["uuid"]):
        design, field = match["design"], match["patch"]
        rows.append({
            "fixture_uuid": design["uuid"], "design_name": design["name"],
            "layer_uuid": design["layer_uuid"], "layer": design["layer"],
            "position_uuid": design["position_uuid"], "position": design["position"],
            "field_id": field["field_id"], "universe": field["universe"],
            "address": field["address"],
            "footprint": (match["footprint_check"]["gdtf_footprint"]
                          if "footprint_check" in match else field["footprint"]),
        })
    return rows


def render_csv(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=HANDOFF_FIELDS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def verify_csv(data: bytes, rows: list[dict]) -> int:
    """Re-read a handoff and compare its records with the committed snapshot."""
    try:
        stream = io.StringIO(data.decode("utf-8"), newline="")
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != HANDOFF_FIELDS:
            raise InputError("Handoff CSV has an incorrect header")
        actual = list(reader)
    except (UnicodeError, csv.Error) as error:
        raise InputError(f"Invalid handoff CSV: {error}") from error
    if len(actual) > MAX_FIXTURES or len(actual) != len(rows):
        raise InputError("Handoff CSV record count differs from the committed snapshot")
    for record, (line, expected) in enumerate(zip(actual, rows), start=2):
        if line != [str(expected[key]) for key in HANDOFF_FIELDS]:
            raise InputError(f"Handoff CSV record {record} differs from the committed snapshot")
    return len(actual)
