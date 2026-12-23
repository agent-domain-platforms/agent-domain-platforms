import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

from agent_domain_subtitles.cli import main
from agent_domain_subtitles.recut import parse_srt


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def cli(tmp_path, capsys):
    state = tmp_path / "review.db"

    def run(action, *arguments, error=None):
        result = main(["--state", str(state), action, *map(str, arguments)])
        reply = json.loads(capsys.readouterr().out)
        if error:
            assert result == 2
            assert not reply["ok"]
            assert reply["error"]["code"] == error
            return reply["error"]["details"]
        assert result == 0, reply
        assert reply["ok"]
        return reply["result"]

    return run


def propose(cli, request="plan", *extra, error=None, cuts=EXAMPLES / "cuts.json",
            ko=EXAMPLES / "ko.srt", en=EXAMPLES / "en.srt"):
    return cli("propose", "--request-id", request, "--video-version", "demo-v1",
               "--ko", ko, "--en", en, "--cuts", cuts, *extra, error=error)


def resolve(cli, candidate, request="decide", decisions=EXAMPLES / "decisions.json", **kwargs):
    return cli("resolve", "--candidate", candidate, "--request-id", request,
               "--decisions", decisions, **kwargs)


def validate(cli, candidate, request="check"):
    return cli("validate", "--candidate", candidate, "--request-id", request)


def commit(cli, candidate, validation, request="commit", **kwargs):
    return cli("commit", "--candidate", candidate, "--validation", validation,
               "--request-id", request, **kwargs)


def _decide_and_commit(cli):
    candidate = propose(cli)["candidate_id"]
    resolved = resolve(cli, candidate)["candidate_id"]
    evidence = validate(cli, resolved)["validation_id"]
    return commit(cli, resolved, evidence)["revision_id"]


def test_bilingual_review_and_export(cli, tmp_path):
    plan = propose(cli)
    assert plan["pending"] == ["ko:3", "ko:5", "ko:6", "en:2", "en:5", "en:7"]
    groups = [
        {"cut_ms": [2000, 3000], "boundary_ids": ["ko:3", "en:2"]},
        {"cut_ms": [5000, 6200], "boundary_ids": ["ko:5"]},
        {"cut_ms": [8000, 9000], "boundary_ids": ["en:5"]},
        {"cut_ms": [9200, 9350], "boundary_ids": ["ko:6", "en:7"]},
    ]
    view = cli("review", "--candidate", plan["candidate_id"])
    assert view == {**plan, "cut_groups": groups}
    assert cli("status", "--request", "plan")["result"] == plan
    rows = {row["cue_id"]: row for row in plan["rows"]}
    assert rows["ko:1"]["classification"] == "kept"
    assert rows["ko:2"]["classification"] == "deleted"
    assert rows["ko:3"]["classification"] == "boundary"
    assert rows["ko:3"]["output_time_ms"] is None
    assert rows["ko:4"]["classification"] == "moved"
    assert rows["ko:6"]["proposed_time_ms"] == [5800, 6650]
    assert rows["en:7"]["proposed_time_ms"] == [5800, 6350]
    assert rows["ko:6"]["output_time_ms"] is rows["en:7"]["output_time_ms"] is None
    assert rows["en:3"]["output_time_ms"] == [2000, 3600]
    assert rows["en:5"]["proposed_time_ms"] == [4000, 5800]

    candidate = plan["candidate_id"]
    pending = validate(cli, candidate, "check-before-review")
    assert pending["valid"] is False
    commit(cli, candidate, pending["validation_id"], "premature", error="UNRESOLVED_BOUNDARIES")
    assert cli("status")["current_revision"] is None

    incomplete = tmp_path / "decisions.json"
    incomplete.write_text('{"ko:3":"keep"}', encoding="utf-8")
    resolve(cli, candidate, decisions=incomplete, error="INVALID_DECISIONS")
    resolved = resolve(cli, candidate)
    assert resolved["predecessor"] == candidate
    assert not resolved["pending"]
    candidate = resolved["candidate_id"]
    commit(cli, candidate, pending["validation_id"], error="VALIDATION_MISMATCH")
    evidence = validate(cli, candidate)
    assert evidence["valid"] is True
    revision = commit(cli, candidate, evidence["validation_id"])["revision_id"]

    out = tmp_path / "review.zip"
    export = cli("export", "--request-id", "deliver", "--revision", revision, "--out", out)
    with zipfile.ZipFile(out) as archive:
        assert archive.namelist() == ["ko.srt", "en.srt", "review.json"]
        assert archive.read("ko.srt").decode("utf-8") == (
            "1\n00:00:01,000 --> 00:00:02,000\n도서관 문이 열립니다.\n\n"
            "2\n00:00:02,000 --> 00:00:02,500\n오늘 전시는\n이층에서 열립니다.\n\n"
            "3\n00:00:02,550 --> 00:00:03,100\n계단은 오른쪽에 있습니다.\n\n"
            "4\n00:00:05,800 --> 00:00:06,650\n관람해 주셔서 감사합니다.\n"
        )
        assert archive.read("en.srt").decode("utf-8") == (
            "1\n00:00:00,900 --> 00:00:01,900\nThe library is opening.\n\n"
            "2\n00:00:02,000 --> 00:00:03,600\nToday's exhibition is upstairs.\n"
            "Take the stairs on the right.\n\n"
            "3\n00:00:04,000 --> 00:00:05,800\nThe exhibition is free.\n"
        )
        report = json.loads(archive.read("review.json"))
    assert report["rows"] == resolved["rows"]
    assert cli("review", "--revision", revision) == {**report, "pending": [], "cut_groups": groups}
    assert report["cuts"][-1] == {"start_ms": 9200, "end_ms": 9350}
    assert report["revision_id"] == revision
    assert cli("verify", "--artifact", export["artifact_id"], "--bundle", out)["verified"]
    out.write_bytes(out.read_bytes() + b"extra")
    cli("verify", "--artifact", export["artifact_id"], "--bundle", out, error="ARTIFACT_MISMATCH")


