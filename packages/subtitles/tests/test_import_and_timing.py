import json
import zipfile
from pathlib import Path

import pytest

from agent_domain_subtitles.cli import main
from agent_domain_subtitles.edl import import_edl
from agent_domain_subtitles.recut import ReviewError
from agent_domain_subtitles.timing import diagnose_timing


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EDL = EXAMPLES / "premiere-video-25.edl"
BOUNDS = {
    "fps": 25, "source_start": "10:00:00:00", "source_end": "10:00:10:00",
    "record_start": "01:00:00:00", "record_end": "01:00:06:16", "reel": "LIBRARY", "clip_name": "library.mov",
}


@pytest.fixture
def command(capsys):
    def run(*arguments, error=None):
        rc = main([str(argument) for argument in arguments])
        reply = json.loads(capsys.readouterr().out)
        if error:
            assert (rc, reply["error"]["code"]) == (2, error)
            return reply["error"]
        assert rc == 0 and reply["ok"], reply
        return reply["result"]

    return run


def test_imported_cuts_flow_through_review_and_export(command, tmp_path):
    args = ["import-edl", "--edl", EDL]
    for key, value in BOUNDS.items():
        args.extend(("--" + key.replace("_", "-"), value))
    original_edl = EDL.read_bytes()
    imported = command(*args)
    assert imported == command(*args)
    assert imported["rounding"] == "exact"
    assert imported["cuts"] == [
        {"start_ms": 2000, "end_ms": 3000}, {"start_ms": 5000, "end_ms": 6200},
        {"start_ms": 8000, "end_ms": 9000}, {"start_ms": 9200, "end_ms": 9360},
    ]
    assert imported["events"][-1]["source_frames"] == [900234, 900250]
    assert imported["events"][-1]["record_frames"] == [90150, 90166]
    cuts = tmp_path / "imported-cuts.json"
    cuts.write_text(json.dumps(imported["cuts"]), encoding="utf-8")
    state = ("--state", tmp_path / "review.db")
    propose = (*state, "propose", "--request-id", "plan", "--video-version", "demo-v1",
               "--ko", EXAMPLES / "ko.srt", "--en", EXAMPLES / "en.srt", "--cuts", cuts)
    plan = command(*propose)
    assert command(*propose) == plan
    assert plan["pending"] == ["ko:3", "ko:5", "ko:6", "en:2", "en:5", "en:7"]
    verdict = command(*state, "validate", "--request-id", "pending", "--candidate", plan["candidate_id"])
    command(*state, "commit", "--request-id", "early", "--candidate", plan["candidate_id"],
            "--validation", verdict["validation_id"], error="UNRESOLVED_BOUNDARIES")
    resolved = command(*state, "resolve", "--request-id", "resolve", "--candidate", plan["candidate_id"],
                       "--decisions", EXAMPLES / "decisions.json")
    candidate = resolved["candidate_id"]
    valid = command(*state, "validate", "--request-id", "validate", "--candidate", candidate)
    commit = (*state, "commit", "--request-id", "commit", "--candidate", candidate,
              "--validation", valid["validation_id"])
    revision = command(*commit)
    assert command(*commit) == revision
    out = tmp_path / "review.zip"
    artifact = command(*state, "export", "--request-id", "export", "--revision", revision["revision_id"], "--out", out)
    assert command(*state, "verify", "--artifact", artifact["artifact_id"], "--bundle", out)["verified"]
    with zipfile.ZipFile(out) as archive:
        assert "00:00:05,800 --> 00:00:06,640\n관람해 주셔서 감사합니다." in archive.read("ko.srt").decode()
        assert b"Thank you for visiting." not in archive.read("en.srt")
        assert json.loads(archive.read("review.json"))["cuts"] == imported["cuts"]
    command(*state, *args, error="INVALID_ARGUMENT")
    assert command(*state, "status")["current_revision"] == revision["revision_id"]
    assert EDL.read_bytes() == original_edl


@pytest.mark.parametrize("old,new,error", [
    (b"NON-DROP FRAME", b"DROP FRAME", "UNSUPPORTED_EDL"),
    (b"002 LIBRARY V C", b"002 LIBRARY A C", "UNSUPPORTED_EDL"),
    (b"002 LIBRARY V C", b"002 LIBRARY V D 010", "UNSUPPORTED_EDL"),
    (b"002 LIBRARY", b"002 OTHER", "INVALID_EDL_SOURCE"),
    (b"002 LIBRARY V C 10:00:03:00", b"002 LIBRARY V C 10:00:01:00", "INVALID_EDL_SOURCE"),
    (b"10:00:06:05", b"10:00:06:25", "INVALID_EDL_TIMECODE"),
    (b"10:00:06:05", b"10:00:06:06", "UNSUPPORTED_EDL"),
    (b"01:00:04:00 01:00:05:20", b"01:00:04:01 01:00:05:20", "INVALID_EDL_RECORD"),
    (b"* FROM CLIP NAME: library.mov", b"* FROM CLIP NAME: wrong.mov", "INVALID_EDL_SOURCE"),
    (b"* FROM CLIP NAME: library.mov", b"", "INVALID_EDL_SOURCE"),
    (b"* FROM CLIP NAME: library.mov", b"M2 LIBRARY 50.0 10:00:00:00", "UNSUPPORTED_EDL"),
])
def test_import_refuses_unsupported_and_ambiguous_rows(old, new, error):
    with pytest.raises(ReviewError) as issue:
        import_edl(EDL.read_bytes().replace(old, new, 1), **BOUNDS)
    assert issue.value.code == error


