"""Count identical rectangular cuts from finite sheets without changing state."""

from .audit import ceil_div
from .contract import fields, identifier, integer, reject


def _cut_dimensions(piece):
    basis = piece.get("basis") if isinstance(piece, dict) else None
    if basis == "cut":
        fields(piece, "basis width length", "/piece")
        allowance = 0
    elif basis == "finished":
        fields(piece, "basis width length seam_allowance", "/piece")
        allowance = piece["seam_allowance"]
        integer(allowance, "/piece/seam_allowance", minimum=0)
    else:
        reject("/piece/basis", "Specify cut or finished.")
    dimensions = []
    for axis in ("width", "length"):
        integer(piece[axis], f"/piece/{axis}")
        dimension = piece[axis] + 2 * allowance
        integer(dimension, f"/piece/{axis}")
        dimensions.append(dimension)
    return dimensions


def check_cut_stock(document):
    """Count pieces on each sheet grid and report the remaining demand."""
    fields(document, "units piece orientation required_count stock", "")
    if document["units"] != "eighth-inch":
        reject("/units", "Expected eighth-inch.")
    orientation = document["orientation"]
    if orientation not in ("fixed", "uniform-quarter-turn"):
        reject("/orientation", "Specify fixed or uniform-quarter-turn.")
    required = document["required_count"]
    integer(required, "/required_count")
    cut_width, cut_length = _cut_dimensions(document["piece"])
    stock = document["stock"]
    if not isinstance(stock, list) or not stock:
        reject("/stock", "Expected at least one stock group.")

    groups = []
    seen = set()
    total = 0
    for index, group in enumerate(stock):
        path = f"/stock/{index}"
        fields(group, "id sheets width length edge_trim", path)
        identifier(group["id"], f"{path}/id")
        if group["id"] in seen:
            reject(f"{path}/id", "Duplicate stock group ID.")
        seen.add(group["id"])
        for key in ("width", "length"):
            integer(group[key], f"{path}/{key}")
        for key in ("sheets", "edge_trim"):
            integer(group[key], f"{path}/{key}", minimum=0)
        width = group["width"] - 2 * group["edge_trim"]
        length = group["length"] - 2 * group["edge_trim"]
        if min(width, length) <= 0:
            reject(f"{path}/edge_trim", "Edge trimming must leave positive usable width and length.")
        across, along = width // cut_width, length // cut_length
        rotated = False
        if orientation == "uniform-quarter-turn":
            turned_across, turned_along = width // cut_length, length // cut_width
            if turned_across * turned_along > across * along:
                across, along = turned_across, turned_along
                rotated = True
        per_sheet = across * along
        capacity = per_sheet * group["sheets"]
        integer(per_sheet, f"{path}/pieces_per_sheet", minimum=0)
        integer(capacity, f"{path}/capacity", minimum=0)
        total += capacity
        integer(total, "/capacity", minimum=0)
        groups.append({
            "id": group["id"], "sheets": group["sheets"], "usable_width": width,
            "usable_length": length, "rotated": rotated, "across": across, "along": along,
            "pieces_per_sheet": per_sheet, "capacity": capacity,
        })

    shortfall = max(0, required - total)
    for group in groups:
        per_sheet = group["pieces_per_sheet"]
        group["sheets_needed_if_only_group"] = ceil_div(required, per_sheet) if per_sheet else None
        group["extra_sheets_if_covering_shortfall"] = ceil_div(shortfall, per_sheet) if per_sheet else None
    return {
        "units": document["units"], "orientation": orientation,
        "cut": {"width": cut_width, "length": cut_length}, "required_count": required,
        "capacity": total, "shortfall": shortfall, "sufficient": shortfall == 0, "stock": groups,
    }
