"""Transactional state, immutable references and operation receipts."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager

from .paths import ArchiveError, safe_path

APPLICATION_ID = 0x41445041


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(encode(value).encode("utf-8"))


@contextmanager
def open_store(path, *, initialize=False, write=False):
    path = safe_path(path)
    if path.exists():
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ArchiveError("Store must be a regular file with one link")
    elif not initialize:
        raise ArchiveError("Store missing. Start with import-batch.")
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = safe_path(path.with_name(path.name + suffix))
        if sidecar.exists() and (not sidecar.is_file() or sidecar.stat().st_nlink != 1):
            raise ArchiveError("Store sidecar must be a regular file with one link")
    mode = "rw" if write else "ro"
    location = path if initialize else path.as_uri() + f"?mode={mode}"
    database = sqlite3.connect(location, uri=not initialize, isolation_level=None)
    try:
        database.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        app_id = database.execute("PRAGMA application_id").fetchone()[0]
        version = database.execute("PRAGMA user_version").fetchone()[0]
        if initialize and (app_id, version) == (0, 0):
            if database.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise ArchiveError("Store belongs to a different application")
            database.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            database.execute("PRAGMA user_version = 1")
            database.execute("CREATE TABLE objects (ref TEXT PRIMARY KEY, body TEXT NOT NULL)")
            database.execute("CREATE TABLE blobs (sha256 TEXT PRIMARY KEY, body BLOB NOT NULL)")
            database.execute("CREATE TABLE operations (id TEXT PRIMARY KEY, request TEXT, receipt TEXT)")
            database.execute("CREATE TABLE head (slot INTEGER PRIMARY KEY CHECK(slot = 1), ref TEXT)")
            database.execute("CREATE TABLE sources (path TEXT PRIMARY KEY)")
        elif (app_id, version) != (APPLICATION_ID, 1):
            raise ArchiveError("Unknown archives store format")
        yield Store(database)
        database.commit()
    finally:
        database.close()


class Store:
    def __init__(self, database):
        self.db = database

    def put(self, kind, value):
        ref = f"{kind}:{fingerprint(value)}"
        self.db.execute("INSERT OR IGNORE INTO objects VALUES (?, ?)", (ref, encode(value)))
        return ref

    def get(self, ref, kind):
        row = self.db.execute("SELECT body FROM objects WHERE ref = ?", (ref,)).fetchone()
        if row is None or ref != f"{kind}:{digest(row[0].encode('utf-8'))}":
            raise ArchiveError(f"Unknown or corrupt {kind} reference: {ref}")
        return json.loads(row[0])

    def put_blobs(self, blobs):
        self.db.executemany("INSERT OR IGNORE INTO blobs VALUES (?, ?)", blobs.items())

    def blob(self, sha256):
        row = self.db.execute("SELECT body FROM blobs WHERE sha256 = ?", (sha256,)).fetchone()
        if row is None or digest(row[0]) != sha256:
            raise ArchiveError(f"Missing or corrupt stored content: {sha256}")
        return row[0]

    def head(self):
        row = self.db.execute("SELECT ref FROM head WHERE slot = 1").fetchone()
        return row[0] if row else None

    def set_head(self, ref):
        self.db.execute("INSERT OR REPLACE INTO head VALUES (1, ?)", (ref,))

    def sources(self):
        return [row[0] for row in self.db.execute("SELECT path FROM sources")]

    def record_source(self, path):
        self.db.execute("INSERT OR IGNORE INTO sources VALUES (?)", (str(path),))

    def receipt(self, operation_id):
        row = self.db.execute("SELECT receipt FROM operations WHERE id = ?", (operation_id,)).fetchone()
        if row is None:
            raise ArchiveError(f"Unknown operation ID: {operation_id}")
        return json.loads(row[0])

    def mutate(self, operation_id, command, payload, apply):
        request = fingerprint([command, payload])
        row = self.db.execute(
            "SELECT request, receipt FROM operations WHERE id = ?", (operation_id,)
        ).fetchone()
        if row is not None:
            if row[0] != request:
                raise ArchiveError(f"Operation ID used with a different request: {operation_id}")
            return {**json.loads(row[1]), "replayed": True}
        receipt = {"ok": True, "operation_id": operation_id, "command": command, **apply()}
        self.db.execute("INSERT INTO operations VALUES (?, ?, ?)", (operation_id, request, encode(receipt)))
        return {**receipt, "replayed": False}
