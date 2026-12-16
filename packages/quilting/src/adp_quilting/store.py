"""Transactional local state for quilt audit and revision operations."""

from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3

from .audit import audit, derive_tables, grid_alternatives, pattern_shape, revision_ref, size_shape, verify_export
from .contract import DOMAIN, QuiltError, canonical, digest, fields, identifier, integer, parse_json, ref, reference


class QuiltStore:
    """A single pattern's durable operation log, candidates and revisions."""

    def __init__(self, path):
        self.path = Path(path)

    def run(self, command, operation_id, **inputs):
        """Apply a command once, or replay the original receipt for the same request."""
        operations = {
            "init": ("pattern", self._init),
            "propose": ("base size", self._propose),
            "propose-grid": ("base size_id columns rows", self._propose_grid),
            "validate": ("candidate", self._validate),
            "select": ("candidate validation", self._select),
            "commit": ("candidate validation", self._commit),
            "export": ("revision", self._export),
        }
        if command not in operations:
            raise QuiltError("unknown_command", f"Unknown store command: {command}.")
        identifier(operation_id, "/operation_id")
        expected, apply = operations[command]
        fields(inputs, expected, "/inputs")
        request = canonical({"command": command, "inputs": inputs})

        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS operations "
                "(id TEXT PRIMARY KEY, request TEXT NOT NULL, receipt TEXT NOT NULL)"
            )
            previous = db.execute(
                "SELECT request, receipt FROM operations WHERE id = ?", (operation_id,),
            ).fetchone()
            if previous is not None:
                if previous[0] != request:
                    raise QuiltError("operation_id_conflict", "Use a new operation ID for a different request.")
                receipt = parse_json(previous[1])
                if command == "propose-grid" and (
                    "result" in receipt or "alternatives" in receipt.get("error", {})
                ):
                    # Replaying a receipt does not require the base to be head.
                    self._verified_grid_base(db, inputs["base"])
            else:
                db.execute("SAVEPOINT operation")
                try:
                    receipt = {"result": apply(db, **inputs)}
                except QuiltError as exc:
                    if exc.record["code"] == "base_integrity_error":
                        # A damaged store cannot produce a durable operation receipt.
                        raise
                    db.execute("ROLLBACK TO operation")
                    receipt = {"error": exc.record}
                db.execute("RELEASE operation")
                db.execute(
                    "INSERT INTO operations VALUES (?, ?, ?)",
                    (operation_id, request, canonical(receipt)),
                )
        if "error" in receipt:
            error = receipt["error"]
            context = {key: value for key, value in error.items() if key not in ("code", "detail")}
            raise QuiltError(error["code"], error["detail"], **context)
        return receipt["result"]

    def _read_only(self):
        if not self.path.is_file():
            raise QuiltError("store_not_found", "No local quilt store exists at this path.")
        return closing(sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True))

    def status(self, operation_id):
        """Retrieve the stored result or error for an operation ID."""
        identifier(operation_id, "/operation_id")
        with self._read_only() as db:
            row = db.execute("SELECT receipt FROM operations WHERE id = ?", (operation_id,)).fetchone()
        if row is None:
            raise QuiltError("operation_not_found", f"No receipt exists for operation {operation_id}.")
        return {"operation_id": operation_id, **parse_json(row[0])}

    def inspect(self, object_ref=None):
        """Read the current head or a saved revision, candidate, validation or artifact."""
        with self._read_only() as db:
            db.execute("BEGIN")
            head = self._head(db)
            selected = self._get(db, "selected")
            if object_ref is None:
                object_ref = head
            if not isinstance(object_ref, str):
                raise QuiltError("invalid_input", "Expected an object reference.", path="/ref")
            kind = object_ref.partition("_")[0]
            if kind not in {"revision", "candidate", "validation", "artifact"}:
                raise QuiltError("invalid_input", "Unknown object reference kind.", path="/ref")
            reference(object_ref, kind, "/ref")
            record = self._get(db, object_ref)
        if record is None:
            raise QuiltError("reference_not_found", f"Unknown reference: {object_ref}.")
        return {"kind": kind, "ref": object_ref, "head": head, "selected": selected, "record": record}

    @staticmethod
    def _get(db, key):
        row = db.execute("SELECT body FROM records WHERE key = ?", (key,)).fetchone()
        return None if row is None else parse_json(row[0])

    @staticmethod
    def _put(db, key, value):
        db.execute(
            "INSERT INTO records VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET body = excluded.body",
            (key, canonical(value)),
        )

    def _require(self, db, key, kind):
        reference(key, kind, f"/{kind}")
        value = self._get(db, key)
        if value is None:
            raise QuiltError("reference_not_found", f"Unknown reference: {key}.")
        return value

    def _head(self, db):
        head = self._get(db, "head")
        if head is None:
            raise QuiltError("store_uninitialized", "Initialize a valid quilt pattern first.")
        return head

    def _save_revision(self, db, pattern, parent=None, changed_size=None, candidate=None, validation=None):
        revision = revision_ref(pattern, parent, changed_size)
        record = {
            "pattern": pattern, "parent": parent, "changed_size": changed_size,
            "candidate": candidate, "validation": validation,
        }
        self._put(db, revision, record)
        self._put(db, "head", revision)
        self._put(db, "selected", None)
        return {"revision": revision, "parent": parent, "changed_size": changed_size, "pattern_id": pattern["id"]}

    def _init(self, db, pattern):
        if self._get(db, "head") is not None:
            raise QuiltError("already_initialized", "This store already has a committed pattern.")
        report = audit(pattern)
        if not report["valid"]:
            raise QuiltError("pattern_invalid", "The initial pattern failed audit.", findings=report["findings"])
        return self._save_revision(db, pattern)

    def _check_base(self, db, base):
        reference(base, "revision", "/base")
        if self._head(db) != base:
            raise QuiltError("stale_base", "Base revision is no longer the current head.")

    def _verified_grid_base(self, db, base):
        try:
            record = self._get(db, base)
            fields(record, "pattern parent changed_size candidate validation", "/base")
            pattern = record["pattern"]
            pattern_shape(pattern)
            actual = revision_ref(pattern, record["parent"], record["changed_size"])
        except QuiltError as exc:
            raise QuiltError("base_integrity_error", "Stored base revision is missing or invalid.") from exc
        if actual != base:
            raise QuiltError("base_integrity_error", "Stored base revision does not match its content reference.")
        return pattern

    def _propose(self, db, base, size):
        self._check_base(db, base)
        size_shape(size, "/size")
        pattern = self._get(db, base)["pattern"]
        index = self._size_index(pattern, size["id"])
        if size == pattern["sizes"][index]:
            raise QuiltError("no_change", "The size already matches the base revision.")
        pattern["sizes"][index] = size
        return self._save_candidate(db, base, size["id"], pattern)

    @staticmethod
    def _size_index(pattern, size_id):
        for index, size in enumerate(pattern["sizes"]):
            if size["id"] == size_id:
                return index
        raise QuiltError("unknown_size", f"Unknown size: {size_id}.")

    def _propose_grid(self, db, base, size_id, columns, rows):
        self._check_base(db, base)
        identifier(size_id, "/size_id")
        integer(columns, "/columns")
        integer(rows, "/rows")
        pattern = self._verified_grid_base(db, base)
        index = self._size_index(pattern, size_id)
        before = deepcopy(pattern["sizes"][index])
        grid = {"columns": columns, "rows": rows}
        if before["grid"] == grid:
            raise QuiltError("no_change", "The grid already matches the base revision.")
        previous_strips = derive_tables(pattern)["tables"][index]["strips"]
        after = pattern["sizes"][index]
        after["grid"] = grid
        derived = derive_tables(pattern)
        if not derived["valid"]:
            findings = derived["findings"]
            context = {}
            if any(item["code"] == "panel_not_centered" and item["size_id"] == size_id for item in findings):
                context = {"base": base, "size_id": size_id, "units": pattern["units"],
                           "alternatives": grid_alternatives(pattern, index, before["grid"])}
            raise QuiltError("grid_invalid", "This grid cannot preserve the profile constraints.",
                             findings=findings, **context)
        target = derived["tables"][index]
        for table in ("assembly", "cuts", "purchases"):
            after[table] = target[table]
        size_shape(after, f"/sizes/{index}")
        generation = {
            "method": "grid",
            "units": pattern["units"],
            "fabric_constraints": pattern["fabrics"],
            "seam_allowance": pattern["seam_allowance"],
            "panel": pattern["panel"],
            "before": {**before, "strips": previous_strips},
            "after": {**after, "strips": target["strips"]},
        }
        return self._save_candidate(db, base, size_id, pattern, generation=generation)

    def _save_candidate(self, db, base, size_id, pattern, **evidence):
        record = {"base": base, "changed_size": size_id, "pattern": pattern, **evidence}
        candidate = ref("candidate", record)
        self._put(db, candidate, record)
        return {"candidate": candidate, "base": base, "changed_size": size_id, **evidence}

    def _current_candidate(self, db, candidate):
        record = self._require(db, candidate, "candidate")
        self._check_base(db, record["base"])
        return record

    def _validate(self, db, candidate):
        record = self._current_candidate(db, candidate)
        evidence = {"candidate": candidate, "base": record["base"], **audit(record["pattern"])}
        validation = ref("validation", evidence)
        self._put(db, validation, evidence)
        return {"validation": validation, **evidence}

    def _require_valid_evidence(self, db, candidate, validation, base):
        evidence = self._require(db, validation, "validation")
        if evidence["candidate"] != candidate or evidence["base"] != base:
            raise QuiltError("evidence_mismatch", "Validation must match the candidate and current base.")
        if not evidence["valid"]:
            raise QuiltError("validation_failed", "The candidate failed validation.", findings=evidence["findings"])

    def _select(self, db, candidate, validation):
        record = self._current_candidate(db, candidate)
        self._require_valid_evidence(db, candidate, validation, record["base"])
        selected = {"candidate": candidate, "validation": validation, "base": record["base"]}
        self._put(db, "selected", selected)
        return selected

    def _commit(self, db, candidate, validation):
        record = self._current_candidate(db, candidate)
        base = record["base"]
        self._require_valid_evidence(db, candidate, validation, base)
        if self._get(db, "selected") != {"candidate": candidate, "validation": validation, "base": base}:
            raise QuiltError("selection_required", "Select this candidate with its validation before committing.")
        return self._save_revision(
            db, record["pattern"], base, record["changed_size"], candidate, validation,
        )

    def _export(self, db, revision):
        record = self._require(db, revision, "revision")
        document = {
            "domain": DOMAIN, "revision": revision, "parent": record["parent"],
            "changed_size": record["changed_size"], "pattern": record["pattern"],
            "tables": audit(record["pattern"])["tables"],
        }
        artifact = ref("artifact", document)
        bundle = {"artifact": artifact, "sha256": digest(document), "document": document}
        verify_export(bundle)
        self._put(db, artifact, bundle)
        return bundle
