import hashlib
import json
from pathlib import Path

import pytest

from agent_domain_subtitles.cli import main


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def invoke(capsys, *args):
    code = main([str(arg) for arg in args])
    return code, json.loads(capsys.readouterr().out)


def test_preflight_reports_all_pairs_and_only_isolated_trim(capsys, tmp_path):
    path = tmp_path / "source.srt"
    raw = b"\xef\xbb\xbf" + (EXAMPLES / "overlap-preflight.srt").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    path.write_bytes(raw)
    args = ("preflight-srt", "--srt", path, "--track", "en")
    code, reply = invoke(capsys, *args)
    assert code == 0 and reply["ok"]
    result = reply["result"]
    assert result["track"] == "en" and result["cue_count"] == 6
    assert result["source_sha256"] == hashlib.sha256(raw).hexdigest()
    assert result["overlaps"] == [
        {"first_cue_number": first, "first_ms": first_ms, "second_cue_number": second,
         "second_ms": second_ms, "overlap_ms": span, "trim_candidate": trim}
        for first, first_ms, second, second_ms, span, trim in (
            (10, [0, 1400], 40, [1000, 2000], [1000, 1400], {"cue_number": 10, "end_ms": 1000}),
            (5, [2000, 5000], 31, [2200, 2700], [2200, 2700], None),
            (5, [2000, 5000], 8, [2400, 3200], [2400, 3200], None),
            (31, [2200, 2700], 8, [2400, 3200], [2400, 2700], None),
        )
    ]
    assert invoke(capsys, *args) == (code, reply)
    assert path.read_bytes() == raw
    assert set(tmp_path.iterdir()) == {path}


def test_preflight_holds_same_start_and_isolated_containment(capsys, tmp_path):
    path = tmp_path / "source.srt"
    path.write_text(
        "5\n00:00:00,000 --> 00:00:01,000\nA\n\n"
        "1\n00:00:00,000 --> 00:00:00,800\nB\n\n"
        "3\n00:00:01,000 --> 00:00:02,000\nC\n\n"
        "9\n00:00:01,500 --> 00:00:02,000\nD\n", encoding="utf-8",
    )
    code, reply = invoke(capsys, "preflight-srt", "--srt", path)
    assert code == 0
    overlaps = reply["result"]["overlaps"]
    assert [(p["first_cue_number"], p["second_cue_number"], p["trim_candidate"]) for p in overlaps] == [
        (5, 1, None), (3, 9, None),
    ]


def test_preflight_clean_and_rejects_invalid_file_or_state(capsys, tmp_path):
    path = tmp_path / "input.srt"
    state = tmp_path / "review.db"
    valid = (EXAMPLES / "ko.srt").read_bytes()
    path.write_bytes(valid)
    args = ("preflight-srt", "--srt", path)
    code, reply = invoke(capsys, *args)
    assert code == 0 and reply["result"]["overlaps"] == []
    code, reply = invoke(capsys, "--state", state, *args)
    assert code == 2 and reply["error"]["code"] == "INVALID_ARGUMENT"
    assert not state.exists()
    invalid = b"7\n00:00:01,000 --> 00:00:01,000\nInvalid\n"
    path.write_bytes(invalid)
    code, reply = invoke(capsys, *args)
    assert code == 2 and reply["error"]["code"] == "INVALID_SRT"
    assert path.read_bytes() == invalid
    path.write_bytes(valid)
    code, reply = invoke(capsys, *args)
    assert code == 0 and reply["result"]["overlaps"] == []


def test_preflight_short_cues_are_independent_of_overlap(capsys, tmp_path):
    path = tmp_path / "source.srt"
    raw = (b"42\n00:00:00,000 --> 00:00:00,001\nOne millisecond\n\n"
           b"7\n00:00:00,001 --> 00:00:00,501\nAt the threshold\n\n"
           b"19\n00:00:00,300 --> 00:00:00,799\nOverlapping\n\n"
           b"5\n00:00:00,799 --> 00:00:00,802\nTouching\n")
    path.write_bytes(raw)
    args = ("preflight-srt", "--srt", path)
    code, reply = invoke(capsys, *args)
    assert code == 0 and reply["ok"]
    baseline = reply["result"]
    assert set(baseline) == {"profile", "track", "source_sha256", "cue_count", "overlaps"}
    assert [[pair["first_cue_number"], pair["second_cue_number"]] for pair in baseline["overlaps"]] == [[7, 19]]
    cues = [(42, 0, 1, 1), (7, 1, 501, 500), (19, 300, 799, 499), (5, 799, 802, 3)]
    for threshold, numbers in ((0, []), (1, []), (2, [42]), (500, [42, 19, 5]), (501, [42, 7, 19, 5])):
        code, reply = invoke(capsys, *args, "--min-duration-ms", threshold)
        assert code == 0 and reply["ok"]
        assert reply["result"] == {**baseline, "min_duration_ms": threshold, "short_cues": [
            {"cue_number": number, "start_ms": start, "end_ms": end, "duration_ms": duration}
            for number, start, end, duration in cues if number in numbers
        ]}
    for invalid in ("-1", "1.5"):
        code, reply = invoke(capsys, *args, "--min-duration-ms", invalid)
        assert code == 2 and reply["error"]["code"] == "INVALID_ARGUMENT"
        assert "result" not in reply
    assert path.read_bytes() == raw
    assert set(tmp_path.iterdir()) == {path}


@pytest.mark.parametrize(("start", "end"), [("001", "001"), ("002", "001")])
def test_preflight_threshold_preserves_rejection_of_nonpositive_duration(capsys, tmp_path, start, end):
    path = tmp_path / "invalid.srt"
    raw = f"9\n00:00:00,{start} --> 00:00:00,{end}\nInvalid\n".encode()
    path.write_bytes(raw)
    code, reply = invoke(capsys, "preflight-srt", "--srt", path, "--track", "ko", "--min-duration-ms", "500")
    assert code == 2 and reply["error"]["code"] == "INVALID_SRT"
    assert reply["error"]["details"] == {"language": "ko", "block": 1}
    assert "result" not in reply and path.read_bytes() == raw
