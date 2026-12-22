"""A local, serialized workflow with reproducible evidence and retry receipts."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from . import delivery
from .files import PhotoError, digest, directory, json_bytes, path_stat, regular, token
from .reconcile import capture


def require(condition, code, message):
    if not condition:
        raise PhotoError(code, message)


def open_state(workspace, *, initialize):
    workspace = directory(workspace, create=initialize)
    database = workspace / "photo.sqlite3"
    regular(database, optional=initialize, writable=True)
    for suffix in ("-journal", "-wal", "-shm"):
        regular(workspace / f"{database.name}{suffix}", optional=True, writable=True)
    return workspace, sqlite3.connect(database, timeout=15, isolation_level=None)


class Workflow:
    def __init__(self, workspace, database):
        self.workspace = workspace
        self.database = database

    def start(self):
        # Reserve the writer before reading state to avoid deferred lock upgrades.
        self.database.execute("BEGIN IMMEDIATE")
        self.database.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        self.database.execute(
            "CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, body TEXT NOT NULL)"
        )
        self.database.execute(
            "CREATE TABLE IF NOT EXISTS receipts "
            "(id TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)"
        )

    def get(self, key):
        row = self.database.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set(self, key, value):
        self.database.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    def save(self, kind, body):
        encoded = json_bytes(body)
        reference = f"{kind}-{digest(encoded)}"
        self.database.execute("INSERT OR IGNORE INTO records VALUES (?, ?)", (reference, encoded))
        return reference

    def load(self, kind, reference):
        require(isinstance(reference, str) and reference.startswith(f"{kind}-"),
                "invalid_reference", f"Expected a {kind} reference")
        row = self.database.execute("SELECT body FROM records WHERE id = ?", (reference,)).fetchone()
        require(row is not None, "unknown_reference", f"Unknown {kind}: {reference}")
        body = json.loads(row[0])
        require(reference == f"{kind}-{digest(json_bytes(body))}", "state_mismatch",
                f"{kind} record differs from its reference")
        return body

    def receipt(self, operation_id):
        row = self.database.execute(
            "SELECT request, result FROM receipts WHERE id = ?", (token(operation_id),)
        ).fetchone()
        return [json.loads(value) for value in row] if row else None

    def status(self, operation_id=None):
        receipt = self.receipt(operation_id) if operation_id else None
        return {
            "source": self.get("source"), "head": self.get("head"),
            "operation_id": operation_id, "receipt": receipt[1] if receipt else None,
        }

    def root(self):
        return directory(Path(self.get("root")))

    def fresh(self, source):
        snapshot = self.load("source", source)
        require(source == self.get("source"), "stale_evidence", "A newer source revision was imported")
        require(capture(self.root(), snapshot["inputs"]) == snapshot, "stale_evidence",
                "Input tables or media changed; import and validate again")
        return snapshot

    def import_inputs(self, root, before, after, mapping, xmp):
        root = directory(root)
        require(self.get("root") in (None, str(root)), "source_root_mismatch",
                "This workspace is bound to a different source root")
        inputs = {"before": before, "after": after, "mapping": mapping, "xmp": xmp}
        require(len({name.casefold() for name in inputs.values()}) == 4,
                "invalid_input", "Use four separate input CSV paths")
        snapshot = capture(root, inputs)
        source = self.save("source", snapshot)
        self.set("root", str(root))
        self.set("source", source)
        return {"source": source, "head": self.get("head"), "table_sha256": snapshot["table_sha256"]}

    def propose(self, source):
        snapshot = self.fresh(source)
        base = self.get("head")
        candidate = self.save("candidate", {"source": source, "base": base})
        return {"candidate": candidate, "source": source, "base": base, "delta": snapshot["delta"]}

    def review(self, candidate):
        proposal = self.load("candidate", candidate)
        require(proposal["base"] == self.get("head"), "stale_candidate", "Committed head changed")
        return proposal, self.fresh(proposal["source"])

    def validate(self, candidate):
        proposal, snapshot = self.review(candidate)
        pending = snapshot["delta"]["unresolved"]
        validation = self.save(
            "validation",
            {"candidate": candidate, "source": proposal["source"], "unresolved_count": len(pending)},
        )
        return {
            "validation": validation, "candidate": candidate,
            "ready": True, "requires_unresolved_acknowledgment": bool(pending),
            "counts": {key: len(records) for key, records in snapshot["delta"].items()},
        }

    def commit(self, candidate, validation, accept_unresolved=False):
        proposal, snapshot = self.review(candidate)
        evidence = self.load("validation", validation)
        require(evidence["candidate"] == candidate and evidence["source"] == proposal["source"],
                "stale_evidence", "Validation belongs to a different candidate")
        require(accept_unresolved or not snapshot["delta"]["unresolved"], "unresolved_items",
                "Inspect pending items, then acknowledge their exclusion with --accept-unresolved")
        revision = self.save("revision", {**proposal, "candidate": candidate, "validation": validation})
        self.set("head", revision)
        return {"revision": revision, "candidate": candidate, "validation": validation}

    def plan(self, revision):
        record = self.load("revision", revision)
        snapshot = self.load("source", record["source"])
        return record, delivery.manifest(revision, snapshot)

    def export(self, revision):
        record, plan = self.plan(revision)
        parent = self.workspace / "deliveries"
        folder = parent / revision
        # Recover an already promoted artifact even if the previous receipt was interrupted.
        if path_stat(parent) is not None:
            directory(parent)
            if path_stat(folder) is not None:
                return delivery.verify(folder, plan)
        require(revision == self.get("head"), "stale_revision", "Only the current head can be exported")
        self.fresh(record["source"])
        return delivery.export(self.workspace, self.root(), plan)

    def verify(self, revision, folder=None):
        _, plan = self.plan(revision)
        folder = directory(folder) if folder is not None else self.workspace / "deliveries" / revision
        return delivery.verify(folder, plan)

    def run(self, command, arguments, operation_id):
        if operation_id is None:
            return getattr(self, command)(**arguments)
        request = {"command": command, "arguments": arguments}
        receipt = self.receipt(operation_id)
        if receipt:
            previous, result = receipt
            require(previous == request, "operation_conflict", "Operation ID already has another request")
            if command == "export":
                self.verify(arguments["revision"])
            return result
        result = getattr(self, command)(**arguments)
        self.database.execute(
            "INSERT INTO receipts VALUES (?, ?, ?)",
            (operation_id, json_bytes(request), json_bytes(result)),
        )
        return result


def run(workspace, command, arguments, operation_id):
    if command == "import_inputs":
        root = directory(arguments["root"])
        proposed_workspace = Path(os.path.abspath(workspace))
        require(not (root.is_relative_to(proposed_workspace) or proposed_workspace.is_relative_to(root)),
                "unsafe_path", "Source and workspace must be disjoint")
    workspace, database = open_state(workspace, initialize=command == "import_inputs")
    with closing(database), database:
        workflow = Workflow(workspace, database)
        workflow.start()
        return workflow.run(command, arguments, operation_id)