def test_import_requires_explicit_timeline_coverage():
    raw = EDL.read_bytes()
    for bounds in ({"record_start": "00:59:59:24"}, {"record_end": "01:00:06:17"}):
        with pytest.raises(ReviewError) as issue:
            import_edl(raw, **(BOUNDS | bounds))
        assert issue.value.code == "INVALID_EDL_RECORD"

    extended = import_edl(raw, **(BOUNDS | {"source_start": "09:59:59:24", "source_end": "10:00:10:01"}))
    assert extended["cuts"][0] == {"start_ms": 0, "end_ms": 40}
    assert extended["cuts"][-1] == {"start_ms": 10040, "end_ms": 10080}
    unchanged = raw.splitlines()[:5]
    with pytest.raises(ReviewError) as issue:
        import_edl(b"\n".join(unchanged), **(BOUNDS | {"source_end": "10:00:02:00", "record_end": "01:00:02:00"}))
    assert issue.value.code == "NO_DELETIONS"


def test_timing_diagnosis_reads_different_segmentation_without_mutation(command, tmp_path):
    paths = [EXAMPLES / name for name in ("timing-reference.srt", "timing-candidate.srt", "timing-anchors.json")]
    originals = [path.read_bytes() for path in paths]
    args = ("diagnose-timing", "--reference", paths[0], "--candidate", paths[1], "--anchors", paths[2])
    result = command(*args)
    assert result == command(*args)
    assert result["classification"] == "single_step"
    assert (result["before_offset_ms"], result["after_offset_ms"], result["step_ms"]) == (100, 700, 600)
    assert result["reference_midpoint_bracket_ms"] == [3500, 5500]
    state = tmp_path / "never-created.db"
    command("--state", state, *args, error="INVALID_ARGUMENT")
    assert not state.exists()
    assert [path.read_bytes() for path in paths] == originals


@pytest.mark.parametrize("track", ["reference", "candidate"])
def test_timing_diagnosis_identifies_srt_with_wrong_encoding(command, tmp_path, track):
    paths = {name: EXAMPLES / f"timing-{name}.srt" for name in ("reference", "candidate")}
    invalid = tmp_path / "wrong-encoding.srt"
    invalid.write_bytes(paths[track].read_text(encoding="utf-8").encode("utf-16"))
    paths[track] = invalid
    args = ("diagnose-timing", "--reference", paths["reference"], "--candidate", paths["candidate"],
            "--anchors", EXAMPLES / "timing-anchors.json")
    original = invalid.read_bytes()
    error = command(*args, error="INVALID_INPUT")
    assert error["details"] == {"track": track, "byte_offset": 0}
    assert "UTF-8" in error["message"]
    assert invalid.read_bytes() == original


def _track(offsets):
    def stamp(ms):
        return f"00:00:{ms // 1000:02},{ms % 1000:03}"

    return "\n\n".join(
        f"{index}\n{stamp(index * 2000 + offset)} --> {stamp(index * 2000 + offset + 351)}\nCue {index}"
        for index, offset in enumerate(offsets, 1)
    )


@pytest.mark.parametrize("offsets,tolerance,expected", [
    ([-100] * 4, 0, {"classification": "fixed_offset", "offset_ms": -100}),
    ([0, 80, 160, 240], 10, {"classification": "linear_drift", "drift_ms_per_minute": 2400}),
    ([0, 60, 120, 180], 40, {"classification": "hold", "reason": "ambiguous_models"}),
    ([0, 150, 0, 150], 10, {"classification": "hold", "reason": "no_supported_fit"}),
    ([0, 150, 0], 40, {"classification": "hold", "reason": "insufficient_anchors"}),
])
def test_timing_models(offsets, tolerance, expected):
    anchors = [{"reference": [i, i], "candidate": [i, i]} for i in range(1, len(offsets) + 1)]
    result = diagnose_timing(_track([0] * len(offsets)), _track(offsets), anchors, tolerance_ms=tolerance)
    assert {key: result[key] for key in expected} == expected
    assert result["observations"][0]["reference_midpoint_ms"] == 2175.5


@pytest.mark.parametrize("anchors", [
    {}, [{"reference": [True, 1], "candidate": [1, 1]}],
    [{"reference": [3, 3], "candidate": [1, 1]}],
    [{"reference": [1, 2], "candidate": [1, 1]}, {"reference": [2, 2], "candidate": [2, 2]}],
    [{"reference": [1, 1], "candidate": [2, 2]}, {"reference": [2, 2], "candidate": [1, 1]}],
])
def test_bad_anchor_ranges_are_rejected(anchors):
    with pytest.raises(ReviewError) as issue:
        diagnose_timing(_track([0, 0]), _track([0, 0]), anchors, tolerance_ms=40)
    assert issue.value.code == "INVALID_ANCHORS"
