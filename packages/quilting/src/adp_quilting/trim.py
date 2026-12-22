"""Read-only comparison of measured block dimensions with a trim target."""

from .contract import fields, identifier, integer, reject


def check_trim(document, *, exact=False):
    """Report dimensional shortfalls and optional exact-fit details in eighth-inches."""
    fields(document, "units target blocks", "")
    if document["units"] != "eighth-inch":
        reject("/units", "Expected eighth-inch.")
    target = document["target"]
    basis = target.get("basis") if isinstance(target, dict) else None
    if basis == "finished":
        if "seam_allowance" not in target:
            reject("/target", "A finished target requires an explicit per-edge seam_allowance in eighth-inches.")
        fields(target, "basis width height seam_allowance", "/target")
        integer(target["seam_allowance"], "/target/seam_allowance", minimum=0)
        allowance = target["seam_allowance"]
    elif basis == "trim":
        if "seam_allowance" in target:
            reject("/target", "A trim target already includes the seams. Omit seam_allowance.")
        fields(target, "basis width height", "/target")
        allowance = 0
    else:
        reject("/target/basis", "Specify finished or trim.")

    axes = ("width", "height")
    trim = {}
    for axis in axes:
        integer(target[axis], f"/target/{axis}")
        trim[axis] = target[axis] + 2 * allowance
        integer(trim[axis], f"/target/{axis}")

    blocks = document["blocks"]
    if not isinstance(blocks, list) or not blocks:
        reject("/blocks", "Expected at least one measured block.")
    rows = []
    seen = set()
    for index, block in enumerate(blocks):
        path = f"/blocks/{index}"
        if isinstance(block, dict) and not all(axis in block for axis in axes):
            reject(path, "A measured block requires both width and height in eighth-inches.")
        fields(block, "id width height", path)
        identifier(block["id"], f"{path}/id")
        if block["id"] in seen:
            reject(f"{path}/id", "Duplicate measured block ID.")
        seen.add(block["id"])
        for axis in axes:
            integer(block[axis], f"{path}/{axis}")
        measured = {axis: block[axis] for axis in axes}
        shortfall = {axis: max(0, trim[axis] - measured[axis]) for axis in axes}
        row = {"id": block["id"], "measured": measured, "shortfall": shortfall}
        if exact:
            row["excess"] = {axis: max(0, measured[axis] - trim[axis]) for axis in axes}
            row["exact_match"] = measured == trim
        rows.append(row)
    return {"units": document["units"], "target_basis": basis, "trim_target": trim, "blocks": rows}
