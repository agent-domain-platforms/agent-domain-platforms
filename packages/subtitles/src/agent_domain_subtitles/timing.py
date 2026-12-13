"""Read-only timing diagnosis from human-selected SRT cue ranges."""

from fractions import Fraction
from itertools import accumulate

from .recut import ReviewError, parse_srt

TRACKS = ("reference", "candidate")
MIN_ANCHORS = 4


def diagnose_timing(reference, candidate, anchors, *, tolerance_ms):
    if type(tolerance_ms) is not int or tolerance_ms < 0:
        raise ReviewError("INVALID_TOLERANCE", "Use a nonnegative tolerance in integer milliseconds")
    if not isinstance(anchors, list):
        raise ReviewError("INVALID_ANCHORS", "Expected a list of paired cue ranges")

    cues = {name: parse_srt(text, name) for name, text in zip(TRACKS, (reference, candidate))}
    indexes = {name: {cue["number"]: pos for pos, cue in enumerate(track)} for name, track in cues.items()}
    previous = {name: (-1, -1) for name in TRACKS}
    observations = []
    for index, anchor in enumerate(anchors, 1):
        if not isinstance(anchor, dict) or set(anchor) != set(TRACKS):
            raise ReviewError("INVALID_ANCHORS", "Each anchor must have reference and candidate ranges", anchor=index)
        windows = {}
        for name in TRACKS:
            span = anchor[name]
            if (not isinstance(span, list) or len(span) != 2
                    or any(type(number) is not int or number not in indexes[name] for number in span)):
                raise ReviewError("INVALID_ANCHORS", "Use two existing cue numbers for each inclusive range",
                                  anchor=index, track=name)
            first, last = (indexes[name][number] for number in span)
            prior_last, prior_end = previous[name]
            start = cues[name][first]["start_ms"]
            if not prior_last < first <= last or start < prior_end:
                raise ReviewError("INVALID_ANCHORS", "Cue ranges must be ordered and non-overlapping in both tracks",
                                  anchor=index, track=name)
            end = max(cue["end_ms"] for cue in cues[name][first:last + 1])
            previous[name] = (last, end)
            windows[name] = [start, end]
        observations.append((anchor, windows))

    # Adding the bounds gives twice the midpoint in ms, with no rounding.
    time = [sum(windows["reference"]) for _, windows in observations]
    delta = [sum(windows["candidate"]) - sum(windows["reference"]) for _, windows in observations]
    model = _classify(time, delta, tolerance_ms * 2)
    return {
        "profile": "srt-manual-anchor-timing-v1", "tolerance_ms": tolerance_ms, **model,
        "observations": [
            {"cue_ranges": anchor, "windows_ms": windows,
             "reference_midpoint_ms": x / 2, "candidate_minus_reference_ms": y / 2}
            for (anchor, windows), x, y in zip(observations, time, delta)
        ],
    }


def _classify(time, delta, tolerance):
    if len(time) < MIN_ANCHORS:
        return {"classification": "hold", "reason": "insufficient_anchors", "minimum_anchors": MIN_ANCHORS}

    low, high = min(delta), max(delta)
    if high - low <= 2 * tolerance:
        return {"classification": "fixed_offset", "offset_ms": (low + high) / 4,
                "max_residual_ms": (high - low) / 4}

    drift = _linear_fit(time, delta, tolerance)
    splits = _step_splits(delta, tolerance)
    if drift and not splits:
        return {"classification": "linear_drift", **drift}
    if not drift and len(splits) == 1:
        split, before, after = splits[0]
        return {
            "classification": "single_step", "before_offset_ms": before, "after_offset_ms": after,
            "step_ms": after - before, "reference_midpoint_bracket_ms": [time[split - 1] / 2, time[split] / 2],
        }
    return {"classification": "hold", "reason": "ambiguous_models" if drift or splits else "no_supported_fit"}


def _linear_fit(time, delta, tolerance):
    count = len(time)
    x_total, y_total = sum(time), sum(delta)
    covariance = count * sum(x * y for x, y in zip(time, delta)) - x_total * y_total
    variance = count * sum(x * x for x in time) - x_total * x_total
    slope = Fraction(covariance, variance)
    intercept = (y_total - slope * x_total) / count
    residual = max(abs(y - slope * x - intercept) for x, y in zip(time, delta))
    if residual > tolerance:
        return None
    return {
        "drift_ms_per_minute": float(slope * 60_000),
        "offset_at_first_reference_midpoint_ms": float((slope * time[0] + intercept) / 2),
        "max_residual_ms": float(residual / 2),
    }


def _step_splits(delta, tolerance):
    left_low, left_high = list(accumulate(delta, min)), list(accumulate(delta, max))
    right_low, right_high = list(accumulate(reversed(delta), min)), list(accumulate(reversed(delta), max))
    fits = []
    for split in range(2, len(delta) - 1):
        before_index = split - 1
        after_index = len(delta) - split - 1
        before = left_low[before_index], left_high[before_index]
        after = right_low[after_index], right_high[after_index]
        if max(before[1] - before[0], after[1] - after[0]) <= 2 * tolerance:
            fits.append((split, sum(before) / 4, sum(after) / 4))
    return fits
