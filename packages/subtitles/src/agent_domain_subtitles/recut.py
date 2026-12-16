"""SRT parsing, source-clock mapping and independently checked exports."""

import hashlib
import io
import json
import re
import zipfile
from bisect import bisect_left, bisect_right

LANGUAGES = ("ko", "en")
PROFILE = "ko-en-srt-deletion-v1"
STAMP = r"[0-9]{2}:[0-5][0-9]:[0-5][0-9],[0-9]{3}"
TIME_LINE = re.compile(rf"({STAMP}) --> ({STAMP})")
CUE_NUMBER = re.compile(r"[1-9][0-9]{0,8}")
MAX_END_MS = 360_000_000


class ReviewError(ValueError):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def reference(kind, value):
    return f"{kind}-{sha256(json_text(value).encode('utf-8'))}"


def _milliseconds(stamp):
    hours, minutes, seconds, millis = map(int, re.split("[:,]", stamp))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def _stamp(milliseconds):
    seconds, millis = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def parse_srt(text, language, *, allow_empty=False, check_separators=True):
    """Return SRT cues with verbatim payload lines and integer milliseconds."""
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    if "\r" in text or "\x00" in text:
        raise ReviewError("INVALID_SRT", "Unsupported line ending or NUL", language=language)
    text = text.strip("\n")
    if not text and allow_empty:
        return []

    cues = []
    numbers = set()
    previous_start = -1
    for block, entry in enumerate(re.split(r"\n{2,}", text), 1):
        lines = entry.split("\n")
        timing = TIME_LINE.fullmatch(lines[1]) if len(lines) >= 3 else None
        if not timing or not CUE_NUMBER.fullmatch(lines[0]):
            raise ReviewError("INVALID_SRT", "Expected cue number, timestamps and text",
                              language=language, block=block)
        number = int(lines[0])
        start, end = map(_milliseconds, timing.groups())
        if number in numbers or start >= end or start < previous_start:
            raise ReviewError("INVALID_SRT", "Duplicate cue number or invalid cue timing",
                              language=language, block=block)
        if any(not line.strip() for line in lines[2:]):
            raise ReviewError("INVALID_SRT", "Blank payload line", language=language, block=block)
        if check_separators:
            for index in range(2, len(lines) - 2):
                if CUE_NUMBER.fullmatch(lines[index]) and TIME_LINE.fullmatch(lines[index + 1]):
                    raise ReviewError("INVALID_SRT", "Possible embedded cue. Check for a missing blank line between cues",
                                      language=language, block=block, line_in_block=index + 1,
                                      suspected_cue_number=int(lines[index]))
        numbers.add(number)
        previous_start = start
        cues.append({"number": number, "start_ms": start, "end_ms": end, "lines": lines[2:]})
    return cues


def validate_cuts(cuts):
    if not isinstance(cuts, list) or not cuts:
        raise ReviewError("INVALID_CUTS", "Expected a nonempty list of deletion intervals")
    previous_end = 0
    for index, cut in enumerate(cuts, 1):
        if not isinstance(cut, dict) or set(cut) != {"start_ms", "end_ms"}:
            raise ReviewError("INVALID_CUTS", "Expected start_ms and end_ms", cut=index)
        start, end = cut["start_ms"], cut["end_ms"]
        if (type(start) is not int or type(end) is not int
                or not previous_end <= start < end < MAX_END_MS):
            raise ReviewError("INVALID_CUTS", "Cuts must be ordered, disjoint and positive-length",
                              cut=index)
        previous_end = end


class _CutTimeline:
    """Index the removed time before each cut for endpoint lookup."""

    def __init__(self, cuts):
        self.cuts = cuts
        self.starts = []
        self.removed_before = []
        removed = 0
        for cut in cuts:
            self.starts.append(cut["start_ms"])
            self.removed_before.append(removed)
            removed += cut["end_ms"] - cut["start_ms"]

    def map_time(self, time):
        index = bisect_right(self.starts, time) - 1
        if index < 0:
            return time
        cut = self.cuts[index]
        removed_in_cut = min(time, cut["end_ms"]) - cut["start_ms"]
        return time - self.removed_before[index] - removed_in_cut


