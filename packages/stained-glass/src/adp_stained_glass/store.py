# SPDX-License-Identifier: Apache-2.0
"""Local revision, candidate, validation and output storage."""
from contextlib import contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile

from . import geometry_probe as geometry
from . import cut_guide, io_probe, seam_range, verify_outputs
from .contract import PROFILE, SPLIT_PROFILE, ContractError, canonical, digest, geometry_report, identifier, require_profile


def _is_regular_delivery_file(entry):
    attributes = getattr(entry, "st_file_attributes", 0)
    return stat.S_ISREG(entry.st_mode) and not (attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


class Store:
    def __init__(self, path):
        self.directory = Path(path).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.database = self.directory / "state.sqlite3"

    @contextmanager
    def transaction(self):
        connection = sqlite3.connect(self.database, timeout=10)
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                    connection.execute("CREATE TABLE records (id TEXT PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL, payload BLOB)")
                    connection.execute("CREATE TABLE receipts (operation_id TEXT PRIMARY KEY, request_hash TEXT NOT NULL, body TEXT NOT NULL)")
                    connection.execute("PRAGMA user_version = 1")
                elif version != 1:
                    raise ContractError("STORE_VERSION_UNSUPPORTED", "Unsupported local store version.", version=version)
                yield connection
        finally:
            connection.close()

    @staticmethod
    def head(connection):
        row = connection.execute("SELECT value FROM meta WHERE key = 'head'").fetchone()
        return row[0] if row else None

    @staticmethod
    def set_head(connection, revision):
        connection.execute("INSERT OR REPLACE INTO meta VALUES ('head', ?)", (revision,))

    def material_ids(self, connection):
        row = connection.execute("SELECT value FROM meta WHERE key = 'material_ids'").fetchone()
        if row is not None:
            return json.loads(row[0])
        # Alpha 1 stored only assignments. Its edits never change material IDs,
        # so its current revision still carries the complete original list.
        head = self.head(connection)
        if head is None:
            return []
        _, body, _ = self.get(connection, head, "rev")
        return sorted({piece["material_id"] for piece in body["model"]["pieces"]})

    @staticmethod
    def save_material_ids(connection, material_ids):
        connection.execute("INSERT OR IGNORE INTO meta VALUES ('material_ids', ?)", (canonical(material_ids),))

    @staticmethod
    def put(connection, kind, body, payload=None):
        ref = f"{kind}_{digest(body)}"
        connection.execute("INSERT OR IGNORE INTO records VALUES (?, ?, ?, ?)",
                           (ref, kind, canonical(body), payload))
        return ref

    @staticmethod
    def get(connection, ref, *kinds):
        row = connection.execute("SELECT kind, body, payload FROM records WHERE id = ?", (ref,)).fetchone()
        if not row or row[0] not in kinds:
            raise ContractError("REFERENCE_NOT_FOUND", "Reference does not exist or has the wrong kind.", ref=ref, expected=list(kinds))
        return row[0], json.loads(row[1]), row[2]

    def read(self, command, **options):
        with self.transaction() as connection:
            result = getattr(self, f"read_{command}")(connection, **options)
        # Observe the filesystem after releasing the SQLite writer lock.
        if command == "status":
            info = result.get("receipt", {}).get("result", {})
            if "artifact" in info:
                result["delivery"] = self.artifact_delivery(info["artifact"], info)
            for artifact in result.get("artifacts", ()):
                artifact["delivery"] = self.artifact_delivery(artifact["artifact"], artifact)
        elif command == "inspect" and result["kind"] == "art":
            result["delivery"] = self.artifact_delivery(result["ref"], result)
        return result

    def write(self, command, operation_id, **options):
        if not identifier(operation_id):
            raise ContractError("INVALID_REQUEST", "Use an operation ID of 1–128 letters, digits, underscores, dots or hyphens.")
        request_hash = digest({"command": command, "arguments": options})
        artifact_data = None
        with self.transaction() as connection:
            row = connection.execute("SELECT request_hash, body FROM receipts WHERE operation_id = ?", (operation_id,)).fetchone()
            if row is not None:
                if row[0] != request_hash:
                    raise ContractError("OPERATION_ID_CONFLICT", "The operation ID already refers to a different request.", operation_id=operation_id)
                receipt = json.loads(row[1])
            else:
                connection.execute("SAVEPOINT operation")
                try:
                    result = getattr(self, f"write_{command}")(connection, **options)
                    receipt = {"ok": True, "operation_id": operation_id, "result": result}
                except ContractError as exc:
                    connection.execute("ROLLBACK TO operation")
                    receipt = {"ok": False, "operation_id": operation_id, "error": exc.error}
                connection.execute("RELEASE operation")
                connection.execute("INSERT INTO receipts VALUES (?, ?, ?)", (operation_id, request_hash, canonical(receipt)))
            if command in ("export", "export_cut_guide", "export_strip_cut_guide") and receipt["ok"]:
                ref = receipt["result"]["artifact"]
                _, info, payload = self.get(connection, ref, "art")
                artifact_data = ref, info, payload
        if artifact_data is not None:
            ref, info, payload = artifact_data
            try:
                self.materialize(ref, info, payload)
            except OSError as exc:
                raise ContractError(
                    "LOCAL_IO_ERROR", "The artifact was saved, but the output file could not be delivered.",
                    operation_id=operation_id, artifact=ref, receipt_saved=True, retryable=True,
                    delivery=self.artifact_delivery(ref, info), reason=str(exc),
                ) from exc
        return receipt

    def read_status(self, connection, operation_id):
        head = self.head(connection)
        if operation_id is not None:
            row = connection.execute("SELECT body FROM receipts WHERE operation_id = ?", (operation_id,)).fetchone()
            if row is None:
                raise ContractError("OPERATION_NOT_FOUND", "There is no receipt for this operation ID.", operation_id=operation_id)
            return {"head": head, "receipt": json.loads(row[0])}
        artifacts = []
        for ref, body in connection.execute("SELECT id, body FROM records WHERE kind = 'art' ORDER BY id"):
            info = json.loads(body)
            artifacts.append({"artifact": ref, **info, "current": info["revision"] == head,
                              "path": str(self.artifact_path(ref, info["format"]))})
        profile = self.get(connection, head, "rev")[1]["profile"] if head else PROFILE
        return {"head": head, "profile": profile, "artifacts": artifacts}

    def read_inspect(self, connection, ref):
        head = self.head(connection)
        if ref is None:
            if head is None:
                raise ContractError("UNINITIALIZED", "Initialize this store with a structured model.")
            ref = head
        kind, body, _ = self.get(connection, ref, "rev", "cand", "val", "art")
        result = {"ref": ref, "kind": kind, "head": head, **body}
        if kind in ("rev", "cand"):
            result["objects"] = {"panel": "panel", "piece_ids": [p["id"] for p in body["model"]["pieces"]],
                                 "material_ids": self.material_ids(connection),
                                 "seam_ids": [s["id"] for s in body["model"]["shared_seams"]]}
        if kind == "rev":
            operations = ["area"]
            if ref == head:
                if body["profile"] == PROFILE:
                    operations = ["scale", "move-seam", "seam-range", "reassign-material", "area",
                                  "export", "export-cut-guide", "split-piece"]
                else:
                    operations = ["scale", "reassign-material", "area", "export", "export-strip-cut-guide"]
            result.update(current=ref == head, available_operations=operations)
        elif kind == "cand":
            valid_refs = []
            for validation, raw in connection.execute("SELECT id, body FROM records WHERE kind = 'val' ORDER BY id"):
                evidence = json.loads(raw)
                if evidence["candidate"] == ref and evidence["valid"]:
                    valid_refs.append(validation)
            current_base = body["base_revision"] == head
            operations = ["validate"]
            if current_base:
                operations.append("reassign-material")
                if valid_refs:
                    operations.append("commit")
            result.update(current_base=current_base, passing_validations=valid_refs,
                          available_operations=operations)
        elif kind == "art":
            result.update(current=body["revision"] == head, path=str(self.artifact_path(ref, body["format"])))
        return result

    def write_init(self, connection, model):
        if self.head(connection) is not None:
            raise ContractError("ALREADY_INITIALIZED", "This store already has a current revision.", head=self.head(connection))
        report = geometry_report(model, {})
        if not report["valid"]:
            raise ContractError("INVALID_GEOMETRY", "Initial model does not pass geometric checks.", violations=report["violations"])
        model_hash = digest(model)
        revision = self.put(connection, "rev", {"model": model, "model_hash": model_hash,
                                                  "parent_revision": None, "profile": PROFILE})
        self.set_head(connection, revision)
        self.save_material_ids(connection, self.material_ids(connection))
        return {"revision": revision, "model_hash": model_hash, "profile": PROFILE}

    def _current_base(self, connection, base):
        _, body, _ = self.get(connection, base, "rev")
        current = self.head(connection)
        if current != base:
            raise ContractError("STALE_BASE", "The requested base is no longer current.", base_revision=base, head=current)
        return body

    def _candidate(self, connection, base, operation, model, changed_pieces, *, profile=PROFILE, **lineage):
        require_profile(model, profile)
        model_hash = digest(model)
        result = {"base_revision": base, "model_hash": model_hash, "changed_pieces": changed_pieces,
                  "operation": operation, **lineage}
        candidate = self.put(connection, "cand", {"model": model, "profile": profile, **result})
        return {"candidate": candidate, **result}

    def write_scale(self, connection, base, factor):
        body = self._current_base(connection, base)
        model = body["model"]
        try:
            scaled = geometry.scale_model(model, factor)
        except ValueError as exc:
            raise ContractError("EDIT_REJECTED", str(exc), base_revision=base) from exc
        return self._candidate(connection, base, {"command": "scale", "factor": factor}, scaled,
                               [piece["id"] for piece in model["pieces"]], profile=body["profile"])

    def write_move_seam(self, connection, base, seam, x):
        body = self._current_base(connection, base)
        if body["profile"] != PROFILE:
            raise ContractError("UNSUPPORTED_PROFILE", "Seam movement requires the two-rectangle profile.",
                                profile=body["profile"])
        model = body["model"]
        source = model["shared_seams"][0]
        if seam != source["id"]:
            raise ContractError("REFERENCE_NOT_FOUND", "No matching shared seam exists in this model.", ref=seam)
        try:
            moved = geometry.move_shared_vertical_seam(model, seam, x)
        except ValueError as exc:
            raise ContractError("EDIT_REJECTED", str(exc), base_revision=base, seam=seam) from exc
        return self._candidate(connection, base, {"command": "move-seam", "seam": seam, "x_mm": x}, moved,
                               [source["left_piece"], source["right_piece"]])

    def _verified_revision(self, connection, ref, load_revision):
        try:
            body = load_revision(connection, ref)
            model = body["model"]
            profile = body["profile"]
            if not isinstance(model, dict) or not isinstance(profile, str):
                raise ValueError("Invalid revision fields.")
            if digest(model) != body["model_hash"] or f"rev_{digest(body)}" != ref:
                raise ValueError("Revision or model digest mismatch.")
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ContractError("STORE_INTEGRITY_ERROR", "The stored revision is malformed or has inconsistent digests.",
                                revision=ref) from exc
        return body

    def read_seam_range(self, connection, base, seam, material_max, target_x):
        body = self._verified_revision(connection, base, self._current_base)
        model, profile = body["model"], body["profile"]
        if profile != PROFILE:
            raise ContractError("UNSUPPORTED_PROFILE", "Seam range requires the two-rectangle profile.",
                                profile=profile)
        require_profile(model)
        source = model["shared_seams"][0]
        if seam != source["id"]:
            raise ContractError("REFERENCE_NOT_FOUND", "No matching shared seam exists in this model.", ref=seam)
        report = seam_range.analyze(model, source, material_max, self.material_ids(connection), target_x)
        return {"base_revision": base, "model_hash": body["model_hash"], "profile": profile,
                "seam": seam, **report}

    def write_split_piece(self, connection, base, piece, x, left_id, right_id, seam_id):
        body = self._current_base(connection, base)
        if body["profile"] != PROFILE:
            raise ContractError("UNSUPPORTED_PROFILE", "A single vertical split requires a two-rectangle revision.",
                                profile=body["profile"])
        model = body["model"]
        pieces = {item["id"]: item for item in model["pieces"]}
        target = pieces.get(piece)
        if target is None:
            raise ContractError("REFERENCE_NOT_FOUND", "No matching piece exists in this model.", ref=piece)
        if not all(identifier(value) for value in (left_id, right_id, seam_id)):
            raise ContractError("INVALID_REQUEST", "Supply valid new IDs for both children and the shared seam.")
        if left_id == right_id or left_id in pieces or right_id in pieces or seam_id == model["shared_seams"][0]["id"]:
            raise ContractError("EDIT_REJECTED", "Child IDs must be distinct and unused, and the new seam ID must be unused.")

        xs = [point[0] for point in target["outer"]]
        minimum, maximum = min(xs), max(xs)
        if not minimum < x < maximum:
            raise ContractError("EDIT_REJECTED", "Place the split strictly within the selected piece.",
                                piece=piece, exclusive_x_range_mm=[minimum, maximum])
        _, height = model["panel_size"]
        children = []
        for child_id, x0, x1 in ((left_id, minimum, x), (right_id, x, maximum)):
            children.append({**target, "id": child_id, "outer": [[x0, 0], [x1, 0], [x1, height], [x0, height]]})
        index = model["pieces"].index(target)
        model["pieces"][index:index + 1] = children
        original_seam = model["shared_seams"][0]
        # The original boundary stays in place; only its incident child changes.
        if original_seam["left_piece"] == piece:
            original_seam["left_piece"] = right_id
        else:
            original_seam["right_piece"] = left_id
        model["shared_seams"].append({"id": seam_id, "points_mm": [[x, 0], [x, height]],
                                       "left_piece": left_id, "right_piece": right_id})
        operation = {"command": "split-piece", "source_piece": piece, "child_pieces": [left_id, right_id],
                     "material_id": target["material_id"], "seam": seam_id, "x_mm": x}
        return self._candidate(connection, base, operation, model, [piece, left_id, right_id],
                               profile=SPLIT_PROFILE)

    def write_reassign_material(self, connection, base, piece, material):
        kind, source, _ = self.get(connection, base, "rev", "cand")
        revision = source["base_revision"] if kind == "cand" else base
        self._current_base(connection, revision)
        model = source["model"]  # get() decodes a private copy; the source record is immutable.
        target = next((item for item in model["pieces"] if item["id"] == piece), None)
        if target is None:
            raise ContractError("REFERENCE_NOT_FOUND", "No matching piece exists in this model.", ref=piece)
        known = self.material_ids(connection)
        if material not in known:
            raise ContractError("UNKNOWN_MATERIAL", "Choose an existing material ID.", material_id=material,
                                available_material_ids=known)
        previous = target["material_id"]
        if previous == material:
            raise ContractError("EDIT_REJECTED", "The piece already uses this material.", piece=piece, material_id=material)
        target["material_id"] = material
        operation = {"command": "reassign-material", "piece": piece,
                     "from_material": previous, "to_material": material}
        return self._candidate(connection, revision, operation, model, [piece],
                               profile=source["profile"], source_candidate=base if kind == "cand" else None)

    def write_validate(self, connection, candidate, material_max):
        _, body, _ = self.get(connection, candidate, "cand")
        report = geometry_report(body["model"], material_max, material_ids=self.material_ids(connection),
                                 profile=body["profile"])
        evidence = {"candidate": candidate, "base_revision": body["base_revision"],
                    "model_hash": body["model_hash"], **report}
        ref = self.put(connection, "val", evidence)
        return {"validation": ref, **evidence}

    def write_commit(self, connection, candidate, validation):
        _, body, _ = self.get(connection, candidate, "cand")
        _, evidence, _ = self.get(connection, validation, "val")
        expected = (candidate, digest(body["model"]), body["base_revision"], body["profile"])
        observed = (evidence["candidate"], evidence["model_hash"], evidence["base_revision"], evidence["profile"])
        if expected != observed:
            raise ContractError("VALIDATION_MISMATCH", "Validate this exact candidate before committing it.", candidate=candidate, validation=validation)
        if not evidence["valid"]:
            raise ContractError("VALIDATION_FAILED", "Commit requires a passing validation receipt.", validation=validation, violations=evidence["violations"])
        self._current_base(connection, body["base_revision"])
        model_hash = body["model_hash"]
        revision = self.put(connection, "rev", {"model": body["model"], "model_hash": model_hash, "profile": body["profile"],
                                                 "parent_revision": body["base_revision"], "candidate": candidate, "validation": validation})
        # Persist the catalog before advancing an Alpha 1 head that has no catalog.
        self.save_material_ids(connection, self.material_ids(connection))
        self.set_head(connection, revision)
        return {"revision": revision, "previous_revision": body["base_revision"], "model_hash": model_hash}

    def read_area(self, connection, ref):
        _, body, _ = self.get(connection, ref, "rev")
        report = geometry_report(body["model"], {}, material_ids=self.material_ids(connection), profile=body["profile"])
        return {"revision": ref, "model_hash": body["model_hash"], "units": "mm2", "current": self.head(connection) == ref,
                "material_areas_mm2": report["metrics"]["material_areas_mm2"],
                "piece_areas_mm2": report["metrics"]["piece_areas_mm2"]}

    def artifact_path(self, ref, format):
        return self.directory / "artifacts" / f"{ref}.{format}"

    def artifact_delivery(self, ref, info):
        path = self.artifact_path(ref, info["format"])
        unavailable = {"state": "unavailable", "path": str(path)}
        try:
            original = path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            return {"state": "missing", "path": str(path)}
        except OSError:
            return unavailable
        if not _is_regular_delivery_file(original):
            return unavailable

        # In POSIX, a replacement FIFO must not block open, and a replacement
        # symlink must not be followed. Also verify the opened descriptor.
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(path, flags)
            try:
                opened = os.fstat(descriptor)
                current = path.lstat()
                if not all(_is_regular_delivery_file(entry) and os.path.samestat(entry, opened)
                           for entry in (original, opened, current)):
                    return unavailable
                with os.fdopen(descriptor, "rb", closefd=False) as stream:
                    actual_sha256 = file_digest(stream, "sha256").hexdigest()
                current = path.lstat()
                if not _is_regular_delivery_file(current) or not os.path.samestat(current, opened):
                    return unavailable
            finally:
                os.close(descriptor)
        except OSError:
            return unavailable
        state = "ready" if actual_sha256 == info["sha256"] else "hash_mismatch"
        return {"state": state, "path": str(path), "sha256": actual_sha256}

    def _export_revision(self, connection, ref):
        _, body, _ = self.get(connection, ref, "rev")
        head = self.head(connection)
        if ref != head:
            raise ContractError("STALE_REVISION", "Request a new export from the current revision.", revision=ref, head=head)
        return body

    def _find_artifact(self, connection, revision, format, artifact_kind, **criteria):
        for artifact, raw in connection.execute("SELECT id, body FROM records WHERE kind = 'art'"):
            info = json.loads(raw)
            # Old design exports have no kind. Their records and receipts remain immutable.
            if (info["revision"] == revision and info["format"] == format
                    and info.get("artifact_kind", "design") == artifact_kind
                    and all(info.get(key) == value for key, value in criteria.items())):
                return {"artifact": artifact, **info, "path": str(self.artifact_path(artifact, format))}
        return None

    def _store_artifact(self, connection, info, payload):
        artifact = self.put(connection, "art", info, payload)
        return {"artifact": artifact, **info, "path": str(self.artifact_path(artifact, info["format"]))}

    def write_export(self, connection, ref, format):
        body = self._export_revision(connection, ref)
        existing = self._find_artifact(connection, ref, format, "design")
        if existing is not None:
            return existing
        with tempfile.TemporaryDirectory(dir=self.directory) as scratch:
            file = Path(scratch) / f"output.{format}"
            if format == "svg":
                io_probe.export_svg(body["model"], file)
                reread = verify_outputs.verify_svg(file, body["model"])
            else:
                io_probe.export_dxf(body["model"], file)
                reread = verify_outputs.verify_dxf(file, body["model"])
            if not reread["ok"]:
                raise ContractError("OUTPUT_VERIFICATION_FAILED", "Independent output reading detected a mismatch.", errors=reread["errors"])
            payload = file.read_bytes()
        info = {"revision": ref, "model_hash": body["model_hash"], "format": format, "units": "mm",
                "sha256": sha256(payload).hexdigest(), "verified": True}
        return self._store_artifact(connection, info, payload)

    def write_export_cut_guide(self, connection, ref, gap_mm):
        body = self._export_revision(connection, ref)
        if body["profile"] != PROFILE:
            raise ContractError("UNSUPPORTED_PROFILE", "A cut guide requires the two-rectangle profile.",
                                profile=body["profile"])
        parameters = {"gap_mm": gap_mm}
        existing = self._find_artifact(connection, ref, "svg", "cut_guide",
                                       guide_profile=cut_guide.PROFILE, parameters=parameters)
        if existing is not None:
            return existing
        model = body["model"]
        size, pieces, deduction = cut_guide.plan(model, gap_mm)
        provenance = {
            "artifact_kind": "cut_guide", "guide_profile": cut_guide.PROFILE,
            "revision": ref, "model_hash": body["model_hash"], "units": "mm",
            "parameters": parameters, "deduction_per_piece_mm": deduction,
            "source_seam": model["shared_seams"][0],
            "piece_material_ids": {piece["id"]: piece["material_id"] for piece in model["pieces"]},
        }
        return self._save_cut_guide(connection, model, size, pieces, provenance, verify_outputs.verify_cut_guide_svg)

    def write_export_strip_cut_guide(self, connection, ref, gap_mm_by_seam):
        body = self._verified_revision(connection, ref, self._export_revision)
        if body["profile"] != SPLIT_PROFILE:
            raise ContractError("UNSUPPORTED_PROFILE", "A strip cut guide requires the committed three-strip profile.",
                                profile=body["profile"])
        parameters = {"gap_mm_by_seam": gap_mm_by_seam}
        existing = self._find_artifact(connection, ref, "svg", "cut_guide",
                                       guide_profile=cut_guide.STRIP_PROFILE, parameters=parameters)
        if existing is not None:
            return existing
        model = body["model"]
        require_profile(model, SPLIT_PROFILE)
        size, pieces, deductions = cut_guide.plan_strips(model, gap_mm_by_seam)
        provenance = {
            "artifact_kind": "cut_guide", "guide_profile": cut_guide.STRIP_PROFILE,
            "revision": ref, "model_hash": body["model_hash"], "units": "mm",
            "parameters": parameters, "deduction_per_side_mm_by_seam": deductions,
            "source_seams": model["shared_seams"],
            "piece_material_ids": {piece["id"]: piece["material_id"] for piece in model["pieces"]},
        }
        return self._save_cut_guide(connection, model, size, pieces, provenance,
                                    verify_outputs.verify_strip_cut_guide_svg)

    def _save_cut_guide(self, connection, model, size, pieces, provenance, verify):
        with tempfile.TemporaryDirectory(dir=self.directory) as scratch:
            file = Path(scratch) / "cut-guide.svg"
            io_probe.export_cut_guide_svg(size, pieces, provenance, file)
            reread = verify(
                file, model, revision=provenance["revision"], model_hash=provenance["model_hash"],
                profile=provenance["guide_profile"], **provenance["parameters"],
            )
            if not reread["ok"]:
                raise ContractError("OUTPUT_VERIFICATION_FAILED", "Independent cut-guide reading detected a mismatch.",
                                    errors=reread["errors"])
            payload = file.read_bytes()
        return self._store_artifact(connection, {
            **provenance, "format": "svg", "sha256": sha256(payload).hexdigest(),
            "verified": True, "verification": reread["metrics"],
        }, payload)

    def materialize(self, ref, info, payload):
        path = self.artifact_path(ref, info["format"])
        if self.artifact_delivery(ref, info)["state"] == "ready":
            return
        path.parent.mkdir(exist_ok=True)
        # SQLite holds the authoritative bytes before delivery. Replaying an
        # export can restore its file after an interrupted or lost response.
        with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
            pending = Path(scratch) / path.name
            pending.write_bytes(payload)
            os.replace(pending, path)