def test_sparse_source_numbers_are_distinct_from_output_ordinals(cli, tmp_path):
    fixture = EXAMPLES / "source-numbers"
    sources = {lang: parse_srt((fixture / f"{lang}.srt").read_text(encoding="utf-8"), lang)
               for lang in ("ko", "en")}
    inputs = {fixture / name: (fixture / name).read_bytes()
              for name in ("ko.srt", "en.srt", "cuts.json", "decisions.json")}
    files = {"ko": fixture / "ko.srt", "en": fixture / "en.srt", "cuts": fixture / "cuts.json"}
    plan = propose(cli, **files)
    candidate = plan["candidate_id"]
    view = cli("review", "--candidate", candidate)
    assert view["pending"] == ["ko:7", "en:105"]
    assert [(r["cue_id"], r["source"]["number"], r["classification"]) for r in view["rows"]] == [
        ("ko:42", 42, "kept"), ("ko:7", 7, "boundary"), ("ko:90", 90, "moved"),
        ("en:42", 42, "kept"), ("en:105", 105, "boundary"), ("en:9", 9, "moved"),
    ]

    choices = fixture / "decisions.json"
    resolved = resolve(cli, candidate, decisions=choices)
    checked = validate(cli, resolved["candidate_id"])
    assert checked["valid"] is True
    committed = commit(cli, resolved["candidate_id"], checked["validation_id"])
    assert commit(cli, resolved["candidate_id"], checked["validation_id"]) == committed
    revision = committed["revision_id"]
    bundle = tmp_path / "numbers.zip"
    artifact = cli("export", "--request-id", "export", "--revision", revision, "--out", bundle)
    zip_bytes = bundle.read_bytes()
    with zipfile.ZipFile(bundle) as archive:
        report = json.loads(archive.read("review.json"))
        assert report["rows"] == resolved["rows"]
        assert next(r for r in report["rows"] if r["cue_id"] == "en:105")["output_time_ms"] is None
        for lang, expected in {"ko": [(42, 100, 600), (7, 800, 1000), (90, 1000, 1500)],
                               "en": [(42, 300, 700), (9, 1400, 1900)]}.items():
            rows = [r for r in report["rows"] if r["language"] == lang and r["output_time_ms"] is not None]
            assert [(r["source"]["number"], *r["output_time_ms"]) for r in rows] == expected
            original = {cue["number"]: cue["lines"] for cue in sources[lang]}
            assert parse_srt(archive.read(f"{lang}.srt").decode("utf-8"), lang) == [
                {"number": ordinal, "start_ms": start, "end_ms": end, "lines": original[number]}
                for ordinal, (number, start, end) in enumerate(expected, 1)
            ]

    next_plan = propose(cli, "next-plan", "--base-revision", revision, **files)
    next_candidate = next_plan["candidate_id"]
    pending = validate(cli, next_candidate, "next-pending")
    assert pending["valid"] is False
    wrong = tmp_path / "wrong-decisions.json"
    wrong.write_text('{"ko:2":"keep","en:105":"drop"}', encoding="utf-8")
    state = tmp_path / "review.db"
    state_bytes = state.read_bytes()
    resolve(cli, next_candidate, "retry-decisions", decisions=wrong, error="INVALID_DECISIONS")
    commit(cli, next_candidate, pending["validation_id"], "blocked", error="UNRESOLVED_BOUNDARIES")
    assert state.read_bytes() == state_bytes
    assert cli("status")["current_revision"] == revision
    assert cli("review", "--candidate", next_candidate)["pending"] == view["pending"]
    assert resolve(cli, next_candidate, "retry-decisions", decisions=choices)["pending"] == []
    assert bundle.read_bytes() == zip_bytes
    assert cli("verify", "--artifact", artifact["artifact_id"], "--bundle", bundle)["verified"]
    assert {path: path.read_bytes() for path in inputs} == inputs


