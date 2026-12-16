"""Find a contiguous run among the occupied intervals in one DMX universe."""

LAST_SLOT = 512


def free_range(occupied, start: int, width: int) -> tuple[list[int] | None, str | None]:
    if start + width - 1 > LAST_SLOT:
        return None, "universe_boundary"
    if occupied is None:
        return None, "occupancy_unverified"

    intervals = []
    for address, footprint in occupied:
        if footprint is None or footprint < 1 or not 1 <= address <= address + footprint - 1 <= LAST_SLOT:
            return None, "occupancy_unverified"
        intervals.append((address, address + footprint - 1))

    candidate = start
    for first, last in sorted(intervals):
        if candidate + width - 1 < first:
            break
        candidate = max(candidate, last + 1)
    end = candidate + width - 1
    if end > LAST_SLOT:
        return None, "no_contiguous_space"
    return [candidate, end], None
