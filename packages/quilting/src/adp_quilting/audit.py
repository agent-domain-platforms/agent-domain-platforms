"""Audit independent tables against the rectangular assembly and cutting model."""

from collections import defaultdict

from .contract import DOMAIN, MAX_JSON_INTEGER, PROFILE, QuiltError, digest, fields, identifier, integer, ref, reference, reject

SEAM = 2  # Two eighth-inch units on each edge.


def piece_shape(piece, path):
    fields(piece, "fabric_id width height", path)
    identifier(piece["fabric_id"], f"{path}/fabric_id")
    for axis in ("width", "height"):
        integer(piece[axis], f"{path}/{axis}")


def size_shape(size, path):
    fields(size, "id grid assembly cuts purchases", path)
    identifier(size["id"], f"{path}/id")
    fields(size["grid"], "columns rows", f"{path}/grid")
    for axis in ("columns", "rows"):
        integer(size["grid"][axis], f"{path}/grid/{axis}")

    assembly = size["assembly"]
    quantities = "block_count panel_count finished_width finished_height"
    fields(assembly, f"size_id {quantities}", f"{path}/assembly")
    identifier(assembly["size_id"], f"{path}/assembly/size_id")
    for key in quantities.split():
        integer(assembly[key], f"{path}/assembly/{key}", minimum=0)

    for table, key, numbers in (
        ("cuts", "piece", "count width length"),
        ("purchases", "fabric_id", "length"),
    ):
        rows = size[table]
        if not isinstance(rows, list):
            reject(f"{path}/{table}", "Expected an array of table rows.")
        seen = set()
        for index, row in enumerate(rows):
            row_path = f"{path}/{table}/{index}"
            keys = f"size_id {key} {numbers}"
            if table == "cuts":
                keys += " fabric_id"
            fields(row, keys, row_path)
            identifiers = [name for name in keys.split() if name not in numbers.split()]
            for name in identifiers:
                identifier(row[name], f"{row_path}/{name}")
            for name in numbers.split():
                integer(row[name], f"{row_path}/{name}", minimum=0)
            if row[key] in seen:
                reject(f"{row_path}/{key}", f"Duplicate {table} row key.")
            seen.add(row[key])


def pattern_shape(pattern):
    fields(pattern, "id profile units seam_allowance block panel fabrics sizes", "")
    identifier(pattern["id"], "/id")
    if pattern["profile"] != PROFILE or pattern["units"] != "eighth-inch":
        reject("/profile", f"Expected {PROFILE} and units eighth-inch.")
    integer(pattern["seam_allowance"], "/seam_allowance")
    if pattern["seam_allowance"] != SEAM:
        reject("/seam_allowance", "This profile requires a quarter-inch seam allowance.")
    for name in ("block", "panel"):
        piece_shape(pattern[name], f"/{name}")

    fabrics = pattern["fabrics"]
    if not isinstance(fabrics, dict) or not fabrics:
        reject("/fabrics", "Expected a nonempty object keyed by fabric ID.")
    for name, fabric in fabrics.items():
        identifier(name, "/fabrics")
        path = f"/fabrics/{name}"
        fields(fabric, "usable_width purchase_increment", path)
        for key in ("usable_width", "purchase_increment"):
            integer(fabric[key], f"{path}/{key}")
    for name in ("block", "panel"):
        if pattern[name]["fabric_id"] not in fabrics:
            reject(f"/{name}/fabric_id", "Fabric must be registered.")

    sizes = pattern["sizes"]
    if not isinstance(sizes, list) or len(sizes) != 2:
        reject("/sizes", "This profile requires exactly two sizes.")
    for index, size in enumerate(sizes):
        size_shape(size, f"/sizes/{index}")
    if sizes[0]["id"] == sizes[1]["id"]:
        reject("/sizes/1/id", "Duplicate size ID.")


def ceil_div(numerator, denominator):
    return (numerator + denominator - 1) // denominator


def compare_row(actual, expected, path, issue):
    for field, value in expected.items():
        if actual[field] != value:
            code = "size_mismatch" if field == "size_id" else "value_mismatch"
            issue(code, f"{path}/{field}", value, actual[field])