def test_request_replay_and_replan_use_original_clock(cli, tmp_path):
    revision = _decide_and_commit(cli)
    original = cli("status", "--request", "plan")["result"]
    assert propose(cli) == original
    assert commit(cli, **{
        "candidate": cli("status", "--ref", revision)["candidate_id"],
        "validation": cli("status", "--ref", revision)["validation_id"],
    })["revision_id"] == revision
    propose(cli, "plan", "--base-revision", revision, error="REQUEST_ID_REUSED")
    next_plan = propose(cli, "plan-2", "--base-revision", revision)
    assert next_plan["rows"] == original["rows"]
    assert next_plan["candidate_id"] != original["candidate_id"]
    next_resolved = resolve(cli, next_plan["candidate_id"], "decide-2")
    old_evidence = cli("status", "--ref", revision)["validation_id"]
    commit(cli, next_resolved["candidate_id"], old_evidence, "bad-commit", error="VALIDATION_MISMATCH")
    assert cli("status")["current_revision"] == revision

    changed = tmp_path / "changed.srt"
    changed.write_text("1\n00:00:01,000 --> 00:00:02,000\nChanged\n", encoding="utf-8")
    propose(cli, "changed", "--base-revision", revision, ko=changed, error="SOURCE_CHANGED")

    next_evidence = validate(cli, next_resolved["candidate_id"], "check-2")["validation_id"]
    next_revision = commit(cli, next_resolved["candidate_id"], next_evidence, "commit-2")
    assert next_revision["parent_revision"] == revision
    assert cli("review", "--revision", revision)["revision_id"] == revision
    commit(cli, next_resolved["candidate_id"], next_evidence, "stale-commit", error="STALE_REVISION")
    assert cli("status")["current_revision"] == next_revision["revision_id"]


def test_export_recovers_from_blocked_delivery(cli, tmp_path):
    revision = _decide_and_commit(cli)
    old_file = tmp_path / "occupied.zip"
    old_file.write_bytes(b"existing file")
    arguments = ("--request-id", "deliver", "--revision", revision)
    blocked = cli("export", *arguments, "--out", old_file, error="OUTPUT_EXISTS")
    assert old_file.read_bytes() == b"existing file"

    out = tmp_path / "review.zip"
    exported = cli("export", *arguments, "--out", out)
    assert exported["artifact_id"] == blocked["artifact_id"]
    expected_bytes = out.read_bytes()
    assert cli("export", *arguments, "--out", out) == exported
    assert out.read_bytes() == expected_bytes
    assert cli("verify", "--artifact", exported["artifact_id"], "--bundle", out)["verified"]


