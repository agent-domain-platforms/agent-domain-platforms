# SPDX-License-Identifier: Apache-2.0
"""Transactional local revisions, artifacts, validation evidence and receipts."""

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import __version__, profile


# Require fresh evidence across the rule change, even before a package version bump.
VALIDATOR = f"basic-label-v1@{__version__}+quiet-zone.1-barcode-recheck.1"
SCHEMA = """
CREATE TABLE job (label TEXT, spec TEXT, spec_sha TEXT, head TEXT, candidate TEXT);
CREATE TABLE revision (id TEXT PRIMARY KEY, parent TEXT, sha TEXT, svg BLOB, confirmation TEXT);
CREATE TABLE artifact (id TEXT PRIMARY KEY, revision TEXT UNIQUE, sha TEXT, pdf BLOB);
CREATE TABLE validation (id TEXT PRIMARY KEY, revision TEXT, revision_sha TEXT,
                         artifact TEXT, artifact_sha TEXT, spec_sha TEXT, validator TEXT,
                         report TEXT);
CREATE TABLE receipt (id TEXT PRIMARY KEY, command TEXT, fingerprint TEXT, response TEXT);
PRAGMA user_version = 1;
"""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identifier(prefix, *values):
    return f"{prefix}_{digest(canonical(values).encode('utf-8'))}"