def compare_table(rows, expected_rows, key, path, issue, unavailable=()):
    expected_by_key = {row[key]: row for row in expected_rows}
    for index, actual in enumerate(rows):
        row_path = f"{path}/{index}"
        row_key = actual[key]
        if row_key in expected_by_key:
            compare_row(actual, expected_by_key.pop(row_key), row_path, issue)
        elif row_key not in unavailable:
            issue("unexpected_row", row_path, None, actual)
    for row in expected_by_key.values():
        issue("missing_row", path, row, None)


def audit(pattern):
    """Return a deterministic audit with JSON Pointer paths and derived tables.

    Raises QuiltError for structurally unsupported input. An auditable pattern
    with disagreements or infeasible geometry returns valid=False.
    """
    return _evaluate(pattern, compare_declared=True)


def derive_tables(pattern):
    """Compute tables from geometry and fabrics without comparing published rows."""
    return _evaluate(pattern, compare_declared=False)


def _centered_margin(margin):
    return margin >= 2 and margin % 2 == 0


def grid_alternatives(pattern, index, current_grid):
    """Preview the nearest representable narrower and wider centered grids."""
    requested = pattern["sizes"][index]["grid"]
    columns, rows = requested["columns"], requested["rows"]
    block, panel = pattern["block"], pattern["panel"]
    panel_rows = panel["height"] // block["height"]
    if not _centered_margin(rows - panel_rows):
        return []
    minimum = panel["width"] // block["width"] + 2
    size = pattern["sizes"][index]

    def preview(offset):
        width = minimum + 2 * offset
        if width > MAX_JSON_INTEGER:
            return None
        grid = {"columns": width, "rows": rows}
        preview_size = {**size, "grid": grid}
        trial = {**pattern, "sizes": list(pattern["sizes"])}
        trial["sizes"][index] = preview_size
        derived = derive_tables(trial)
        if not derived["valid"]:
            return None
        table = derived["tables"][index]
        for name in ("assembly", "cuts", "purchases"):
            preview_size[name] = table[name]
        try:
            size_shape(preview_size, f"/sizes/{index}")
        except QuiltError:
            # Even a centered grid can exceed the supported numeric range.
            return None
        return {"grid": grid, "block_count": table["assembly"]["block_count"],
                "purchases": table["purchases"], "strips": table["strips"],
                "is_current_grid": grid == current_grid}

    lower_offset = (columns - 1 - minimum) // 2
    lower = preview(lower_offset) if lower_offset >= 0 else None
    if lower is None and lower_offset > 0:
        # For fixed rows, derived values do not decrease as columns increase.
        low, high = -1, lower_offset
        while high - low > 1:
            middle = (low + high) // 2
            option = preview(middle)
            if option is None:
                high = middle
            else:
                low, lower = middle, option
    upper = preview(max(0, (columns - minimum) // 2 + 1))
    return [option for option in (lower, upper) if option is not None]


def _evaluate(pattern, *, compare_declared):
    pattern_shape(pattern)
    block, panel, fabrics = (pattern[name] for name in ("block", "panel", "fabrics"))
    findings = []
    tables = []

    panel_spans = []
    for axis in ("width", "height"):
        cells, remainder = divmod(panel[axis], block[axis])
        if remainder or cells < 1:
            findings.append({
                "code": "panel_not_aligned",
                "path": f"/panel/{axis}",
                "block_dimension": block[axis],
                "observed": panel[axis],
            })
        panel_spans.append(cells)
    if findings:
        return {"valid": False, "findings": findings, "tables": tables}
    panel_columns, panel_rows = panel_spans

    for index, size in enumerate(pattern["sizes"]):
        size_id = size["id"]
        path = f"/sizes/{index}"

        def issue(code, location, expected, observed):
            findings.append({
                "code": code, "path": location, "size_id": size_id,
                "expected": expected, "observed": observed,
            })

        columns, rows = size["grid"]["columns"], size["grid"]["rows"]
        margins = (columns - panel_columns, rows - panel_rows)
        if not all(map(_centered_margin, margins)):
            issue("panel_not_centered", f"{path}/grid",
                  "An equal margin of at least one block on opposing sides.", size["grid"])
            continue
        block_count = columns * rows - panel_columns * panel_rows
        assembly = {
            "size_id": size_id, "block_count": block_count, "panel_count": 1,
            "finished_width": columns * block["width"],
            "finished_height": rows * block["height"],
        }
        if compare_declared:
            compare_row(size["assembly"], assembly, f"{path}/assembly", issue)
        cuts, strip_plan = [], []
        fabric_lengths = defaultdict(int)
        unavailable = set()
        for name, piece, count in (("block", block, block_count), ("panel", panel, 1)):
            fabric_id = piece["fabric_id"]
            cut_width = piece["width"] + 2 * SEAM
            cut_length = piece["height"] + 2 * SEAM
            cuts.append({
                "size_id": size_id, "piece": name, "fabric_id": fabric_id,
                "count": count, "width": cut_width, "length": cut_length,
            })
            width = fabrics[fabric_id]["usable_width"]
            per_strip = width // cut_width
            if per_strip == 0:
                issue("cut_exceeds_usable_width", f"/fabrics/{fabric_id}/usable_width", cut_width, width)
                unavailable.add(fabric_id)
                continue
            strips = ceil_div(count, per_strip)
            consumed_length = strips * cut_length
            strip_plan.append({
                "piece": name, "fabric_id": fabric_id, "pieces_per_strip": per_strip,
                "strips": strips, "consumed_length": consumed_length,
            })
            fabric_lengths[fabric_id] += consumed_length
        if compare_declared:
            compare_table(size["cuts"], cuts, "piece", f"{path}/cuts", issue)

        purchases = []
        for fabric_id, length in sorted(fabric_lengths.items()):
            if fabric_id in unavailable:
                continue
            increment = fabrics[fabric_id]["purchase_increment"]
            purchases.append({
                "size_id": size_id, "fabric_id": fabric_id,
                "length": ceil_div(length, increment) * increment,
            })
        if compare_declared:
            compare_table(size["purchases"], purchases, "fabric_id", f"{path}/purchases", issue, unavailable)
        tables.append({
            "size_id": size_id, "assembly": assembly, "cuts": cuts,
            "strips": strip_plan, "purchases": purchases,
        })
    return {"valid": not findings, "findings": findings, "tables": tables}


def revision_ref(pattern, parent, changed_size):
    return ref("revision", {"pattern": pattern, "parent": parent, "changed_size": changed_size})


def verify_export(export):
    """Independently re-read a JSON export, verify its content ID and re-audit its tables."""
    fields(export, "artifact sha256 document", "")
    reference(export["artifact"], "artifact", "/artifact")
    document = export["document"]
    fields(document, "domain revision parent changed_size pattern tables", "/document")
    if document["domain"] != DOMAIN:
        reject("/document/domain", f"Expected {DOMAIN}.")
    report = audit(document["pattern"])
    if not report["valid"]:
        raise QuiltError("export_invalid", "The exported pattern failed audit.", findings=report["findings"])
    parent, changed_size = document["parent"], document["changed_size"]
    if parent is not None:
        reference(parent, "revision", "/document/parent")
        identifier(changed_size, "/document/changed_size")
        if changed_size not in {size["id"] for size in document["pattern"]["sizes"]}:
            reject("/document/changed_size", "Expected a size ID in the exported pattern.")
    elif changed_size is not None:
        reject("/document/changed_size", "An initial revision has no changed size.")
    if document["revision"] != revision_ref(document["pattern"], parent, changed_size):
        raise QuiltError("export_invalid", "Revision reference does not match the exported content.")
    # JSON digests distinguish booleans from numerically equal integers.
    if digest(document["tables"]) != digest(report["tables"]):
        raise QuiltError("export_invalid", "Exported tables differ from the recomputed tables.")
    if export["sha256"] != digest(document) or export["artifact"] != ref("artifact", document):
        raise QuiltError("export_invalid", "Artifact reference or SHA-256 does not match the exported content.")
    return {"valid": True, "artifact": export["artifact"], "revision": document["revision"]}