def test_cut_view_repeats_membership_but_keeps_one_decision(cli, tmp_path):
    cuts = tmp_path / "cuts.json"
    cuts.write_text('[{"start_ms":1000,"end_ms":2000},{"start_ms":3000,"end_ms":4000},'
                    '{"start_ms":5000,"end_ms":5100}]', encoding="utf-8")
    ko = tmp_path / "ko.srt"
    ko.write_text("1\n00:00:00,500 --> 00:00:04,500\nCrosses two cuts.\n", encoding="utf-8")
    en = tmp_path / "en.srt"
    en.write_text("1\n00:00:02,000 --> 00:00:03,000\nTouches both cuts.\n\n"
                  "2\n00:00:03,500 --> 00:00:04,500\nCrosses the second cut.\n", encoding="utf-8")
    inputs = {path: path.read_bytes() for path in (cuts, ko, en)}
    plan = propose(cli, cuts=cuts, ko=ko, en=en)
    candidate = plan["candidate_id"]
    view = cli("review", "--candidate", candidate)
    assert view == cli("review", "--candidate", candidate)
    assert [group["boundary_ids"] for group in view["cut_groups"]] == [["ko:1"], ["ko:1", "en:2"], []]
    assert view["pending"] == ["ko:1", "en:2"]

    decisions = tmp_path / "decisions.json"
    decisions.write_text('{"ko:1":"keep","en:2":"drop"}', encoding="utf-8")
    resolved = resolve(cli, candidate, decisions=decisions)
    verified = validate(cli, resolved["candidate_id"])
    revision = commit(cli, resolved["candidate_id"], verified["validation_id"])["revision_id"]
    out = tmp_path / "original.zip"
    args = ("--request-id", "export", "--revision", revision, "--out", out)
    artifact = cli("export", *args)
    original = out.read_bytes()

    next_plan = propose(cli, "next", "--base-revision", revision, cuts=cuts, ko=ko, en=en)
    next_candidate = next_plan["candidate_id"]
    assert cli("review", "--candidate", next_candidate)["pending"] == ["ko:1", "en:2"]
    decisions.write_text('{"ko:1":"keep"}', encoding="utf-8")
    resolve(cli, next_candidate, request="partial", decisions=decisions, error="INVALID_DECISIONS")
    unresolved = validate(cli, next_candidate, "next-invalid")
    commit(cli, next_candidate, unresolved["validation_id"], "blocked", error="UNRESOLVED_BOUNDARIES")
    assert cli("status")["current_revision"] == revision
    assert cli("review", "--candidate", candidate) == view
    assert cli("review", "--revision", revision)["cut_groups"] == view["cut_groups"]
    assert cli("export", *args) == artifact and out.read_bytes() == original
    assert {path: path.read_bytes() for path in inputs} == inputs


def test_cut_view_requires_one_existing_reference(cli):
    cli("review", error="INVALID_ARGUMENT")
    cli("review", "--revision", "missing", "--candidate", "missing", error="INVALID_ARGUMENT")
    cli("review", "--candidate", "missing", error="UNKNOWN_WORKSPACE")
    propose(cli)
    cli("review", "--revision", "missing", error="UNKNOWN_REFERENCE")


def test_duration_warning_boundary_is_strict_and_advisory(cli, tmp_path):
    plan = propose(cli)
    decisions = json.loads((EXAMPLES / "decisions.json").read_bytes())
    decisions["en:2"] = "keep"
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps(decisions), encoding="utf-8")
    resolved = resolve(cli, plan["candidate_id"], decisions=path)
    candidate = resolved["candidate_id"]
    args = ("--candidate", candidate)
    state = tmp_path / "review.db"
    stored = state.read_bytes()
    original = cli("review", *args)
    expected = {**original, "min_duration_ms": 500, "warnings": [{"cue_id": "en:2", "remaining_ms": 100}]}
    assert cli("review", *args, "--min-duration-ms", 500) == expected
    assert cli("review", *args, "--min-duration-ms", 500) == expected
    for threshold in (0, 100):
        assert cli("review", *args, "--min-duration-ms", threshold)["warnings"] == []
    for threshold in (-1, "0.5"):
        cli("review", *args, "--min-duration-ms", threshold, error="INVALID_ARGUMENT")
    assert state.read_bytes() == stored

    evidence = validate(cli, candidate)
    assert evidence["valid"] is True
    revision = commit(cli, candidate, evidence["validation_id"])["revision_id"]
    archive = tmp_path / "review.zip"
    export = ("--request-id", "archive", "--revision", revision, "--out", archive)
    artifact = cli("export", *export)
    before = archive.read_bytes()
    committed = cli("review", "--revision", revision)
    assert cli("review", "--revision", revision, "--min-duration-ms", 500) == {
        **committed, "min_duration_ms": 500, "warnings": expected["warnings"],
    }
    assert cli("export", *export) == artifact and archive.read_bytes() == before
    assert cli("verify", "--artifact", artifact["artifact_id"], "--bundle", archive)["verified"]
    with zipfile.ZipFile(archive) as bundle:
        assert "warnings" not in json.loads(bundle.read("review.json"))
        assert b"00:00:01,900 --> 00:00:02,000\nA visitor comes in." in bundle.read("en.srt")