class Rejected(ValueError):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.error = {"code": code, "message": message, **details}


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.database = self.directory / "state.sqlite3"

    @contextmanager
    def connect(self, initialize=False, *, readonly=False):
        if not initialize and not self.database.is_file():
            raise Rejected("STATE_NOT_FOUND", "Initialize this state directory first")
        if initialize:
            self.directory.mkdir(parents=True, exist_ok=True)
        location = self.database.as_uri() + "?mode=ro" if readonly else self.database
        db = sqlite3.connect(location, uri=readonly, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            if initialize:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    for statement in SCHEMA.strip().split(";"):
                        if statement.strip():
                            db.execute(statement)
                db.commit()
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise Rejected("UNSUPPORTED_STATE_VERSION", "This state schema is unsupported")
            yield db
        finally:
            db.close()

    def run(self, operation_id, command, request, action):
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", operation_id):
            raise Rejected("INVALID_OPERATION_ID", "Use 1–128 letters, digits, or _.:-")
        fingerprint = digest(canonical([command, request]).encode("utf-8"))
        with self.connect(initialize=command in ("init", "derive-sku")) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM receipt WHERE id=?", (operation_id,)).fetchone()
            if row:
                if row["fingerprint"] != fingerprint:
                    raise Rejected("OPERATION_CONFLICT", "Operation ID belongs to a different request",
                                   operation_id=operation_id)
                return json.loads(row["response"])
            db.execute("SAVEPOINT action")
            try:
                result = action(db)
                envelope = {"ok": True, "operation_id": operation_id, "result": result}
            except Rejected as exc:
                db.execute("ROLLBACK TO action")
                envelope = {"ok": False, "operation_id": operation_id, "error": exc.error}
            db.execute("RELEASE action")
            db.execute("INSERT INTO receipt VALUES (?,?,?,?)", (operation_id, command, fingerprint, canonical(envelope)))
            db.commit()
            return envelope

    @staticmethod
    def job(db):
        row = db.execute("SELECT * FROM job").fetchone()
        if row is None:
            raise Rejected("NOT_INITIALIZED", "Import a supported SVG and approval specification first")
        return row

    @staticmethod
    def revision(db, revision):
        row = db.execute("SELECT * FROM revision WHERE id=?", (revision,)).fetchone()
        if row is None:
            raise Rejected("REVISION_NOT_FOUND", "Unknown revision", revision=revision)
        return row

    @staticmethod
    def active(job):
        return job["candidate"] or job["head"]

    @staticmethod
    def require_active(job, revision):
        active = Store.active(job)
        if revision != active:
            raise Rejected("STALE_REVISION", "Refresh the active revision and rebuild the request",
                           requested_revision=revision, current_revision=active)

    def init(self, db, svg, spec):
        if db.execute("SELECT 1 FROM job").fetchone():
            raise Rejected("ALREADY_INITIALIZED", "Use a different state directory for a different label")
        try:
            profile.admit(svg, spec)
        except ValueError as exc:
            raise Rejected("UNSUPPORTED_INPUT", str(exc)) from exc
        spec_json = canonical(spec)
        spec_sha = digest(spec_json.encode("utf-8"))
        svg_sha = digest(svg)
        label = identifier("label", svg_sha, spec_sha)
        revision = identifier("rev", label, None, svg_sha)
        db.execute("INSERT INTO revision VALUES (?,?,?,?,?)", (revision, None, svg_sha, svg, "imported"))
        db.execute("INSERT INTO job VALUES (?,?,?,?,?)", (label, spec_json, spec_sha, revision, None))
        return {"label": label, "revision": revision, "revision_sha256": svg_sha,
                "spec_sha256": spec_sha, "confirmation": "imported",
                "committed_revision": revision, "current_candidate": None}

    def derive_sku(self, db, template, spec, sku):
        if db.execute("SELECT 1 FROM job").fetchone():
            raise Rejected("ALREADY_INITIALIZED", "Use an unused state directory for this SKU")
        try:
            candidate, changed = profile.derive_svg(template, spec)
        except ValueError as exc:
            raise Rejected("UNSUPPORTED_INPUT", str(exc)) from exc
        if spec["sku"]["id"] != sku:
            raise Rejected("SKU_MISMATCH", "Requested SKU differs from the external ApprovalSpec",
                           requested_sku=sku, approved_sku=spec["sku"]["id"])
        imported = self.init(db, template, spec)
        parent = imported["revision"]
        svg_sha = digest(candidate)
        revision = identifier("rev", imported["label"], parent, svg_sha)
        db.execute("INSERT INTO revision VALUES (?,?,?,?,?)", (revision, parent, svg_sha, candidate, None))
        db.execute("UPDATE job SET candidate=?", (revision,))
        return {**imported, "sku_id": sku, "revision": revision, "revision_sha256": svg_sha,
                "parent_revision": parent, "template_sha256": imported["revision_sha256"],
                "confirmation": None, "current_candidate": revision, "changed_objects": changed}

    def inspect(self, revision=None):
        with self.connect() as db:
            db.execute("BEGIN")
            job = self.job(db)
            row = self.revision(db, revision or self.active(job))
            spec = json.loads(job["spec"])
            confirmation = row["confirmation"]
            return {"label": job["label"], "revision": row["id"], "parent_revision": row["parent"],
                    "revision_sha256": row["sha"],
                    "confirmation": "validated" if confirmation not in (None, "imported") else confirmation,
                    "confirmed_validation": confirmation if confirmation not in (None, "imported") else None,
                    "committed_revision": job["head"], "current_candidate": job["candidate"],
                    "spec_sha256": job["spec_sha"], "objects": profile.admit(row["svg"], spec),
                    "approval_spec": spec}

    def comparison_source(self, revision):
        """Read the revision and its job's approval in one SQLite snapshot."""
        with self.connect(readonly=True) as db:
            db.execute("BEGIN")
            job = self.job(db)
            source = self.revision(db, revision)
            if digest(source["svg"]) != source["sha"] or digest(job["spec"].encode("utf-8")) != job["spec_sha"]:
                raise Rejected("EVIDENCE_MISMATCH", "Stored source or approval differs from its recorded hash")
            return source["svg"], source["sha"], json.loads(job["spec"]), job["spec_sha"]

    def patch(self, db, base_revision, field, text=None, x=None, y=None, font_size_mm=None):
        job = self.job(db)
        self.require_active(job, base_revision)
        row = self.revision(db, base_revision)
        try:
            svg = profile.patch_svg(row["svg"], json.loads(job["spec"]), field, text=text, x=x, y=y,
                                    font_size_mm=font_size_mm)
        except ValueError as exc:
            raise Rejected("INVALID_PATCH", str(exc)) from exc
        svg_sha = digest(svg)
        if svg_sha == row["sha"]:
            raise Rejected("NO_CHANGE", "Patch does not change the active source")
        new_revision = identifier("rev", job["label"], base_revision, svg_sha)
        db.execute("INSERT OR IGNORE INTO revision VALUES (?,?,?,?,?)",
                   (new_revision, base_revision, svg_sha, svg, None))
        db.execute("UPDATE job SET candidate=?", (new_revision,))
        return {"revision": new_revision, "revision_sha256": svg_sha, "parent_revision": base_revision,
                "current_candidate": new_revision, "committed_revision": job["head"],
                "changed_objects": [field], "invalidated_for_current_revision": ["pdf", "validation"]}

    def path_for(self, artifact):
        return self.directory / "artifacts" / f"{artifact}.pdf"

    def export(self, db, revision):
        job = self.job(db)
        self.require_active(job, revision)
        row = self.revision(db, revision)
        artifact = db.execute("SELECT * FROM artifact WHERE revision=?", (revision,)).fetchone()
        if artifact is None:
            try:
                pdf = profile.render_svg(row["svg"])
            except ValueError as exc:
                raise Rejected("EXPORT_FAILED", str(exc)) from exc
            pdf_sha = digest(pdf)
            artifact_id = identifier("pdf", revision, pdf_sha)
            db.execute("INSERT INTO artifact VALUES (?,?,?,?)", (artifact_id, revision, pdf_sha, pdf))
            artifact = db.execute("SELECT * FROM artifact WHERE id=?", (artifact_id,)).fetchone()
        return {"revision": revision, "revision_sha256": row["sha"], "artifact": artifact["id"],
                "artifact_sha256": artifact["sha"], "path": str(self.path_for(artifact["id"]))}

    def materialize(self, artifact_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM artifact WHERE id=?", (artifact_id,)).fetchone()
        target = self.path_for(row["id"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            self.check_materialized(row)
            return
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
            scratch = Path(file.name)
            file.write(row["pdf"])
        try:
            # A previously recorded export can be delivered again after response loss.
            os.replace(scratch, target)
        finally:
            scratch.unlink(missing_ok=True)

    def check_materialized(self, row):
        path = self.path_for(row["id"])
        try:
            pdf = path.read_bytes()
        except FileNotFoundError as exc:
            raise Rejected("ARTIFACT_NOT_MATERIALIZED", "Replay the recorded export to restore its file",
                           artifact=row["id"]) from exc
        if digest(pdf) != row["sha"]:
            raise Rejected("ARTIFACT_MISMATCH", "PDF bytes differ from the recorded export", artifact=row["id"])
        return pdf

    def validate(self, db, revision, artifact_id):
        job = self.job(db)
        self.require_active(job, revision)
        row = self.revision(db, revision)
        artifact = db.execute("SELECT * FROM artifact WHERE id=?", (artifact_id,)).fetchone()
        if artifact is None or artifact["revision"] != revision:
            raise Rejected("STALE_ARTIFACT", "Select a PDF exported from the requested revision", revision=revision)
        pdf = self.check_materialized(artifact)
        spec = json.loads(job["spec"])
        report = profile.validate_pair(row["svg"], pdf, spec)
        if report["source_sha256"] != row["sha"] or report["pdf_sha256"] != artifact["sha"]:
            raise Rejected("EVIDENCE_MISMATCH", "Validator inspected bytes other than the recorded source and output")
        report.pop("binding", None)
        binding = (revision, row["sha"], artifact_id, artifact["sha"], job["spec_sha"], VALIDATOR)
        validation_id = identifier("check", *binding, report)
        db.execute("INSERT OR IGNORE INTO validation VALUES (?,?,?,?,?,?,?,?)",
                   (validation_id, *binding, canonical(report)))
        sku_ref = {"sku_id": spec["sku"]["id"]} if "sku" in spec else {}
        return {**report, **sku_ref, "validation": validation_id, "revision": revision, "revision_sha256": row["sha"],
                "artifact": artifact_id, "artifact_sha256": artifact["sha"],
                "spec_sha256": job["spec_sha"], "validator": VALIDATOR}

    def commit(self, db, revision, validation_id):
        job = self.job(db)
        self.require_active(job, revision)
        row = self.revision(db, revision)
        evidence = db.execute("SELECT * FROM validation WHERE id=?", (validation_id,)).fetchone()
        if (evidence is None or evidence["revision"] != revision or evidence["revision_sha"] != row["sha"]
                or evidence["spec_sha"] != job["spec_sha"] or evidence["validator"] != VALIDATOR):
            raise Rejected("STALE_VALIDATION", "Validate the current revision and its exact exported PDF first")
        if json.loads(evidence["report"])["status"] != "pass":
            raise Rejected("VALIDATION_FAILED", "Only passing evidence can confirm this revision",
                           validation=validation_id)
        artifact = db.execute("SELECT * FROM artifact WHERE id=?", (evidence["artifact"],)).fetchone()
        if artifact is None or artifact["sha"] != evidence["artifact_sha"] or artifact["revision"] != revision:
            raise Rejected("STALE_VALIDATION", "Stored evidence no longer matches the output artifact")
        self.check_materialized(artifact)
        if row["confirmation"] not in (None, "imported"):
            raise Rejected("ALREADY_COMMITTED", "The revision is already confirmed", revision=revision)
        db.execute("UPDATE job SET head=?,candidate=NULL", (revision,))
        db.execute("UPDATE revision SET confirmation=? WHERE id=?", (validation_id, revision))
        return {"revision": revision, "committed_revision": revision, "current_candidate": None,
                "validation": validation_id, "artifact": artifact["id"], "confirmation": "validated"}

    def discard(self, db, revision):
        job = self.job(db)
        if job["candidate"] != revision:
            raise Rejected("STALE_REVISION", "Only the current candidate can be discarded",
                           current_revision=self.active(job))
        db.execute("UPDATE job SET candidate=NULL")
        return {"discarded_revision": revision, "committed_revision": job["head"], "current_candidate": None}

    def status(self, operation_id=None):
        with self.connect() as db:
            db.execute("BEGIN")
            if operation_id is not None:
                row = db.execute("SELECT * FROM receipt WHERE id=?", (operation_id,)).fetchone()
                if row is None:
                    raise Rejected("OPERATION_NOT_FOUND", "No receipt for this operation ID", operation_id=operation_id)
                response = json.loads(row["response"])
                return {**response, "status": "succeeded" if response["ok"] else "failed",
                        "command": row["command"], "request_sha256": row["fingerprint"]}
            job = self.job(db)
            return {"label": job["label"], "committed_revision": job["head"], "current_candidate": job["candidate"],
                    "revision_count": db.execute("SELECT COUNT(*) FROM revision").fetchone()[0],
                    "artifact_count": db.execute("SELECT COUNT(*) FROM artifact").fetchone()[0],
                    "validation_count": db.execute("SELECT COUNT(*) FROM validation").fetchone()[0]}
