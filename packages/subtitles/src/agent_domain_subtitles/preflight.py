"""Inspect overlaps and short cues in an original SRT without editing it."""

from collections import Counter

from .recut import ReviewError, parse_srt, sha256


def preflight_srt(text, track, *, min_duration_ms=None):
    if min_duration_ms is not None and (type(min_duration_ms) is not int or min_duration_ms < 0):
        raise ReviewError("INVALID_ARGUMENT", "Minimum duration must be a nonnegative integer in milliseconds")
    cues = parse_srt(text, track)
    active = []
    pairs = []
    counts = Counter()
    for second in cues:
        start = second["start_ms"]
        active = [first for first in active if first["end_ms"] > start]
        for first in active:
            counts.update((first["number"], second["number"]))
            pairs.append((first, second))
        active.append(second)

    overlaps = []
    for first, second in pairs:
        start = second["start_ms"]
        end = min(first["end_ms"], second["end_ms"])
        trim = None
        if (counts[first["number"]] == counts[second["number"]] == 1
                and first["start_ms"] < start < first["end_ms"] < second["end_ms"]):
            trim = {"cue_number": first["number"], "end_ms": start}
        overlaps.append({
            "first_cue_number": first["number"],
            "first_ms": [first["start_ms"], first["end_ms"]],
            "second_cue_number": second["number"],
            "second_ms": [start, second["end_ms"]],
            "overlap_ms": [start, end],
            "trim_candidate": trim,
        })
    result = {
        "profile": "srt-overlap-preflight-v1",
        "track": track,
        "source_sha256": sha256(text.encode("utf-8")),
        "cue_count": len(cues),
        "overlaps": overlaps,
    }
    if min_duration_ms is not None:
        short_cues = []
        for cue in cues:
            start, end = cue["start_ms"], cue["end_ms"]
            if end - start < min_duration_ms:
                short_cues.append({"cue_number": cue["number"], "start_ms": start,
                                   "end_ms": end, "duration_ms": end - start})
        result["min_duration_ms"] = min_duration_ms
        result["short_cues"] = short_cues
    return result
