"""Compare field ID bindings using one stored design as the fixture anchor."""


def binding(match: dict) -> dict:
    fixture = match["design"]
    patch = match["patch"]
    return {
        "fixture_uuid": fixture["uuid"],
        "basis": match["basis"],
        "patch_record": patch["record"],
        "layer_uuid": fixture["layer_uuid"],
        "position_uuid": fixture["position_uuid"],
        "universe": patch["universe"],
        "address": patch["address"],
    }


def audit_bindings(before: list[dict], after: list[dict]) -> dict:
    old = {match["patch"]["field_id"]: match for match in before}
    new = {match["patch"]["field_id"]: match for match in after}
    reassigned = [
        {"field_id": field_id, "before": binding(old[field_id]), "after": binding(new[field_id])}
        for field_id in sorted(old.keys() & new.keys())
        if old[field_id]["design"]["uuid"] != new[field_id]["design"]["uuid"]
    ]
    # Valid reports are one-to-one. Looking up the old owner of the new
    # fixture identifies a reciprocal swap without comparing every pair.
    old_owner = {match["design"]["uuid"]: field_id for field_id, match in old.items()}
    swaps = []
    for finding in reassigned:
        field_id = finding["field_id"]
        partner = old_owner[finding["after"]["fixture_uuid"]]
        if (field_id < partner and partner in new
                and new[partner]["design"]["uuid"] == finding["before"]["fixture_uuid"]):
            swaps.append([field_id, partner])
    return {
        "reassigned": reassigned,
        "reciprocal_swaps": swaps,
        "added_field_ids": sorted(new.keys() - old.keys()),
        "removed_field_ids": sorted(old.keys() - new.keys()),
    }