def test_duration_warning_only_applies_to_shortened_retained_cues(cli, tmp_path):
    cuts = tmp_path / "cuts.json"
    cuts.write_text('[{"start_ms":1000,"end_ms":1200}]', encoding="utf-8")
    ko = tmp_path / "ko.srt"
    ko.write_text("1\n00:00:00,100 --> 00:00:00,200\nAlways short.\n\n"
                  "2\n00:00:00,900 --> 00:00:01,100\nKept after trimming.\n", encoding="utf-8")
    en = tmp_path / "en.srt"
    en.write_text("1\n00:00:01,050 --> 00:00:01,350\nDropped.\n\n"
                  "2\n00:00:01,400 --> 00:00:01,550\nShifted only.\n", encoding="utf-8")
    plan = propose(cli, cuts=cuts, ko=ko, en=en)
    pending = cli("review", "--candidate", plan["candidate_id"], "--min-duration-ms", 500)
    assert pending["warnings"] == [] and pending["pending"] == ["ko:2", "en:1"]
    decisions = tmp_path / "decisions.json"
    decisions.write_text('{"ko:2":"keep","en:1":"drop"}', encoding="utf-8")
    resolved = resolve(cli, plan["candidate_id"], decisions=decisions)
    review = cli("review", "--candidate", resolved["candidate_id"], "--min-duration-ms", 500)
    assert review["warnings"] == [{"cue_id": "ko:2", "remaining_ms": 100}]


@pytest.mark.parametrize(("kind", "field", "value", "error"), [
    ("plan", "pending", [], "CANDIDATE_INCONSISTENT"),
    ("plan", "rows", None, "CANDIDATE_INCONSISTENT"),
    ("plan", "rows", "drop-row", "CANDIDATE_INCONSISTENT"),
    ("source", "video_version", "unknown", "CANDIDATE_INCONSISTENT"),
    ("resolved", "rows", "drop-row", "CANDIDATE_INCONSISTENT"),
    ("resolved", "decisions", {"ko:6": "keep"}, "CANDIDATE_INCONSISTENT"),
    ("validation", "rows_sha256", "bad", "VALIDATION_MISMATCH"),
    ("validation", "valid", 1, "VALIDATION_MISMATCH"),
    ("revision", "validation_id", "other", "VALIDATION_MISMATCH"),
    ("revision", "source_id", "other", "VALIDATION_MISMATCH"),
])
def test_cut_view_rejects_inconsistent_saved_records(cli, tmp_path, kind, field, value, error):
    plan = propose(cli)
    resolved = resolve(cli, plan["candidate_id"])
    evidence = validate(cli, resolved["candidate_id"])
    revision = commit(cli, resolved["candidate_id"], evidence["validation_id"])["revision_id"]
    target = ("--candidate", plan["candidate_id"]) if kind in {"plan", "source"} else ("--revision", revision)
    assert len(cli("review", *target)["rows"]) == 13
    record_type, record_id = {
        "plan": ("candidate", plan["candidate_id"]), "source": ("source", plan["source_id"]),
        "resolved": ("candidate", resolved["candidate_id"]),
        "validation": ("validation", evidence["validation_id"]), "revision": ("revision", revision),
    }[kind]
    state = tmp_path / "review.db"
    db = sqlite3.connect(state)
    with db:
        data = json.loads(db.execute("SELECT data FROM subtitles_v1 WHERE kind=? AND id=?",
                                     (record_type, record_id)).fetchone()[0])
        if value == "drop-row":
            data[field] = [row for row in data[field] if row["cue_id"] != "ko:6"]
        elif value is None:
            del data[field]
        else:
            data[field] = value
        db.execute("UPDATE subtitles_v1 SET data=? WHERE kind=? AND id=?", (json.dumps(data), record_type, record_id))
    db.close()
    before = state.read_bytes()
    files = set(tmp_path.iterdir())
    cli("review", *target, error=error)
    assert state.read_bytes() == before and set(tmp_path.iterdir()) == files


