"""SQLite-backed immutable objects and idempotent command receipts."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .inputs import InputError

APPLICATION_ID = 0x4C504144


class StateError(ValueError):
    """A command cannot be applied to the selected state."""


def encode(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@contextmanager
def open_store(path: Path, *, create: bool = False):
    if create:
        if path.exists() and not path.is_file():
            raise StateError("Store must be a regular local file")
        database = sqlite3.connect(path, isolation_level=None)
    else:
        if not path.is_file():
            raise StateError("Store does not exist. Start with import-mvr or import-patch.")
        database = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, isolation_level=None)
    try:
        database.execute("BEGIN IMMEDIATE" if create else "BEGIN")
        app_id = database.execute("PRAGMA application_id").fetchone()[0]
        version = database.execute("PRAGMA user_version").fetchone()[0]
        if create and (app_id, version) == (0, 0):
            if database.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise StateError("Store file belongs to another application")
            database.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            database.execute("PRAGMA user_version = 1")
            database.execute("CREATE TABLE objects (ref TEXT PRIMARY KEY, kind TEXT, body TEXT)")
            database.execute("CREATE TABLE operations (id TEXT PRIMARY KEY, request TEXT, receipt TEXT)")
            database.execute("CREATE TABLE head (slot INTEGER PRIMARY KEY CHECK(slot = 1), ref TEXT)")
        elif (app_id, version) != (APPLICATION_ID, 1):
            raise StateError("Unknown lighting store format")
        yield Store(database)
        database.commit()
    finally:
        database.close()


class Store:
    def __init__(self, database):
        self.database = database

    def put(self, kind: str, body: dict) -> str:
        payload = encode(body)
        ref = f"{kind}:{digest(payload.encode('utf-8'))}"
        self.database.execute("INSERT OR IGNORE INTO objects VALUES (?, ?, ?)", (ref, kind, payload))
        return ref

    def get(self, ref: str, kind: str) -> dict:
        row = self.database.execute(
            "SELECT body FROM objects WHERE ref = ? AND kind = ?", (ref, kind)
        ).fetchone()
        if row is None:
            raise StateError(f"Unknown {kind} reference: {ref}")
        payload = row[0]
        if not isinstance(payload, str) or ref != f"{kind}:{digest(payload.encode('utf-8'))}":
            raise StateError(f"Stored {kind} content does not match its reference: {ref}")
        try:
            body = json.loads(payload)
        except (ValueError, RecursionError) as error:
            raise StateError(f"Invalid stored {kind} JSON: {ref}") from error
        if not isinstance(body, dict):
            raise StateError(f"Invalid stored {kind} object: {ref}")
        return body

    def head(self) -> str | None:
        row = self.database.execute("SELECT ref FROM head WHERE slot = 1").fetchone()
        return row[0] if row else None

    def set_head(self, ref: str):
        self.database.execute(
            "INSERT INTO head VALUES (1, ?) ON CONFLICT(slot) DO UPDATE SET ref = excluded.ref",
            (ref,),
        )

    def status(self, operation_id: str) -> dict:
        row = self.database.execute(
            "SELECT receipt FROM operations WHERE id = ?", (operation_id,)
        ).fetchone()
        if row is None:
            raise StateError(f"Unknown operation ID: {operation_id}")
        return json.loads(row[0])

    def mutate(self, operation_id: str, command: str, payload: dict, apply) -> dict:
        request = digest(encode([command, payload]).encode("utf-8"))
        row = self.database.execute(
            "SELECT request, receipt FROM operations WHERE id = ?", (operation_id,)
        ).fetchone()
        if row is not None:
            if row[0] != request:
                raise StateError(f"Operation ID already used with a different request: {operation_id}")
            return {**json.loads(row[1]), "replayed": True}

        receipt = {"operation_id": operation_id, "command": command}
        self.database.execute("SAVEPOINT operation")
        try:
            receipt.update(apply(self))
            receipt["ok"] = True
        except (InputError, StateError) as error:
            self.database.execute("ROLLBACK TO operation")
            receipt.update(ok=False, error=str(error))
        self.database.execute("RELEASE operation")
        self.database.execute(
            "INSERT INTO operations VALUES (?, ?, ?)", (operation_id, request, encode(receipt))
        )
        return {**receipt, "replayed": False}
