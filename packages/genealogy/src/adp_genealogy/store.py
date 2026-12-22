"""SQLite state and idempotent requests for one local workspace."""

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager

from .paths import absolute, check


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(kind, value):
    return f"{kind}-{sha256(canonical(value).encode('ascii'))}"


class Store:
    def __init__(self, path, *, read_only=False):
        self.path = absolute(path)
        if self.path.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise ValueError("Store filename must end in .sqlite, .sqlite3 or .db")
        for name in (self.path, *(self.path.with_name(self.path.name + suffix)
                                  for suffix in ("-journal", "-wal", "-shm"))):
            check(name, missing=True)
            if name.exists() and name.stat().st_nlink > 1:
                raise ValueError(f"Hard-linked store file refused: {name}")
        if read_only:
            self.db = sqlite3.connect(
                self.path.as_uri() + "?mode=ro", uri=True, isolation_level=None, timeout=30
            )
            return
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS item (
                ref TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                data TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS head (
                object TEXT PRIMARY KEY,
                revision TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS operation (
                id TEXT PRIMARY KEY,
                request TEXT NOT NULL,
                result TEXT
            );
        """)

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def put(self, kind, value):
        ref = identity(kind, value)
        self.db.execute("INSERT OR IGNORE INTO item VALUES (?, ?, ?)", (ref, kind, canonical(value)))
        return ref

    def get(self, ref, kind=None):
        row = self.db.execute("SELECT kind, data FROM item WHERE ref = ?", (ref,)).fetchone()
        if row is None or (kind is not None and row[0] != kind):
            raise ValueError(f"Unknown reference: {ref}")
        return {"ref": ref, "kind": row[0], **json.loads(row[1])}

    def set_head(self, object_ref, revision):
        self.db.execute("INSERT OR REPLACE INTO head VALUES (?, ?)", (object_ref, revision))

    def require_head(self, object_ref, revision):
        row = self.db.execute("SELECT revision FROM head WHERE object = ?", (object_ref,)).fetchone()
        if row != (revision,):
            raise ValueError("Stale source revision: a newer import is current")

    def run(self, operation_id, request, action):
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", operation_id):
            raise ValueError("Invalid operation ID")
        payload = canonical(request)
        # Reserve before the action so retries after errors keep the same request.
        with self.transaction():
            self.db.execute("INSERT OR IGNORE INTO operation VALUES (?, ?, NULL)", (operation_id, payload))
            existing, _ = self.db.execute(
                "SELECT request, result FROM operation WHERE id = ?", (operation_id,)
            ).fetchone()
            if existing != payload:
                raise ValueError("Operation ID is already bound to a different request")
        with self.transaction():
            row = self.db.execute("SELECT result FROM operation WHERE id = ?", (operation_id,)).fetchone()
            if row[0] is not None:
                return json.loads(row[0])
            result = action()
            self.db.execute("UPDATE operation SET result = ? WHERE id = ?", (canonical(result), operation_id))
            return result

    def operation(self, operation_id):
        row = self.db.execute(
            "SELECT request, result FROM operation WHERE id = ?", (operation_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"Unknown operation: {operation_id}")
        return {
            "operation_id": operation_id,
            "request": json.loads(row[0]),
            "status": "complete" if row[1] is not None else "pending",
            "result": json.loads(row[1]) if row[1] is not None else None,
        }
