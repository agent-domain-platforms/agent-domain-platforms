"""Atomic local workspace and operation receipts for subtitle review."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .recut import (
    LANGUAGES,
    PROFILE,
    ReviewError,
    boundary_groups,
    check_bundle,
    json_text,
    make_bundle,
    parse_srt,
    reference,
    review_rows,
    sha256,
    short_duration_warnings,
    validate_cuts,
)


class Workspace:
    def __init__(self, path):
        self.path = path

    def run(self, action, parameters, *, request_id=None):
        """Run a named operation and return its JSON-compatible result.

        A successful request ID is reserved for the original action and payload.
        Mutations and their receipts commit in the same SQLite transaction.
        """
        mutating = action in MUTATIONS
        if mutating and (not isinstance(request_id, str) or not request_id.strip()
                         or len(request_id) > 160):
            raise ReviewError("INVALID_REQUEST_ID", "Expected a nonblank request ID of at most 160 characters")

        path = Path(self.path)
        if not mutating and not path.is_file():
            raise ReviewError("UNKNOWN_WORKSPACE", "Initialize the workspace with propose")
        database = path if mutating else f"{path.resolve().as_uri()}?mode=ro"
        with closing(sqlite3.connect(database, uri=not mutating, isolation_level=None)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE" if mutating else "BEGIN")
                if mutating:
                    db.execute("CREATE TABLE IF NOT EXISTS subtitles_v1 "
                               "(kind TEXT, id TEXT, data TEXT, PRIMARY KEY (kind, id))")
                elif not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'subtitles_v1'").fetchone():
                    raise ReviewError("UNKNOWN_WORKSPACE", "Initialize the workspace with propose")

                records = Records(db)
                if mutating:
                    payload = reference("request", [action, parameters])
                    receipt = records.find("request", request_id)
                    if receipt:
                        if receipt["payload"] != payload:
                            raise ReviewError("REQUEST_ID_REUSED", "Request ID belongs to a different payload",
                                              request_id=request_id)
                        return receipt["result"]

                result = OPERATIONS[action](records, **parameters)
                if mutating:
                    records.add("request", request_id, {
                        "action": action, "request_id": request_id, "payload": payload, "result": result,
                    })
                return result


class Records:
    def __init__(self, db):
        self.db = db

    def find(self, kind, ref):
        row = self.db.execute("SELECT data FROM subtitles_v1 WHERE kind = ? AND id = ?",
                              (kind, ref)).fetchone()
        return json.loads(row[0]) if row else None

    def require(self, kind, ref):
        data = self.find(kind, ref)
        if data is None:
            raise ReviewError("UNKNOWN_REFERENCE", f"Unknown {kind} reference", ref=ref)
        return data

    def add(self, kind, ref, data):
        self.db.execute("INSERT OR IGNORE INTO subtitles_v1 VALUES (?, ?, ?)",
                        (kind, ref, json_text(data)))

    def head(self):
        return self.find("workspace", "head")

    def require_head(self, base_revision):
        current = self.head()
        if current != base_revision:
            raise ReviewError("STALE_REVISION", "Candidate base differs from the committed revision",
                              base_revision=base_revision, current_revision=current)


def _save_candidate(records, source, cuts, base_revision, decisions, predecessor=None):
    candidate = {
        "source_id": source["source_id"], "base_revision": base_revision,
        "predecessor": predecessor, "cuts": cuts, "decisions": decisions,
    }
    candidate_id = reference("candidate", candidate)
    candidate["candidate_id"] = candidate_id
    candidate["rows"] = review_rows(source, cuts, decisions)
    candidate["pending"] = [row["cue_id"] for row in candidate["rows"]
                            if row["classification"] == "boundary" and row["decision"] is None]
    records.add("candidate", candidate_id, candidate)
    return candidate


def propose(records, video_version, tracks, cuts, base_revision):
    records.require_head(base_revision)
    if not isinstance(video_version, str) or not video_version.strip():
        raise ReviewError("INVALID_SOURCE", "Expected a source video version label")
    if not isinstance(tracks, dict) or set(tracks) != set(LANGUAGES):
        raise ReviewError("INVALID_SOURCE", "Expected one Korean and one English SRT")
    validate_cuts(cuts)
    source = {
        "profile": PROFILE, "video_version": video_version,
        "tracks": {language: parse_srt(tracks[language], language) for language in LANGUAGES},
    }
    source_id = reference("source", source)
    source["source_id"] = source_id
    pinned = records.find("workspace", "source")
    if pinned is not None and source_id != pinned:
        raise ReviewError("SOURCE_CHANGED", "Use the original tracks for this workspace",
                          expected=pinned, received=source_id)
    records.add("workspace", "source", source_id)
    records.add("source", source_id, source)
    return _save_candidate(records, source, cuts, base_revision, {})


def resolve(records, candidate_id, decisions):
    candidate = records.require("candidate", candidate_id)
    records.require_head(candidate["base_revision"])
    pending = set(candidate["pending"])
    if not pending:
        raise ReviewError("NO_PENDING_BOUNDARIES", "Candidate has no unresolved boundary cues")
    if not isinstance(decisions, dict) or set(decisions) != pending:
        raise ReviewError("INVALID_DECISIONS", "Specify a decision for each pending boundary cue",
                          pending=sorted(pending))
    if any(decision not in ("keep", "drop") for decision in decisions.values()):
        raise ReviewError("INVALID_DECISIONS", "Each decision must be keep or drop")
    source = records.require("source", candidate["source_id"])
    return _save_candidate(records, source, candidate["cuts"], candidate["base_revision"], decisions,
                           predecessor=candidate_id)


def _validation_evidence(candidate):
    evidence = {
        "candidate_id": candidate["candidate_id"], "base_revision": candidate["base_revision"],
        "source_id": candidate["source_id"], "valid": not candidate["pending"], "pending": candidate["pending"],
        "rows_sha256": sha256(json_text(candidate["rows"]).encode("utf-8")),
    }
    return {**evidence, "validation_id": reference("validation", evidence)}


def validate(records, candidate_id):
    candidate = records.require("candidate", candidate_id)
    records.require_head(candidate["base_revision"])
    source = records.require("source", candidate["source_id"])
    rows = review_rows(source, candidate["cuts"], candidate["decisions"])
    pending = [row["cue_id"] for row in rows
               if row["classification"] == "boundary" and row["decision"] is None]
    if candidate["rows"] != rows or candidate["pending"] != pending:
        raise ReviewError("CANDIDATE_INCONSISTENT", "Candidate disagrees with its source and decisions")
    evidence = _validation_evidence({**candidate, "candidate_id": candidate_id, "rows": rows, "pending": pending})
    records.add("validation", evidence["validation_id"], evidence)
    return evidence


def commit(records, candidate_id, validation_id):
    candidate = records.require("candidate", candidate_id)
    records.require_head(candidate["base_revision"])
    evidence = records.require("validation", validation_id)
    if evidence["candidate_id"] != candidate_id:
        raise ReviewError("VALIDATION_MISMATCH", "Validation belongs to another candidate")
    if not evidence["valid"]:
        raise ReviewError("UNRESOLVED_BOUNDARIES", "All boundary cues need explicit decisions",
                          pending=evidence["pending"])
    if validate(records, candidate_id) != evidence:
        raise ReviewError("VALIDATION_MISMATCH", "Validation does not match the current candidate")

    revision = {
        "candidate_id": candidate_id, "validation_id": validation_id,
        "source_id": candidate["source_id"], "parent_revision": candidate["base_revision"],
    }
    revision_id = reference("revision", revision)
    revision["revision_id"] = revision_id
    records.add("revision", revision_id, revision)
    records.db.execute("INSERT OR REPLACE INTO subtitles_v1 VALUES (?, ?, ?)",
                       ("workspace", "head", json_text(revision_id)))
    return revision


def _report(records, revision_id):
    revision = records.require("revision", revision_id)
    candidate = records.require("candidate", revision["candidate_id"])
    source = records.require("source", revision["source_id"])
    return {
        **revision, "profile": PROFILE, "source_video_version": source["video_version"],
        "cuts": candidate["cuts"], "rows": candidate["rows"],
    }


def _checked_review_candidate(records, candidate_id):
    candidate = records.require("candidate", candidate_id)
    error = ReviewError("CANDIDATE_INCONSISTENT", "Candidate disagrees with its source and decisions",
                        candidate_id=candidate_id)
    try:
        inputs = {key: candidate[key] for key in ("source_id", "base_revision", "predecessor", "cuts", "decisions")}
        source_id = inputs["source_id"]
        if not isinstance(source_id, str) or candidate["candidate_id"] != candidate_id:
            raise error
        source = records.find("source", source_id)
        source_inputs = {key: source[key] for key in ("profile", "video_version", "tracks")}
        if (source["source_id"] != source_id or reference("source", source_inputs) != source_id
                or records.find("workspace", "source") != source_id
                or reference("candidate", inputs) != candidate_id):
            raise error
        cuts, decisions = inputs["cuts"], inputs["decisions"]
        validate_cuts(cuts)
        if not isinstance(decisions, dict) or any(value not in ("keep", "drop") for value in decisions.values()):
            raise error
        rows = review_rows(source, cuts, decisions)
        boundaries = {row["cue_id"] for row in rows if row["classification"] == "boundary"}
        pending = [row["cue_id"] for row in rows
                   if row["classification"] == "boundary" and row["decision"] is None]
        if ((decisions and set(decisions) != boundaries)
                or json_text(candidate["rows"]) != json_text(rows) or candidate["pending"] != pending):
            raise error
    except (KeyError, TypeError, AttributeError, IndexError, ValueError) as cause:
        if cause is error:
            raise
        raise error from cause
    return candidate


def review(records, candidate_id=None, revision_id=None, min_duration_ms=None):
    if (candidate_id is None) == (revision_id is None):
        raise ReviewError("INVALID_ARGUMENT", "Specify exactly one candidate or revision")
    if min_duration_ms is not None and (type(min_duration_ms) is not int or min_duration_ms < 0):
        raise ReviewError("INVALID_ARGUMENT", "Minimum duration must be a nonnegative integer in milliseconds")
    if revision_id is not None:
        revision = records.require("revision", revision_id)
        if not isinstance(revision, dict) or not isinstance(revision.get("candidate_id"), str):
            raise ReviewError("VALIDATION_MISMATCH", "Revision lacks a valid candidate link")
        candidate = _checked_review_candidate(records, revision["candidate_id"])
        evidence = _validation_evidence(candidate)
        expected = {
            "candidate_id": candidate["candidate_id"], "validation_id": evidence["validation_id"],
            "source_id": candidate["source_id"], "parent_revision": candidate["base_revision"],
        }
        if (not evidence["valid"] or expected["validation_id"] != revision.get("validation_id")
                or {**expected, "revision_id": revision_id} != revision
                or reference("revision", expected) != revision_id
                or json_text(records.find("validation", evidence["validation_id"])) != json_text(evidence)):
            raise ReviewError("VALIDATION_MISMATCH", "Revision disagrees with its candidate and validation evidence")
        table = {**_report(records, revision_id), "pending": candidate["pending"]}
    else:
        table = _checked_review_candidate(records, candidate_id)
    view = {**table, "cut_groups": boundary_groups(table["cuts"], table["rows"])}
    if min_duration_ms is not None:
        view["min_duration_ms"] = min_duration_ms
        view["warnings"] = short_duration_warnings(table["rows"], min_duration_ms)
    return view


def export(records, revision_id):
    report = _report(records, revision_id)
    data = make_bundle(report)
    check_bundle(data, report)
    artifact = {
        "revision_id": revision_id, "format": "zip", "sha256": sha256(data),
        "members": ["ko.srt", "en.srt", "review.json"],
    }
    artifact_id = reference("artifact", artifact)
    artifact["artifact_id"] = artifact_id
    records.add("artifact", artifact_id, artifact)
    return artifact


def artifact_data(records, ref):
    """Reconstruct the bytes tied to an existing artifact receipt."""
    artifact = records.require("artifact", ref)
    data = make_bundle(_report(records, artifact["revision_id"]))
    if sha256(data) != artifact["sha256"]:
        raise ReviewError("ARTIFACT_MISMATCH", "Artifact bytes differ from the recorded checksum")
    return data


def verify(records, artifact_id, data):
    artifact = records.require("artifact", artifact_id)
    if sha256(data) != artifact["sha256"]:
        raise ReviewError("ARTIFACT_MISMATCH", "Bundle checksum differs from the recorded artifact")
    check_bundle(data, _report(records, artifact["revision_id"]))
    return {**artifact, "verified": True}


def status(records, ref=None, request=None):
    if request is not None:
        return records.require("request", request)
    if ref is not None:
        kind = ref.partition("-")[0]
        if kind not in {"source", "candidate", "revision", "validation", "artifact"}:
            raise ReviewError("UNKNOWN_REFERENCE", "Unknown reference kind", ref=ref)
        return records.require(kind, ref)
    return {"source_id": records.find("workspace", "source"), "current_revision": records.head()}


MUTATIONS = {"propose", "resolve", "validate", "commit", "export"}
OPERATIONS = {
    "propose": propose, "resolve": resolve, "validate": validate, "commit": commit,
    "export": export, "artifact_data": artifact_data, "verify": verify, "status": status,
    "review": review,
}