@pytest.mark.parametrize("invalid", [
    [], {"start_ms": 0, "end_ms": 1}, ["0-1"],
    [{"start_ms": True, "end_ms": 2}], [{"start_ms": 0, "end_ms": 2.0}],
    [{"start_ms": 2, "end_ms": 2}],
    [{"start_ms": 0, "end_ms": 2}, {"start_ms": 1, "end_ms": 3}],
    [{"start_ms": 5, "end_ms": 6}, {"start_ms": 1, "end_ms": 2}],
], ids=["empty", "not-list", "not-object", "boolean", "float", "zero-length", "overlap", "unsorted"])
def test_reject_invalid_cuts_without_initializing_source(cli, tmp_path, invalid):
    cuts = tmp_path / "invalid-cuts.json"
    cuts.write_text(json.dumps(invalid), encoding="utf-8")
    propose(cli, cuts=cuts, error="INVALID_CUTS")
    cli("status", error="UNKNOWN_WORKSPACE")


def test_reject_invalid_srt_without_initializing_source(cli, tmp_path):
    srt = tmp_path / "invalid.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:01,000\nZero duration\n", encoding="utf-8")
    propose(cli, en=srt, error="INVALID_SRT")
    cli("status", error="UNKNOWN_WORKSPACE")
    plan = propose(cli)
    assert cli("status")["source_id"] == plan["source_id"]


@pytest.mark.parametrize("language", ["ko", "en"])
def test_wrong_srt_encoding_identifies_track_and_preserves_existing_revision(cli, tmp_path, language):
    revision = _decide_and_commit(cli)
    state = tmp_path / "review.db"
    before = state.read_bytes()
    original = (EXAMPLES / f"{language}.srt").read_bytes()
    track = tmp_path / "input.srt"
    invalid = original.decode("utf-8").encode("utf-16")
    track.write_bytes(invalid)
    inputs = {language: track}
    details = propose(cli, "retry-encoding", "--base-revision", revision,
                      error="INVALID_INPUT", **inputs)
    assert details == {"track": language, "byte_offset": 0}
    assert track.read_bytes() == invalid and state.read_bytes() == before
    assert cli("status")["current_revision"] == revision

    track.write_bytes(b"\xef\xbb\xbf" + original)
    corrected = propose(cli, "retry-encoding", "--base-revision", revision, **inputs)
    assert corrected == propose(cli, "retry-encoding", "--base-revision", revision, **inputs)
    assert cli("status")["current_revision"] == revision


@pytest.mark.parametrize("language", ["ko", "en"])
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["LF", "CRLF"])
def test_missing_blank_line_rejects_without_changing_previous_revision(cli, tmp_path, language, newline):
    cuts = tmp_path / "cuts.json"
    cuts.write_text('[{"start_ms":3000,"end_ms":4000}]', encoding="utf-8")
    tracks = {lang: tmp_path / f"{lang}.srt" for lang in ("ko", "en")}
    other = "en" if language == "ko" else "ko"
    tracks[other].write_bytes(b"1\n00:00:00,000 --> 00:00:01,000\nControl\n")
    first = "11\n00:00:01,000 --> 00:00:02,000\nFirst"
    second = "12\n00:00:03,000 --> 00:00:04,000\nSecond\n"
    def encode(text):
        return text.replace("\n", newline).encode("utf-8-sig")
    srt = tracks[language]
    good = encode(first + "\n\n" + second)
    srt.write_bytes(good)
    plan = propose(cli, cuts=cuts, **tracks)
    candidate = plan["candidate_id"]
    evidence = validate(cli, candidate)
    revision = commit(cli, candidate, evidence["validation_id"])["revision_id"]
    out = tmp_path / "previous.zip"
    artifact = cli("export", "--request-id", "previous", "--revision", revision, "--out", out)
    original_zip = out.read_bytes()
    db = tmp_path / "review.db"
    original_db = db.read_bytes()
    bad = encode(first + "\n" + second)
    srt.write_bytes(bad)
    details = propose(cli, "retry", "--base-revision", revision, cuts=cuts, **tracks, error="INVALID_SRT")
    assert details == {"language": language, "block": 1, "line_in_block": 4, "suspected_cue_number": 12}
    assert db.read_bytes() == original_db and srt.read_bytes() == bad
    assert cli("status")["current_revision"] == revision
    srt.write_bytes(good)
    corrected = propose(cli, "retry", "--base-revision", revision, cuts=cuts, **tracks)
    assert corrected == propose(cli, "retry", "--base-revision", revision, cuts=cuts, **tracks)
    assert [row["classification"] for row in corrected["rows"] if row["language"] == language] == ["kept", "deleted"]
    assert cli("verify", "--artifact", artifact["artifact_id"], "--bundle", out)["verified"]
    assert out.read_bytes() == original_zip