def review_rows(source, cuts, decisions):
    timeline = _CutTimeline(cuts)
    rows = []
    for language in LANGUAGES:
        for cue in source["tracks"][language]:
            rows.append(_review_cue(language, cue, timeline, decisions))
    return rows


def boundary_groups(cuts, rows):
    """Index boundary cue IDs by the original cuts they intersect."""
    starts = [cut["start_ms"] for cut in cuts]
    ends = [cut["end_ms"] for cut in cuts]
    groups = [{"cut_ms": [start, end], "boundary_ids": []} for start, end in zip(starts, ends)]
    for row in rows:
        if row["classification"] != "boundary":
            continue
        cue = row["source"]
        first = bisect_right(ends, cue["start_ms"])
        stop = bisect_left(starts, cue["end_ms"])
        for index in range(first, stop):
            groups[index]["boundary_ids"].append(row["cue_id"])
    return groups


def _review_cue(language, cue, timeline, decisions):
    start, end = cue["start_ms"], cue["end_ms"]
    cue_id = f"{language}:{cue['number']}"
    out_start, out_end = timeline.map_time(start), timeline.map_time(end)
    output_time = [out_start, out_end]
    if out_start == out_end:
        classification = "deleted"
    elif out_end - out_start < end - start:
        classification = "boundary"
    elif out_start != start:
        classification = "moved"
    else:
        classification = "kept"

    decision = decisions.get(cue_id)
    emit = classification in {"kept", "moved"} or decision == "keep"
    return {
        "cue_id": cue_id,
        "language": language,
        "classification": classification,
        "source": cue,
        "decision": decision,
        "proposed_time_ms": None if classification == "deleted" else output_time,
        "output_time_ms": output_time if emit else None,
    }


def short_duration_warnings(rows, min_duration_ms):
    """Report retained cues shortened by the edit and below the requested minimum."""
    warnings = []
    for row in rows:
        if row["output_time_ms"] is None:
            continue
        start, end = row["output_time_ms"]
        remaining = end - start
        source = row["source"]
        original = source["end_ms"] - source["start_ms"]
        if remaining < min(original, min_duration_ms):
            warnings.append({"cue_id": row["cue_id"], "remaining_ms": remaining})
    return warnings


def output_cues(rows, language):
    cues = []
    for row in rows:
        if row["language"] != language or row["output_time_ms"] is None:
            continue
        start, end = row["output_time_ms"]
        cues.append({"number": len(cues) + 1, "start_ms": start,
                     "end_ms": end, "lines": row["source"]["lines"]})
    return cues


def _render_srt(cues):
    blocks = []
    for cue in cues:
        timing = f"{_stamp(cue['start_ms'])} --> {_stamp(cue['end_ms'])}"
        blocks.append("\n".join([str(cue["number"]), timing, *cue["lines"]]))
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def make_bundle(report):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for language in LANGUAGES:
            text = _render_srt(output_cues(report["rows"], language))
            archive.writestr(zipfile.ZipInfo(f"{language}.srt"), text.encode("utf-8"))
        archive.writestr(zipfile.ZipInfo("review.json"), (json_text(report) + "\n").encode("utf-8"))
    return stream.getvalue()


def check_bundle(data, report):
    """Re-read the review table and SRT payloads against a committed revision."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            expected = {"ko.srt", "en.srt", "review.json"}
            if len(archive.namelist()) != len(expected) or set(archive.namelist()) != expected:
                raise ReviewError("INVALID_BUNDLE", "Unexpected ZIP members")
            if json.loads(archive.read("review.json")) != report:
                raise ReviewError("INVALID_BUNDLE", "Review table differs from the revision")
            for language in LANGUAGES:
                # Archived revisions can contain payload accepted before input separator checks.
                # Compare that payload verbatim with the committed rows.
                cues = parse_srt(archive.read(f"{language}.srt").decode("utf-8"), language,
                                 allow_empty=True, check_separators=False)
                if cues != output_cues(report["rows"], language):
                    raise ReviewError("INVALID_BUNDLE", "Subtitle text or timing differs",
                                      language=language)
    except (zipfile.BadZipFile, UnicodeError, json.JSONDecodeError, RuntimeError,
            NotImplementedError) as error:
        raise ReviewError("INVALID_BUNDLE", "Could not read the review ZIP") from error
