"""Compare usable bolt widths without changing a pattern or revision."""

from .audit import derive_tables, pattern_shape
from .contract import QuiltError, identifier, integer


def compare_fabric_widths(pattern, size_id, fabric_id, first_width, second_width):
    """Recompute the selected fabric's fixed-direction cut plan at two widths."""
    pattern_shape(pattern)
    identifier(size_id, "/size_id")
    identifier(fabric_id, "/fabric_id")
    integer(first_width, "/first_width")
    integer(second_width, "/second_width")
    if size_id not in {size["id"] for size in pattern["sizes"]}:
        raise QuiltError("unknown_size", f"Unknown size: {size_id}.")
    if fabric_id not in {pattern["block"]["fabric_id"], pattern["panel"]["fabric_id"]}:
        raise QuiltError("unknown_fabric", "The fabric is not assigned to a cut group.")

    scenarios = []
    for width in (first_width, second_width):
        fabrics = pattern["fabrics"]
        trial = {**pattern, "fabrics": {**fabrics, fabric_id: {**fabrics[fabric_id], "usable_width": width}}}
        derived = derive_tables(trial)
        table = next((row for row in derived["tables"] if row["size_id"] == size_id), None)
        if table is None:
            raise QuiltError("invalid_grid", "The selected grid cannot be evaluated.",
                             findings=[item for item in derived["findings"]
                                       if item.get("size_id", size_id) == size_id])
        purchase = next((row for row in table["purchases"] if row["fabric_id"] == fabric_id), None)
        if purchase is None:
            findings = [item for item in derived["findings"]
                        if item.get("size_id") == size_id
                        and item["path"] == f"/fabrics/{fabric_id}/usable_width"]
            scenarios.append({"width_ticks": width, "feasible": False, "findings": findings})
            continue
        plan = [row for row in table["strips"] if row["fabric_id"] == fabric_id]
        scenarios.append({
            "width_ticks": width, "feasible": True,
            "strips": sum(row["strips"] for row in plan),
            "consumed_ticks": sum(row["consumed_length"] for row in plan),
            "purchase_ticks": purchase["length"], "strip_plan": plan,
        })
    return {"size_id": size_id, "fabric_id": fabric_id, "units": pattern["units"],
            "purchase_increment_ticks": pattern["fabrics"][fabric_id]["purchase_increment"],
            "scenarios": scenarios}