@pytest.mark.parametrize("payload", ["12\nText", "00:00:03,000 --> 00:00:04,000\nText"])
def test_standalone_number_or_timestamp_in_payload_remains_valid(payload):
    cues = parse_srt(f"11\n00:00:01,000 --> 00:00:02,000\n{payload}\n", "en")
    assert cues[0]["lines"] == payload.splitlines()


def test_adjacent_cuts_and_cue_spanning_multiple_cuts(cli, tmp_path):
    cuts = tmp_path / "cuts.json"
    cuts.write_text('[{"start_ms":1000,"end_ms":2000},{"start_ms":2000,"end_ms":3000},'
                    '{"start_ms":4000,"end_ms":5000}]', encoding="utf-8")
    track = tmp_path / "test.srt"
    track.write_bytes(b"\xef\xbb\xbf1\r\n00:00:00,500 --> 00:00:05,500\r\n Line A \r\nLine B\r\n"
                      b"\r\n2\r\n00:00:01,500 --> 00:00:02,500\r\nLine C\r\n")
    candidate = propose(cli, cuts=cuts, ko=track, en=track)
    first, second = candidate["rows"][:2]
    assert first["classification"] == "boundary"
    assert first["proposed_time_ms"] == [500, 2500]
    assert first["source"]["lines"] == [" Line A ", "Line B"]
    assert second["classification"] == "deleted"


