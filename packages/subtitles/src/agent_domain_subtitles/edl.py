"""Read the video-only, 25 fps deletion subset of Premiere CMX 3600 EDL."""

import re

from .recut import ReviewError, sha256

FPS = 25
FRAME_MS = 1000 // FPS
CLIP_NAME = re.compile(r"\*[ \t]*FROM CLIP NAME:[ \t]*(.+)")
REEL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,31}")


def _frame(value, field, **details):
    match = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9]):([0-2][0-9])", value)
    if not match or int(match[4]) >= FPS:
        raise ReviewError("INVALID_EDL_TIMECODE", "Expected a 25 fps non-drop HH:MM:SS:FF timecode",
                          field=field, value=value, **details)
    hours, minutes, seconds, frames = map(int, match.groups())
    return ((hours * 60 + minutes) * 60 + seconds) * FPS + frames


def import_edl(data, *, fps, source_start, source_end, record_start, record_end, reel, clip_name):
    """Return proposed cuts and the source/record frames used to derive them."""
    if fps != FPS:
        raise ReviewError("UNSUPPORTED_EDL", "This profile requires an explicit frame rate of 25 fps")
    if not REEL.fullmatch(reel) or reel.upper() in {"BL", "BLACK", "FILLER"} or not clip_name.strip():
        raise ReviewError("INVALID_EDL_SOURCE", "Provide one source reel and its source clip name")
    source_first = _frame(source_start, "source-start")
    source_last = _frame(source_end, "source-end")
    record_first = _frame(record_start, "record-start")
    record_last = _frame(record_end, "record-end")
    if source_first >= source_last or record_first >= record_last:
        raise ReviewError("INVALID_EDL_BOUNDS", "Source and record bounds must have positive duration")

    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    if "\r" in text or "\x00" in text:
        raise ReviewError("INVALID_EDL", "Expected UTF-8 EDL with LF or CRLF line endings")
    lines = [(number, line.strip()) for number, line in enumerate(text.split("\n"), 1) if line.strip()]
    if lines and lines[0][1].startswith("TITLE:"):
        lines = lines[1:]
    if not lines or lines[0][1] != "FCM: NON-DROP FRAME":
        raise ReviewError("UNSUPPORTED_EDL", "Expected an explicit FCM: NON-DROP FRAME header")

    cuts = []
    events = []
    source_cursor, record_cursor = source_first, record_first
    previous_event = 0
    for line_no, line in lines[1:]:
        name = CLIP_NAME.fullmatch(line)
        if name:
            if not events or "clip_name" in events[-1] or name[1] != clip_name:
                raise ReviewError("INVALID_EDL_SOURCE", "Expected one matching source clip name per event",
                                  line=line_no)
            events[-1]["clip_name"] = clip_name
            continue
        parts = line.split()
        if len(parts) != 8 or not re.fullmatch(r"[0-9]{3}", parts[0]) or parts[2:4] != ["V", "C"]:
            raise ReviewError("UNSUPPORTED_EDL", "Expected a video-only cut event without effects or extra directives",
                              line=line_no)
        if events and "clip_name" not in events[-1]:
            raise ReviewError("INVALID_EDL_SOURCE", "Missing source clip name", line=events[-1]["line"])
        event = int(parts[0])
        if event <= previous_event or parts[1] != reel:
            raise ReviewError("INVALID_EDL_SOURCE", "Expected increasing event numbers and one matching reel",
                              line=line_no, event=event)
        fields = ("source-in", "source-out", "record-in", "record-out")
        src_in, src_out, rec_in, rec_out = (
            _frame(value, field, line=line_no) for value, field in zip(parts[4:], fields)
        )
        if not source_cursor <= src_in < src_out <= source_last:
            raise ReviewError("INVALID_EDL_SOURCE", "Source clips must be ordered, non-overlapping and in bounds",
                              line=line_no)
        if rec_in != record_cursor or not rec_in < rec_out <= record_last:
            raise ReviewError("INVALID_EDL_RECORD", "Record clips must tile the supplied record range",
                              line=line_no)
        if src_out - src_in != rec_out - rec_in:
            raise ReviewError("UNSUPPORTED_EDL", "Source and record durations differ. Speed changes are unsupported",
                              line=line_no)
        if src_in > source_cursor:
            cuts.append(_cut(source_cursor, src_in, source_first))
        events.append({"event": event, "line": line_no, "source_frames": [src_in, src_out],
                       "record_frames": [rec_in, rec_out]})
        source_cursor, record_cursor, previous_event = src_out, rec_out, event

    if not events or "clip_name" not in events[-1]:
        raise ReviewError("INVALID_EDL_SOURCE", "Expected events with matching source clip names")
    if record_cursor != record_last:
        raise ReviewError("INVALID_EDL_RECORD", "The final event must reach record-end")
    if source_cursor < source_last:
        cuts.append(_cut(source_cursor, source_last, source_first))
    if not cuts:
        raise ReviewError("NO_DELETIONS", "Source coverage has no gaps to propose")
    return {
        "profile": "premiere-cmx3600-video-25-ndf-v1",
        "edl_sha256": sha256(data), "fps": FPS, "milliseconds_per_frame": FRAME_MS,
        "rounding": "exact", "reel": reel, "clip_name": clip_name,
        "source_bounds_frames": [source_first, source_last],
        "record_bounds_frames": [record_first, record_last],
        "events": events, "cuts": cuts,
    }


def _cut(start, end, source_first):
    return {"start_ms": (start - source_first) * FRAME_MS, "end_ms": (end - source_first) * FRAME_MS}
