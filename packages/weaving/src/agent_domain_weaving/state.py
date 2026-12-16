"""SQLite-backed immutable weaving revisions and retryable local operations."""
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import asdict
import errno
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

from . import wif

OPERATION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


class RequestError(ValueError):
    def __init__(self, code: str, message: str, **details):
        self.code = code
        self.message = message
        self.details = details
        super().__init__(message)


def encoded(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def identifier(prefix: str, *parts) -> str:
    return prefix + "_" + wif.sha(encoded(parts).encode("ascii"))


def success(result: dict) -> dict:
    return {"ok": True, "result": result}


def failure(error) -> dict:
    if isinstance(error, RequestError):
        return {"ok": False, "error": {"code": error.code, "message": error.message, "details": error.details}}
    return {"ok": False, "error": {"code": error.code, "message": "WIF profile or edit validation rejected the request.",
                                  "details": {"kind": error.kind, **error.details}}}


def source_bytes(path: str) -> bytes:
    with Path(path).open("rb") as source:
        raw = source.read(wif.MAX_INPUT_BYTES + 1)
    if len(raw) > wif.MAX_INPUT_BYTES:
        raise RequestError("INPUT_SIZE_LIMIT", "Input exceeds the 1 MiB WIF profile limit.")
    return raw


def preflight(path: str) -> dict:
    raw = source_bytes(path)
    try:
        loaded = wif.load(raw)
    except wif.Rejected as error:
        error.details["input_sha256"] = wif.sha(raw)
        raise
    return {"profile": loaded.domain.profile, "sha256": wif.sha(raw), "domain": asdict(loaded.domain),
            "diagnostics": loaded.diagnostics}


SCHEMA = """
CREATE TABLE IF NOT EXISTS drafts (
    id TEXT PRIMARY KEY, head TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshots (
    id TEXT PRIMARY KEY, draft TEXT NOT NULL, kind TEXT NOT NULL, parent TEXT,
    sha256 TEXT NOT NULL, raw BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, ref TEXT NOT NULL,
    sha256 TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS operations (
    id TEXT PRIMARY KEY, request TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT,
    stage TEXT
);
"""


class Workspace:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.directory / "workspace.sqlite3", timeout=10)
        self.db.row_factory = sqlite3.Row
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    for statement in SCHEMA.split(";"):
                        if statement.strip():
                            self.db.execute(statement)
                    self.db.execute("PRAGMA user_version = 1")
                elif version != 1:
                    raise RequestError("WORKSPACE_VERSION_UNSUPPORTED", "This CLI cannot open this workspace schema.", version=version)
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def _row(self, sql: str, value: str, code: str):
        row = self.db.execute(sql, (value,)).fetchone()
        if row is None:
            raise RequestError(code, "The requested identifier does not exist in this workspace.", id=value)
        return row

    def snapshot(self, ref: str):
        return self._row("SELECT * FROM snapshots WHERE id=?", ref, "REF_NOT_FOUND")

    def head(self, draft: str) -> str:
        return self._row("SELECT head FROM drafts WHERE id=?", draft, "DRAFT_NOT_FOUND")["head"]

    @staticmethod
    def snapshot_result(snapshot, profile: str) -> dict:
        return {"ref": snapshot["id"], "draft_id": snapshot["draft"], "kind": snapshot["kind"],
                "parent_revision": snapshot["parent"], "sha256": snapshot["sha256"], "profile": profile}

    def inspect(self, ref: str | None, draft: str | None) -> dict:
        snapshot = self.snapshot(ref if ref is not None else self.head(draft))
        loaded = wif.load(snapshot["raw"])
        return {**self.snapshot_result(snapshot, loaded.domain.profile), "head_revision": self.head(snapshot["draft"]),
                "domain": asdict(loaded.domain), "diagnostics": loaded.diagnostics}

    def artifact(self, artifact_id: str) -> dict:
        row = self._row("SELECT * FROM artifacts WHERE id=?", artifact_id, "ARTIFACT_NOT_FOUND")
        return {"artifact_id": row["id"], "kind": row["kind"], "ref": row["ref"],
                "sha256": row["sha256"], "data": json.loads(row["data"])}

    def _store_artifact(self, kind: str, snapshot, data: dict) -> dict:
        artifact_id = identifier("artifact", kind, snapshot["id"], snapshot["sha256"], data)
        self.db.execute("INSERT OR IGNORE INTO artifacts VALUES (?, ?, ?, ?, ?)",
                        (artifact_id, kind, snapshot["id"], snapshot["sha256"], encoded(data)))
        return self.artifact(artifact_id)

    def status(self, operation_id: str) -> dict:
        self._check_operation_id(operation_id)
        row = self._row("SELECT * FROM operations WHERE id=?", operation_id, "OPERATION_NOT_FOUND")
        return {"operation_id": operation_id, "state": row["state"],
                "receipt": json.loads(row["receipt"]) if row["receipt"] else None}

    @staticmethod
    def _check_operation_id(operation_id: str):
        if not OPERATION_ID.fullmatch(operation_id):
            raise RequestError("INVALID_OPERATION_ID", "Use 1–128 letters, digits, dots, underscores, colons or hyphens, starting with a letter or digit.")

    def _existing(self, operation_id: str, fingerprint: str):
        row = self.db.execute("SELECT * FROM operations WHERE id=?", (operation_id,)).fetchone()
        if row is not None and row["request"] != fingerprint:
            raise RequestError("OPERATION_ID_CONFLICT", "The operation ID already belongs to a different request.", operation_id=operation_id)
        return row

    def run(self, operation_id: str, command: str, request: dict) -> dict:
        self._check_operation_id(operation_id)
        fingerprint = encoded([command, request])
        try:
            if command == "export":
                return self._run_export(operation_id, fingerprint, request)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                existing = self._existing(operation_id, fingerprint)
                if existing is not None:
                    return {**json.loads(existing["receipt"]), "replayed": True}
                self.db.execute("SAVEPOINT operation_effects")
                try:
                    method = getattr(self, "_" + command)
                    receipt = success(method(**request))
                except (RequestError, wif.Rejected, OSError) as error:
                    self.db.execute("ROLLBACK TO operation_effects")
                    if isinstance(error, OSError):
                        error = RequestError("FILE_IO_ERROR", str(error))
                    receipt = failure(error)
                finally:
                    self.db.execute("RELEASE operation_effects")
                receipt.update(operation_id=operation_id, replayed=False)
                state = "succeeded" if receipt["ok"] else "failed"
                self.db.execute("INSERT INTO operations VALUES (?, ?, ?, ?, NULL)",
                                (operation_id, fingerprint, state, encoded(receipt)))
                return receipt
        except RequestError as error:
            return {**failure(error), "operation_id": operation_id, "replayed": False}

    def _import(self, input_path: str, sha256: str | None) -> dict:
        raw = source_bytes(input_path)
        digest = wif.sha(raw)
        if sha256 is not None and sha256 != digest:
            raise RequestError("SOURCE_HASH_MISMATCH", "Input bytes changed or do not match the requested hash.", actual=digest)
        profile = wif.load(raw).domain.profile
        draft = identifier("draft", profile, digest)
        ref = identifier("rev", draft, None, digest)
        self.db.execute("INSERT OR IGNORE INTO snapshots VALUES (?, ?, 'revision', NULL, ?, ?)", (ref, draft, digest, raw))
        self.db.execute("INSERT OR IGNORE INTO drafts VALUES (?, ?)", (draft, ref))
        return {**self.snapshot_result(self.snapshot(ref), profile), "head_revision": self.head(draft),
                "source_name": Path(input_path).name}

    def _patch(self, ref: str, edits: dict) -> dict:
        patch = {int(pick): treadle for pick, treadle in edits.items()}
        return self._make_candidate(ref, wif.edit, patch)

    def _rethread(self, ref: str, end: int, shaft: int) -> dict:
        return self._make_candidate(ref, wif.rethread, end, shaft)

    def _current_base(self, input_ref: str):
        source = self.snapshot(input_ref)
        parent = input_ref if source["kind"] == "revision" else source["parent"]
        head = self.head(source["draft"])
        if parent != head:
            raise RequestError(
                "STALE_REVISION", "Read the current head and prepare a fresh candidate.",
                input_ref=input_ref, parent_revision=parent, current_head=head,
            )
        return source, parent

    def _make_candidate(self, input_ref: str, edit, *edit_args) -> dict:
        source, parent = self._current_base(input_ref)
        draft = source["draft"]
        raw, report = edit(wif.load(source["raw"]), *edit_args, expected_sha256=source["sha256"])
        digest = wif.sha(raw)
        # Identity binds the content to its committed base. Record the chain's immediate
        # input in the operation receipt so the same content can have multiple derivations.
        candidate = identifier("candidate", draft, parent, digest)
        self.db.execute("INSERT OR IGNORE INTO snapshots VALUES (?, ?, 'candidate', ?, ?, ?)",
                        (candidate, draft, parent, digest, raw))
        return {**self.snapshot_result(self.snapshot(candidate), report["profile"]), "input_ref": input_ref,
                "changes": report["changes"], "changed_cells": report["changed_cells"],
                "no_op": raw == source["raw"]}

    def _search(self, ref: str, choices: dict, max_float: int, periodic_ends: bool, periodic_picks: bool,
                protected: tuple[tuple[int, int], ...] = ()) -> dict:
        source, parent = self._current_base(ref)
        domain = wif.load(source["raw"]).domain
        policy = {"max_float": max_float, "periodic_ends": periodic_ends, "periodic_picks": periodic_picks}
        ranked = wif.search_treadling(domain, {int(pick): values for pick, values in choices.items()}, policy,
                                      protected=protected)
        if protected:
            ranked.update(protected_crossings=[list(position) for position in protected], protected_index_base=1)
        return {"input_ref": ref, "parent_revision": parent, "sha256": source["sha256"],
                "profile": domain.profile, "policy": policy, **ranked}

    def _derive(self, ref: str) -> dict:
        snapshot = self.snapshot(ref)
        matrix = wif.drawdown(wif.load(snapshot["raw"]).domain)
        return self._store_artifact("drawdown", snapshot, {"matrix": matrix, "index_base": 0, "warp_on_top": 1})

    def _verify(self, ref: str, drawdown: str | None, max_float: int | None,
                periodic_ends: bool, periodic_picks: bool) -> dict:
        if max_float is not None and max_float < 1:
            raise RequestError("INVALID_FLOAT_LIMIT", "A float limit must be a positive number of crossings.")
        snapshot = self.snapshot(ref)
        artifact = self.artifact(drawdown) if drawdown is not None else self._derive(ref)
        if artifact["kind"] != "drawdown" or artifact["ref"] != ref or artifact["sha256"] != snapshot["sha256"]:
            raise RequestError("ARTIFACT_MISMATCH", "The drawdown must belong to this exact snapshot.", ref=ref, artifact_id=artifact["artifact_id"])
        runs = wif.float_runs(artifact["data"]["matrix"], periodic_ends, periodic_picks)
        violations = [] if max_float is None else [run for run in runs if run["unbound"] or run["length"] > max_float]
        return self._store_artifact("verification", snapshot, {
            "drawdown_artifact": artifact["artifact_id"], "passed": not violations,
            "policy": {"max_float": max_float, "periodic_ends": periodic_ends, "periodic_picks": periodic_picks},
            "runs": runs, "violations": violations, "index_base": 0,
        })

    def _commit(self, ref: str, evidence: str) -> dict:
        candidate = self.snapshot(ref)
        if candidate["kind"] != "candidate":
            raise RequestError("CANDIDATE_REQUIRED", "Commit requires a candidate reference.")
        artifact = self.artifact(evidence)
        if artifact["kind"] != "verification" or artifact["ref"] != ref or artifact["sha256"] != candidate["sha256"]:
            raise RequestError("EVIDENCE_MISMATCH", "That verification does not apply to this exact candidate.", ref=ref, artifact_id=evidence)
        if not artifact["data"]["passed"]:
            raise RequestError("VALIDATION_FAILED", "The candidate failed verification.", artifact_id=evidence)
        if artifact["data"]["policy"]["max_float"] is None:
            raise RequestError("FLOAT_POLICY_REQUIRED", "Commit requires verification with an explicit float limit.")
        head = self.head(candidate["draft"])
        if candidate["parent"] != head:
            raise RequestError("STALE_REVISION", "The candidate's parent is no longer the head.", current_head=head)
        profile = wif.load(candidate["raw"]).domain.profile
        revision = identifier("rev", candidate["draft"], head, candidate["sha256"])
        self.db.execute("INSERT INTO snapshots VALUES (?, ?, 'revision', ?, ?, ?)",
                        (revision, candidate["draft"], head, candidate["sha256"], candidate["raw"]))
        self.db.execute("UPDATE drafts SET head=? WHERE id=?", (revision, candidate["draft"]))
        return {**self.snapshot_result(self.snapshot(revision), profile), "candidate_ref": ref, "evidence": evidence}

    def _export_payload(self, request: dict):
        if request["ref"] is not None:
            snapshot = self.snapshot(request["ref"])
            if snapshot["kind"] != "revision":
                raise RequestError("REVISION_REQUIRED", "Only a committed snapshot can be exported as WIF.")
            return snapshot["raw"], {"kind": "wif", "ref": snapshot["id"]}
        artifact = self.artifact(request["artifact"])
        return (encoded(artifact) + "\n").encode("ascii"), {"kind": "json", "artifact_id": artifact["artifact_id"], "ref": artifact["ref"]}

    def _run_export(self, operation_id: str, fingerprint: str, request: dict) -> dict:
        destination = Path(request["out"])
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self._existing(operation_id, fingerprint)
            resuming = row is not None
            if row is not None and row["receipt"] is not None:
                self._cleanup_stage(row["stage"], destination)
                return {**json.loads(row["receipt"]), "replayed": True}
            if row is None:
                try:
                    self._export_payload(request)
                    output_name = destination.name.casefold()
                    if (destination.parent == self.directory and output_name.startswith("workspace.sqlite3")) or output_name.startswith(".adp-weaving-"):
                        raise RequestError("RESERVED_OUTPUT_PATH", "Choose an output path outside the workspace's internal files.")
                    if destination.exists() or destination.is_symlink():
                        raise RequestError("OUTPUT_EXISTS", "Export requires a new path.", path=str(destination))
                    if not destination.parent.is_dir():
                        raise RequestError("OUTPUT_DIRECTORY_MISSING", "Create the parent directory before exporting.", path=str(destination.parent))
                    stage = destination.parent / (".adp-weaving-" + uuid.uuid4().hex + ".stage")
                    self.db.execute("INSERT INTO operations VALUES (?, ?, 'pending', NULL, ?)", (operation_id, fingerprint, str(stage)))
                except RequestError as error:
                    receipt = {**failure(error), "operation_id": operation_id, "replayed": False}
                    self.db.execute("INSERT INTO operations VALUES (?, ?, 'failed', ?, NULL)", (operation_id, fingerprint, encoded(receipt)))
                    return receipt

        # Persist the staged inode before publishing. If the process loses its response or
        # exits after linking, the next call can prove that this operation owns that output.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self._existing(operation_id, fingerprint)
            stage = Path(row["stage"])
            if row["receipt"] is not None:
                self._cleanup_stage(str(stage), destination)
                return {**json.loads(row["receipt"]), "replayed": True}
            payload, result = self._export_payload(request)
            try:
                self._publish(stage, destination, payload)
                receipt = success({**result, "path": str(destination), "sha256": wif.sha(payload), "size": len(payload)})
            except RequestError as error:
                receipt = failure(error)
            except OSError as error:
                if error.errno in {errno.EXDEV, errno.ENOTSUP, errno.EOPNOTSUPP} or getattr(error, "winerror", None) in {1, 50}:
                    receipt = failure(RequestError("EXPORT_FILESYSTEM_UNSUPPORTED", "Export requires a local filesystem that supports hard links."))
                elif stage.exists():
                    # With no terminal receipt, retry can check the staged file and destination.
                    return {**failure(RequestError("EXPORT_PENDING", "Retry the same operation after the file-system error.", reason=str(error))),
                            "operation_id": operation_id, "replayed": resuming}
                else:
                    receipt = failure(RequestError("FILE_IO_ERROR", str(error)))
            receipt.update(operation_id=operation_id, replayed=resuming)
            state = "succeeded" if receipt["ok"] else "failed"
            self.db.execute("UPDATE operations SET state=?, receipt=? WHERE id=?", (state, encoded(receipt), operation_id))
        self._cleanup_stage(str(stage), destination)
        return receipt

    @staticmethod
    def _publish(stage: Path, destination: Path, payload: bytes):
        if destination.exists() or destination.is_symlink():
            if (not destination.is_symlink() and stage.is_file() and not stage.is_symlink() and
                    stage.samefile(destination) and stage.read_bytes() == payload):
                return
            raise RequestError("OUTPUT_EXISTS", "Export requires a new path.", path=str(destination))
        if stage.is_symlink():
            raise RequestError("STAGING_CONFLICT", "The export staging path must not be a symbolic link.")
        if stage.exists() and stage.read_bytes() != payload:
            raise RequestError("STAGING_CONFLICT", "An interrupted staging file is incomplete or was changed. Use a new export operation.")
        if not stage.exists():
            with stage.open("xb") as file:
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
        try:
            os.link(stage, destination)
        except FileExistsError:
            raise RequestError("OUTPUT_EXISTS", "Export requires a new path.", path=str(destination)) from None

    @staticmethod
    def _cleanup_stage(stage: str | None, destination: Path):
        if stage is None:
            return
        path = Path(stage)
        if not path.name.startswith(".adp-weaving-") or path.parent != destination.parent:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