def test_adjacent_cuts_preserve_equal_start_order_and_pending(cli, tmp_path):
    ko = tmp_path / "ko.srt"
    en = tmp_path / "en.srt"
    ko.write_text("9\n00:00:00,900 --> 00:00:01,400\nFirst Korean cue\n\n"
                  "2\n00:00:00,900 --> 00:00:03,200\nSecond Korean cue\n", encoding="utf-8")
    en.write_text("4\n00:00:02,000 --> 00:00:02,500\nDeleted cue\n\n"
                  "5\n00:00:03,000 --> 00:00:03,500\nMoved cue\n", encoding="utf-8")
    cuts = tmp_path / "adjacent.json"
    cuts.write_text('[{"start_ms":1000,"end_ms":2000},{"start_ms":2000,"end_ms":3000}]', encoding="utf-8")
    merged = tmp_path / "merged.json"
    merged.write_text('[{"start_ms":1000,"end_ms":3000}]', encoding="utf-8")
    originals = {path: path.read_bytes() for path in (ko, en, cuts, merged)}

    plan = propose(cli, ko=ko, en=en, cuts=cuts)
    same = propose(cli, "merged", ko=ko, en=en, cuts=merged)
    assert plan["rows"] == same["rows"]
    assert plan["pending"] == same["pending"] == ["ko:9", "ko:2"]
    assert [(r["cue_id"], r["classification"], r["proposed_time_ms"]) for r in plan["rows"]] == [
        ("ko:9", "boundary", [900, 1000]), ("ko:2", "boundary", [900, 1200]),
        ("en:4", "deleted", None), ("en:5", "moved", [1000, 1500]),
    ]
    candidate = plan["candidate_id"]
    view = cli("review", "--candidate", candidate)
    assert [g["boundary_ids"] for g in view["cut_groups"]] == [["ko:9", "ko:2"], ["ko:2"]]
    assert cli("review", "--candidate", same["candidate_id"])["cut_groups"] == [
        {"cut_ms": [1000, 3000], "boundary_ids": ["ko:9", "ko:2"]},
    ]

    decisions = tmp_path / "decisions.json"
    decisions.write_text('{"ko:9":"keep","ko:2":"keep"}', encoding="utf-8")
    resolved = resolve(cli, candidate, decisions=decisions)["candidate_id"]
    checked = validate(cli, resolved)
    committed = commit(cli, resolved, checked["validation_id"])
    revision = committed["revision_id"]
    bundle = tmp_path / "adjacent.zip"
    exported = cli("export", "--request-id", "archive", "--revision", revision, "--out", bundle)
    zip_bytes = bundle.read_bytes()
    with zipfile.ZipFile(bundle) as archive:
        assert archive.read("ko.srt").decode("utf-8") == (
            "1\n00:00:00,900 --> 00:00:01,000\nFirst Korean cue\n\n"
            "2\n00:00:00,900 --> 00:00:01,200\nSecond Korean cue\n"
        )
        assert archive.read("en.srt").decode("utf-8") == "1\n00:00:01,000 --> 00:00:01,500\nMoved cue\n"

    later = propose(cli, "later", "--base-revision", revision, ko=ko, en=en, cuts=cuts)
    assert propose(cli, "later", "--base-revision", revision, ko=ko, en=en, cuts=cuts) == later
    pending = validate(cli, later["candidate_id"], "pending")
    assert pending["valid"] is False and pending["pending"] == plan["pending"]
    partial = tmp_path / "partial.json"
    partial.write_text('{"ko:9":"keep"}', encoding="utf-8")
    state = tmp_path / "review.db"
    before = state.read_bytes()
    resolve(cli, later["candidate_id"], "retry", decisions=partial, error="INVALID_DECISIONS")
    commit(cli, later["candidate_id"], pending["validation_id"], "blocked", error="UNRESOLVED_BOUNDARIES")
    assert cli("review", "--candidate", later["candidate_id"])["pending"] == plan["pending"]
    assert cli("status")["current_revision"] == revision and state.read_bytes() == before
    assert resolve(cli, later["candidate_id"], "retry", decisions=decisions)["pending"] == []
    assert bundle.read_bytes() == zip_bytes
    assert cli("verify", "--artifact", exported["artifact_id"], "--bundle", bundle)["verified"]
    assert {path: path.read_bytes() for path in originals} == originals


def test_single_cut_can_delete_both_tracks(cli, tmp_path):
    cuts = tmp_path / "cuts.json"
    cuts.write_text('[{"start_ms":0,"end_ms":10000}]', encoding="utf-8")
    plan = propose(cli, cuts=cuts)
    assert not plan["pending"]
    assert {row["classification"] for row in plan["rows"]} == {"deleted"}
    evidence = validate(cli, plan["candidate_id"])
    assert evidence["valid"] is True
    revision = commit(cli, plan["candidate_id"], evidence["validation_id"])["revision_id"]
    out = tmp_path / "empty.zip"
    artifact = cli("export", "--request-id", "deliver", "--revision", revision, "--out", out)
    with zipfile.ZipFile(out) as archive:
        assert archive.read("ko.srt") == archive.read("en.srt") == b""
        report = json.loads(archive.read("review.json"))
    assert report["rows"] == plan["rows"]
    assert cli("verify", "--artifact", artifact["artifact_id"], "--bundle", out)["verified"]


def test_many_cuts_map_endpoints_across_the_full_timeline(cli, tmp_path):
    cuts = tmp_path / "cuts.json"
    cuts.write_text(json.dumps([
        {"start_ms": start, "end_ms": start + 2} for start in range(1, 32768, 4)
    ]), encoding="utf-8")
    track = tmp_path / "test.srt"
    track.write_text("1\n00:00:00,000 --> 00:00:32,768\nAcross every cut\n\n"
                     "2\n00:00:32,768 --> 00:00:33,000\nAfter the cuts\n", encoding="utf-8")
    plan = propose(cli, cuts=cuts, ko=track, en=track)
    assert len(plan["cuts"]) == 8192
    assert plan["pending"] == ["ko:1", "en:1"]
    for long_cue, later_cue in (plan["rows"][:2], plan["rows"][2:]):
        assert long_cue["proposed_time_ms"] == [0, 16384]
        assert later_cue["output_time_ms"] == [16384, 16616]
    assert propose(cli, cuts=cuts, ko=track, en=track) == plan
