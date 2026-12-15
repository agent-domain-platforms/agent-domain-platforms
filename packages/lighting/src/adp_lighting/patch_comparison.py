"""Compare complete GDTF-checked patch reports from one design revision."""

from itertools import groupby

from .store import StateError

COMPARABLE_ERRORS = {"address_conflict", "gdtf_footprint_mismatch"}


def patch_findings(report: dict) -> tuple[dict, dict]:
    if "patch_source" in report:
        raise StateError("Comparison requires the default field CSV profile")
    for issue in report["issues"]:
        if issue["severity"] == "error" and issue["code"] not in COMPARABLE_ERRORS:
            raise StateError(f"Cannot compare an incomplete or unsupported patch: {issue['code']}")
    if report["unpaired_design"] or report["unpaired_patch"]:
        raise StateError("Comparison requires a complete fixture match")

    widths = {}
    occupied = {}
    overlaps = {}
    for match in report["matches"]:
        if "footprint_check" not in match:
            raise StateError("Both candidates need GDTF footprint checking")
        check = match["footprint_check"]
        field = match["patch"]
        declared, gdtf = check["csv_footprint"], check["gdtf_footprint"]
        if declared != gdtf:
            widths[match["design"]["uuid"]] = {"declared": declared, "gdtf": gdtf}

        universe = field["universe"]
        width = check["overlap_checked_footprint"]
        slots = ((1 << width) - 1) << (field["address"] - 1)
        present = occupied.get(universe, 0)
        overlaps[universe] = overlaps.get(universe, 0) | (slots & present)
        occupied[universe] = present | slots
    return widths, overlaps


def patch_delta(before: dict, after: dict) -> dict:
    old_widths, old_overlaps = patch_findings(before)
    new_widths, new_overlaps = patch_findings(after)
    widths = {"resolved": [], "persisted": [], "introduced": []}
    for uuid in sorted(old_widths.keys() | new_widths.keys()):
        old = old_widths.get(uuid)
        new = new_widths.get(uuid)
        status = "introduced" if old is None else "resolved" if new is None else "persisted"
        widths[status].append({"uuid": uuid, "before": old, "after": new})

    conflicts = {"resolved": [], "persisted": [], "introduced": []}
    for universe in sorted(old_overlaps.keys() | new_overlaps.keys()):
        old = old_overlaps.get(universe, 0)
        new = new_overlaps.get(universe, 0)
        for status, mask in (
            ("resolved", old & ~new), ("persisted", old & new), ("introduced", new & ~old),
        ):
            if not mask:
                continue
            for occupied, offsets in groupby(range(mask.bit_length()), key=lambda i: bool(mask & (1 << i))):
                if occupied:
                    run = list(offsets)
                    conflicts[status].append({"universe": universe, "slots": [run[0] + 1, run[-1] + 1]})
    return {"footprint_mismatches": widths, "address_conflicts": conflicts}
