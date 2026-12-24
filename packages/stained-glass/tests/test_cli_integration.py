"""Public CLI workflows with analytic expectations and independent output readers.

These tests use only the redistributable synthetic two-rectangle fixture. They
test state/geometry/serialization contracts, not the feasibility of glass cuts.
SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import copy
from contextlib import closing
import errno
from fractions import Fraction
import hashlib
import json
import math
import os
import shutil
import sqlite3
import stat
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject


PACKAGE = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
FIXTURE = PACKAGE / "examples" / "two-rectangles.json"
INSTALLED_ONLY = os.environ.get("ADP_STAINED_GLASS_TEST_INSTALLED") == "1"
sys.dont_write_bytecode = True
if not INSTALLED_ONLY:
    sys.path.insert(0, str(PACKAGE / "src"))

from adp_stained_glass.verify_outputs import verify_cut_guide_svg, verify_dxf, verify_svg
from adp_stained_glass import io_probe
from adp_stained_glass.store import Store

if INSTALLED_ONLY:
    reader_file = Path(sys.modules[verify_svg.__module__].__file__).resolve()
    if reader_file.is_relative_to(PACKAGE / "src"):
        raise RuntimeError("Installed-only test mode imported the source tree; clear the parent PYTHONPATH and use the wheel environment.")


class CLIWorkflowTests(unittest.TestCase):
    """Every CLI call is a separate process against a persistent local store."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="workflow-", dir=TESTS)
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.store = self.directory / "store"
        self.sequence = 0
        self.original = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def operation(self, name):
        self.sequence += 1
        return f"{name}-{self.sequence}"

    def cli(self, *args, error=None, store=None):
        environment = os.environ.copy()
        if INSTALLED_ONLY:
            environment.pop("PYTHONPATH", None)
        else:
            environment["PYTHONPATH"] = os.pathsep.join(
                [str(PACKAGE / "src"), str(PACKAGE), environment.get("PYTHONPATH", "")]
            )
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        completed = subprocess.run(
            [sys.executable, "-m", "adp_stained_glass.cli", "--store", str(store or self.store), *map(str, args)],
            cwd=PACKAGE,
            env=environment,
            encoding="utf-8",
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(completed.stderr, "", f"CLI emitted non-JSON stderr for {args}: {completed.stderr}")
        try:
            response = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"CLI response is not one JSON document for {args}: {completed.stdout!r}; {exc}")
        if error is None:
            self.assertEqual(completed.returncode, 0, response)
            self.assertIs(response.get("ok"), True, response)
            self.assertIsInstance(response.get("result"), dict, response)
        else:
            self.assertIs(response.get("ok"), False, response)
            self.assertEqual(response.get("error", {}).get("code"), error, response)
        return response

    def initialize(self, operation_id=None):
        return self.cli("init", "--model", FIXTURE, "--operation-id", operation_id or self.operation("init"))["result"]["revision"]

    def head(self):
        return self.cli("status")["result"]["head"]

    def scale(self, revision, factor, operation_id=None):
        return self.cli("scale", "--base", revision, "--factor", factor, "--operation-id", operation_id or self.operation("scale"))["result"]["candidate"]

    def move(self, revision, x, operation_id=None):
        return self.cli("move-seam", "--base", revision, "--seam", "seam-1", "--x", x, "--operation-id", operation_id or self.operation("move"))["result"]["candidate"]

    def seam_range(self, revision, caps, target=None, error=None, store=None):
        args = ["seam-range", "--base", revision, "--seam", "seam-1"]
        for material, cap in caps.items():
            args.extend(["--material-max", f"{material}={cap}"])
        if target is not None:
            args.extend(["--target-x", target])
        response = self.cli(*args, error=error, store=store)
        return response["error"] if error else response["result"]

    def validate(self, candidate, maximum=None, operation_id=None):
        args = ["validate", "--candidate", candidate, "--operation-id", operation_id or self.operation("validate")]
        if maximum is not None:
            limits = maximum if isinstance(maximum, dict) else {"amber": maximum}
            for material, area in sorted(limits.items()):
                args.extend(["--material-max", f"{material}={area}"])
        return self.cli(*args)["result"]

    def reassign(self, reference, piece="left", material="blue", operation_id=None, error=None):
        return self.cli("reassign-material", "--base", reference, "--piece", piece, "--material", material,
                        "--operation-id", operation_id or self.operation("reassign"), error=error)

    def commit(self, candidate, validation, operation_id=None, error=None):
        return self.cli("commit", "--candidate", candidate, "--validation", validation, "--operation-id", operation_id or self.operation("commit"), error=error)

    def checked_commit(self, candidate, maximum=None):
        validation = self.validate(candidate, maximum)
        self.assertIs(validation["valid"], True, validation)
        return self.commit(candidate, validation["validation"])["result"]["revision"]

    def expected(self, width=100, height=60, seam=60):
        """Analytic rectangles; never derive geometry truth from engine output."""
        model = copy.deepcopy(self.original)
        model["panel_size"] = [width, height]
        outlines = {
            "left": [[0, 0], [seam, 0], [seam, height], [0, height]],
            "right": [[seam, 0], [width, 0], [width, height], [seam, height]],
        }
        for piece in model["pieces"]:
            piece["outer"] = outlines[piece["id"]]
        for boundary in model["shared_seams"]:
            boundary["points_mm"] = [[seam, 0], [seam, height]]
        return model

    def assert_model(self, reference, expected):
        actual = self.cli("inspect", "--ref", reference)["result"]["model"]
        self.assertEqual(actual["units"], "mm")
        self.assertEqual(actual["panel_size"], expected["panel_size"])
        self.assertEqual({p["id"] for p in actual["pieces"]}, {"left", "right"})
        for piece in actual["pieces"]:
            target = next(p for p in expected["pieces"] if p["id"] == piece["id"])
            self.assertEqual(piece["material_id"], target["material_id"])
            self.assertEqual({tuple(p) for p in piece["outer"]}, {tuple(p) for p in target["outer"]})
        self.assertEqual(len(actual["shared_seams"]), 1)
        seam = actual["shared_seams"][0]
        target = expected["shared_seams"][0]
        self.assertEqual(seam["id"], "seam-1")
        self.assertEqual(seam["left_piece"], target["left_piece"])
        self.assertEqual(seam["right_piece"], target["right_piece"])
        self.assertEqual({tuple(p) for p in seam["points_mm"]}, {tuple(p) for p in target["points_mm"]})

    def assert_areas(self, revision, amber, blue, current=True):
        report = self.cli("area", "--ref", revision)["result"]
        self.assertEqual(set(report["material_areas_mm2"]), {"amber", "blue"})
        self.assertAlmostEqual(report["material_areas_mm2"]["amber"], amber, places=6)
        self.assertAlmostEqual(report["material_areas_mm2"]["blue"], blue, places=6)
        if not current:
            self.assertIs(report["current"], False)
        return report

    def assert_exports(self, revision, expected):
        artifacts = []
        for output_format, reader in (("svg", verify_svg), ("dxf", verify_dxf)):
            with self.subTest(format=output_format):
                response = self.cli("export", "--ref", revision, "--format", output_format, "--operation-id", self.operation(output_format))
                path = Path(response["result"]["path"])
                self.assertTrue(path.is_absolute(), response)
                self.assertTrue(path.is_file(), response)
                check = reader(path, expected)
                self.assertIs(check["ok"], True, check)
                self.assertEqual(check["metrics"]["contour_count"], len(expected["pieces"]))
                self.assertAlmostEqual(check["metrics"]["net_area_mm2"], expected["panel_size"][0] * expected["panel_size"][1], places=6)
                self.assertEqual(set(check["metrics"]["piece_areas_mm2"]), {piece["id"] for piece in expected["pieces"]})
                material_areas = {}
                for piece in expected["pieces"]:
                    xs, ys = zip(*piece["outer"])
                    area = (max(xs) - min(xs)) * (max(ys) - min(ys))
                    material = piece["material_id"]
                    material_areas[material] = material_areas.get(material, 0) + area
                self.assertEqual(check["metrics"]["material_areas_mm2"], material_areas)
                # Guard against treating an exporter's own metadata as geometry truth.
                wrong = copy.deepcopy(expected)
                wrong["pieces"][0]["outer"][1][0] += 1
                self.assertIs(reader(path, wrong)["ok"], False)
                artifacts.append(response["result"])
        return artifacts

    def test_capabilities_does_not_initialize_a_store(self):
        target = self.directory / "nonexistent" / "store"
        self.cli("capabilities", store=target)
        self.assertFalse(target.exists())
        self.assertFalse(target.parent.exists())

    def test_scale_validation_commit_report_and_both_exports(self):
        initial = self.initialize()
        candidate = self.scale(initial, 0.5)
        self.assertEqual(self.head(), initial, "Candidate creation must not advance HEAD")
        expected = self.expected(width=50, height=30, seam=30)
        self.assert_model(candidate, expected)
        committed = self.checked_commit(candidate)
        self.assertEqual(self.head(), committed)
        self.assert_model(committed, expected)
        self.assert_areas(committed, amber=900, blue=600)
        self.assert_exports(committed, expected)

    def test_dxf_units_require_one_explicit_millimeter_declaration(self):
        base = self.initialize()
        artifact = self.cli("export", "--ref", base, "--format", "dxf", "--operation-id", "unit-check")["result"]
        original = Path(artifact["path"])
        before = original.read_bytes()
        baseline = verify_dxf(original, self.original)
        self.assertTrue(baseline["ok"], baseline)
        self.assertEqual(baseline["metrics"]["insunits"], 4)
        lines = before.splitlines()
        declarations = [index for index in range(0, len(lines), 2)
                        if lines[index].strip() == b"9" and lines[index+1] == b"$INSUNITS"]
        self.assertEqual(len(declarations), 1)
        index = declarations[0]
        marker = lines[index:index+2]
        mm = marker + [b" 70", b"4"]
        inch = marker + [b" 70", b"1"]
        wrong_group = marker + [b"  1", b"4"]
        multiplicity = "expected exactly one DXF HEADER $INSUNITS declaration"
        wrong_integer = "DXF $INSUNITS value must be an integer"
        wrong_code = "DXF $INSUNITS must use group code 70"
        wrong_unit = "DXF $INSUNITS is not explicitly millimeters (4)"
        cases = {
            "missing": ([], multiplicity),
            "unitless": (marker + [b" 70", b"0"], wrong_unit),
            "inch": (inch, wrong_unit),
            "inch-then-mm": (inch + mm, multiplicity),
            "mm-then-inch": (mm + inch, multiplicity),
            "same-unit-twice": (mm + mm, multiplicity),
            "missing-value": (marker, wrong_code),
            "wrong-group": (wrong_group, wrong_code),
            "wrong-group-then-mm": (wrong_group + mm, multiplicity),
            "mm-then-wrong-group": (mm + wrong_group, multiplicity),
            "noninteger": (marker + [b" 70", b"4.0"], wrong_integer),
            "python-only-integer": (marker + [b" 70", b"0_4"], wrong_integer),
            "python-only-group-code": (marker + [b"7_0", b"4"], "ValueError: DXF group code must be an integer"),
        }
        for name, (replacement, message) in cases.items():
            with self.subTest(name=name):
                copy_path = self.directory / f"{name}.dxf"
                payload = b"\n".join(lines[:index] + replacement + lines[index+4:]) + b"\n"
                copy_path.write_bytes(payload)
                result = verify_dxf(copy_path, self.original)
                self.assertFalse(result["ok"], result)
                self.assertEqual(result["errors"], [message])
                if name != "python-only-group-code":
                    self.assertEqual(result["metrics"]["net_area_mm2"], baseline["metrics"]["net_area_mm2"])
                self.assertEqual(copy_path.read_bytes(), payload)
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(self.head(), base)

    def test_material_limit_failure_preserves_head_then_local_repair_succeeds(self):
        initial = self.initialize()
        initial_model = self.cli("inspect", "--ref", initial)["result"]["model"]
        rejected = self.move(initial, 80)
        validation = self.validate(rejected, maximum=4200)
        self.assertIs(validation["valid"], False)
        self.assertIn("MATERIAL_AREA_LIMIT", [item["code"] for item in validation["violations"]])
        failed_commit = self.commit(rejected, validation["validation"], operation_id="failed-commit", error="VALIDATION_FAILED")
        self.assertEqual(self.commit(rejected, validation["validation"], operation_id="failed-commit", error="VALIDATION_FAILED"), failed_commit)
        self.assertEqual(self.cli("status", "--operation-id", "failed-commit")["result"]["receipt"], failed_commit)
        self.assertEqual(self.head(), initial)
        self.assertEqual(self.cli("inspect", "--ref", initial)["result"]["model"], initial_model)
        self.assert_areas(initial, amber=3600, blue=2400)
        repaired = self.move(initial, 68)
        expected = self.expected(seam=68)
        self.assert_model(repaired, expected)
        committed = self.checked_commit(repaired, maximum=4200)
        self.assert_areas(committed, amber=4080, blue=1920)
        self.assert_exports(committed, expected)

    def test_validation_is_bound_to_the_candidate(self):
        initial = self.initialize()
        first = self.move(initial, 68)
        second = self.move(initial, 70)
        validation = self.validate(first, maximum=4200)
        self.assertIs(validation["valid"], True)
        self.commit(second, validation["validation"], error="VALIDATION_MISMATCH")
        self.assertEqual(self.head(), initial)
        committed = self.checked_commit(second, maximum=4200)
        self.assert_areas(committed, amber=4200, blue=1800)

    def test_stale_parent_cannot_commit_or_create_new_export_but_history_remains(self):
        initial = self.initialize()
        export_args = ("export", "--ref", initial, "--format", "svg", "--operation-id", "original-svg")
        old_export = self.cli(*export_args)
        old_bytes = Path(old_export["result"]["path"]).read_bytes()
        first = self.move(initial, 68)
        second = self.move(initial, 70)
        first_validation = self.validate(first)
        second_validation = self.validate(second)
        committed = self.commit(first, first_validation["validation"])["result"]["revision"]
        self.commit(second, second_validation["validation"], error="STALE_BASE")
        self.cli("scale", "--base", initial, "--factor", 0.5, "--operation-id", "stale-scale", error="STALE_BASE")
        self.cli("export", "--ref", initial, "--format", "dxf", "--operation-id", "stale-export", error="STALE_REVISION")
        self.assertEqual(self.head(), committed)
        self.assert_areas(initial, amber=3600, blue=2400, current=False)
        self.assertEqual(self.cli(*export_args), old_export, "A historical export replay retrieves its original receipt")
        self.assertEqual(Path(old_export["result"]["path"]).read_bytes(), old_bytes)
        artifacts = self.cli("status")["result"]["artifacts"]
        self.assertTrue(any(a["revision"] == initial and a["current"] is False for a in artifacts), artifacts)
        self.assert_areas(committed, amber=4080, blue=1920)

    def test_operation_replay_receipts_and_payload_conflicts(self):
        init_args = ("init", "--model", FIXTURE, "--operation-id", "init-retry")
        initialized = self.cli(*init_args)
        self.assertEqual(self.cli(*init_args), initialized)
        initial = initialized["result"]["revision"]
        scale_args = ("scale", "--base", initial, "--factor", 0.5, "--operation-id", "scale-retry")
        scaled = self.cli(*scale_args)
        self.assertEqual(self.cli(*scale_args), scaled)
        self.cli("scale", "--base", initial, "--factor", 0.25, "--operation-id", "scale-retry", error="OPERATION_ID_CONFLICT")
        candidate = scaled["result"]["candidate"]
        validate_args = ("validate", "--candidate", candidate, "--material-max", "amber=1000", "--operation-id", "validate-retry")
        validated = self.cli(*validate_args)
        self.assertEqual(self.cli(*validate_args), validated)
        self.cli("validate", "--candidate", candidate, "--material-max", "amber=800", "--operation-id", "validate-retry", error="OPERATION_ID_CONFLICT")
        commit_args = ("commit", "--candidate", candidate, "--validation", validated["result"]["validation"], "--operation-id", "commit-retry")
        committed = self.cli(*commit_args)
        self.assertEqual(self.cli(*commit_args), committed)
        revision = committed["result"]["revision"]
        export_args = ("export", "--ref", revision, "--format", "svg", "--operation-id", "export-retry")
        exported = self.cli(*export_args)
        before = Path(exported["result"]["path"]).read_bytes()
        artifact_count = len(self.cli("status")["result"]["artifacts"])
        self.assertEqual(self.cli(*export_args), exported)
        self.assertEqual(len(self.cli("status")["result"]["artifacts"]), artifact_count)
        self.assertEqual(Path(exported["result"]["path"]).read_bytes(), before)
        # The committed store owns the output bytes; a retry repairs an interrupted
        # delivery without introducing a new artifact or changing the receipt.
        Path(exported["result"]["path"]).write_bytes(b"interrupted output delivery")
        self.assertEqual(self.cli(*export_args), exported)
        self.assertEqual(Path(exported["result"]["path"]).read_bytes(), before)
        self.assertEqual(len(self.cli("status")["result"]["artifacts"]), artifact_count)
        self.cli("export", "--ref", revision, "--format", "dxf", "--operation-id", "export-retry", error="OPERATION_ID_CONFLICT")
        for operation, receipt in (("init-retry", initialized), ("scale-retry", scaled), ("validate-retry", validated), ("commit-retry", committed), ("export-retry", exported)):
            self.assertEqual(self.cli("status", "--operation-id", operation)["result"]["receipt"], receipt)
        # Replay must precede stale-base checks even after later revisions exist.
        later_candidate = self.move(revision, 34)
        later_validation = self.validate(later_candidate)
        self.commit(later_candidate, later_validation["validation"], operation_id="commit-retry", error="OPERATION_ID_CONFLICT")
        self.assertEqual(self.head(), revision)
        later = self.commit(later_candidate, later_validation["validation"])["result"]["revision"]
        self.assertEqual(self.cli(*commit_args), committed)
        self.assertEqual(self.cli(*scale_args), scaled)
        self.assertEqual(self.cli(*export_args), exported)
        self.assertEqual(self.head(), later)

    def test_export_delivery_failure_status_and_replay_preserve_committed_state(self):
        initial = self.initialize()
        readers = {"svg": verify_svg, "dxf": verify_dxf}
        requests = {
            fmt: ("export", "--ref", initial, "--format", fmt, "--operation-id", f"delivery-recovery-{fmt}")
            for fmt in readers
        }
        database = (self.store / "state.sqlite3").as_uri() + "?mode=ro"

        def stored_state():
            with closing(sqlite3.connect(database, uri=True)) as connection:
                return {
                    "head": connection.execute("SELECT value FROM meta WHERE key='head'").fetchone()[0],
                    "receipts": connection.execute("SELECT * FROM receipts ORDER BY operation_id").fetchall(),
                    "records": connection.execute("SELECT * FROM records ORDER BY id").fetchall(),
                }

        # Let each export store its bytes, then fail file delivery at the same blocker.
        blocker = self.store / "artifacts"
        blocker_bytes = b"deliberately block the artifact directory"
        blocker.write_bytes(blocker_bytes)
        failures = {fmt: self.cli(*args, error="LOCAL_IO_ERROR")["error"]["details"] for fmt, args in requests.items()}
        pending = stored_state()
        self.assertEqual(pending["head"], initial)
        payloads = {ref: payload for ref, kind, _, payload in pending["records"] if kind == "art"}
        self.assertEqual(len(payloads), 2)
        receipts = {}
        for fmt, details in failures.items():
            operation = requests[fmt][-1]
            self.assertEqual(details["operation_id"], operation)
            self.assertIs(details["receipt_saved"], True)
            self.assertIs(details["retryable"], True)
            status = self.cli("status", "--operation-id", operation)["result"]
            receipt = status["receipt"]
            receipts[fmt] = receipt
            self.assertIs(receipt["ok"], True, "The durable receipt exists before the file")
            self.assertEqual(receipt["result"]["artifact"], details["artifact"])
            self.assertIn(status["delivery"]["state"], ("missing", "unavailable"))
            self.assertEqual(status["delivery"], details["delivery"])
            self.assertEqual(status["head"], initial)
        self.assertEqual(blocker.read_bytes(), blocker_bytes)
        self.assertEqual(stored_state(), pending, "Reading status must preserve the stored state")

        blocker.unlink()
        listing = self.cli("status")["result"]
        self.assertEqual(listing["head"], initial)
        self.assertEqual({item["artifact"] for item in listing["artifacts"]}, set(payloads))
        self.assertTrue(all(item["current"] and item["delivery"]["state"] == "missing" for item in listing["artifacts"]))
        self.assertFalse(blocker.exists(), "Status must not deliver files after the path becomes available")
        self.assertEqual(stored_state(), pending)

        for fmt, args in requests.items():
            receipt = receipts[fmt]
            self.assertEqual(self.cli(*args), receipt)
            artifact = receipt["result"]
            path = Path(artifact["path"])
            self.assertEqual(path.read_bytes(), payloads[artifact["artifact"]])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), artifact["sha256"])
            check = readers[fmt](path, self.original)
            self.assertIs(check["ok"], True, check)
            ready = self.cli("status", "--operation-id", args[-1])["result"]
            self.assertEqual(ready["receipt"], receipt)
            self.assertEqual(ready["delivery"]["state"], "ready")
        self.assertEqual(stored_state(), pending, "Delivery must not duplicate receipts, revisions, or artifacts")

        # Check that the same recovery stays valid for historical exports.
        later = self.checked_commit(self.move(initial, 68))
        historical = stored_state()
        self.assertEqual(historical["head"], later)
        for fmt, args in requests.items():
            receipt = receipts[fmt]
            artifact = receipt["result"]
            path = Path(artifact["path"])
            tampered = b"deliberately tampered delivered file"
            path.write_bytes(tampered)
            damaged = self.cli("inspect", "--ref", artifact["artifact"])["result"]
            self.assertIs(damaged["current"], False)
            self.assertEqual(damaged["delivery"]["state"], "hash_mismatch")
            self.assertEqual(path.read_bytes(), tampered, "Inspection must not repair altered bytes")
            self.assertEqual(self.cli(*args), receipt)
            self.assertEqual(path.read_bytes(), payloads[artifact["artifact"]])
        listing = self.cli("status")["result"]
        self.assertEqual(listing["head"], later)
        self.assertEqual(len(listing["artifacts"]), 2)
        self.assertTrue(all(not item["current"] and item["delivery"]["state"] == "ready" for item in listing["artifacts"]))
        self.assertEqual(stored_state(), historical)

    def test_delivery_observation_rejects_nonregular_paths_without_opening_or_mutation(self):
        initial = self.initialize()
        operation = "nonregular-delivery-svg"
        receipt = self.cli("export", "--ref", initial, "--format", "svg", "--operation-id", operation)
        info = receipt["result"]
        artifact = info["artifact"]
        path = Path(info["path"])
        original_bytes = path.read_bytes()
        database = self.store / "state.sqlite3"
        original_database = database.read_bytes()
        reader = Store(self.store)

        for kind in ("directory", "fifo", "symlink_to_fifo"):
            with self.subTest(blocker=kind):
                if kind != "directory" and not hasattr(os, "mkfifo"):
                    self.skipTest("POSIX FIFO creation is unavailable on this platform")
                target = self.directory / "delivery-target.fifo"
                path.unlink()
                try:
                    if kind == "directory":
                        path.mkdir()
                        (path / "keep.txt").write_bytes(b"directory must remain unchanged")
                    elif kind == "fifo":
                        os.mkfifo(path)
                    else:
                        os.mkfifo(target)
                        path.symlink_to(target)
                    before = path.lstat()
                    if kind == "directory":
                        self.assertTrue(stat.S_ISDIR(before.st_mode))
                    elif kind == "fifo":
                        self.assertTrue(stat.S_ISFIFO(before.st_mode))
                    else:
                        self.assertTrue(stat.S_ISLNK(before.st_mode))
                        self.assertTrue(stat.S_ISFIFO(target.lstat().st_mode))

                    # The CLI helper has a 30-second subprocess timeout: the old
                    # FIFO read must fail the test rather than hang the suite.
                    status = self.cli("status", "--operation-id", operation)["result"]
                    listing = self.cli("status")["result"]
                    inspected = self.cli("inspect", "--ref", artifact)["result"]
                    self.assertEqual(status["receipt"], receipt)
                    self.assertEqual(len(listing["artifacts"]), 1)
                    listed = listing["artifacts"][0]
                    self.assertEqual(listed["artifact"], artifact)
                    self.assertIs(listed["current"], True)
                    self.assertIs(inspected["current"], True)
                    for observed in (status, listing, inspected):
                        self.assertEqual(observed["head"], initial)
                    for observed in (status, listed, inspected):
                        self.assertEqual(observed["delivery"]["state"], "unavailable")

                    # Unavailable alone is insufficient: opening a directory
                    # could merely fail, while opening a FIFO could block.
                    with patch.object(Path, "open", side_effect=AssertionError("nonregular path was opened")), \
                            patch("adp_stained_glass.store.os.open", side_effect=AssertionError("nonregular descriptor was opened")):
                        self.assertEqual(reader.artifact_delivery(artifact, info)["state"], "unavailable")
                    after = path.lstat()
                    self.assertEqual((after.st_mode, after.st_dev, after.st_ino),
                                     (before.st_mode, before.st_dev, before.st_ino))
                    if kind == "directory":
                        self.assertEqual([entry.name for entry in path.iterdir()], ["keep.txt"])
                        self.assertEqual((path / "keep.txt").read_bytes(), b"directory must remain unchanged")
                    elif kind == "symlink_to_fifo":
                        self.assertEqual(path.readlink(), target)
                        self.assertTrue(stat.S_ISFIFO(target.lstat().st_mode))
                    self.assertEqual(database.read_bytes(), original_database)
                finally:
                    if path.is_dir() and not path.is_symlink():
                        (path / "keep.txt").unlink(missing_ok=True)
                        path.rmdir()
                    else:
                        path.unlink(missing_ok=True)
                    target.unlink(missing_ok=True)
                    path.write_bytes(original_bytes)

    def test_export_replay_replaces_matching_leaf_symlink_without_touching_target_or_state(self):
        initial = self.initialize()
        database = self.store / "state.sqlite3"
        for fmt, verifier in (("svg", verify_svg), ("dxf", verify_dxf)):
            with self.subTest(format=fmt):
                operation = f"matching-leaf-symlink-{fmt}"
                args = ("export", "--ref", initial, "--format", fmt, "--operation-id", operation)
                receipt = self.cli(*args)
                info = receipt["result"]
                path = Path(info["path"])
                payload = path.read_bytes()
                original_database = database.read_bytes()
                verified_before = verifier(path, self.expected())
                self.assertIs(verified_before["ok"], True)
                target = self.directory / f"original-{fmt}-target"
                target.write_bytes(payload)
                target_before = target.stat()
                path.unlink()
                try:
                    try:
                        os.symlink(target, path)
                    except NotImplementedError as exc:
                        if os.name == "nt":
                            self.skipTest(f"Windows cannot create symbolic links: {exc}")
                        raise
                    except OSError as exc:
                        unavailable = (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP)
                        if os.name == "nt" and (getattr(exc, "winerror", None) == 1314 or exc.errno in unavailable):
                            self.skipTest(f"Symbolic-link creation lacks permission or OS support: {exc}")
                        raise
                    self.assertTrue(stat.S_ISLNK(path.lstat().st_mode))
                    self.assertTrue(path.samefile(target))
                    observed = self.cli("status", "--operation-id", operation)["result"]
                    inspected = self.cli("inspect", "--ref", info["artifact"])["result"]
                    self.assertEqual(observed["receipt"], receipt)
                    for result in (observed, inspected):
                        self.assertEqual(result["delivery"]["state"], "unavailable")
                        self.assertEqual(result["head"], initial)
                    self.assertTrue(path.is_symlink(), "Read-only observation must retain the link")
                    self.assertEqual(target.read_bytes(), payload)
                    self.assertEqual(database.read_bytes(), original_database)

                    # Equal target bytes must not trigger the regular-file shortcut.
                    self.assertEqual(self.cli(*args), receipt)
                    self.assertFalse(path.is_symlink())
                    self.assertTrue(stat.S_ISREG(path.lstat().st_mode))
                    self.assertEqual(path.read_bytes(), payload)
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), info["sha256"])
                    self.assertEqual(verifier(path, self.expected()), verified_before)
                    self.assertEqual(target.read_bytes(), payload)
                    target_after = target.stat()
                    self.assertEqual((target_after.st_dev, target_after.st_ino, target_after.st_mtime_ns),
                                     (target_before.st_dev, target_before.st_ino, target_before.st_mtime_ns))
                    ready = self.cli("status", "--operation-id", operation)["result"]
                    self.assertEqual(ready["receipt"], receipt)
                    self.assertEqual(ready["delivery"]["state"], "ready")
                    self.assertEqual(ready["head"], initial)
                    self.assertEqual(database.read_bytes(), original_database)
                finally:
                    if path.is_symlink():
                        path.unlink()
                    if not path.exists():
                        path.write_bytes(payload)

    def test_delivery_observation_rejects_replacement_between_check_and_open(self):
        initial = self.initialize()
        operation = "delivery-replacement-svg"
        receipt = self.cli("export", "--ref", initial, "--format", "svg", "--operation-id", operation)
        path = Path(receipt["result"]["path"])
        original_bytes = path.read_bytes()
        database = self.store / "state.sqlite3"
        original_database = database.read_bytes()
        reader = Store(self.store)
        actual_open = os.open

        for kind in ("regular", "fifo"):
            with self.subTest(replacement=kind):
                if kind == "fifo" and not hasattr(os, "mkfifo"):
                    self.skipTest("POSIX FIFO creation is unavailable on this platform")
                alternate = self.directory / "delivery-replacement"
                if kind == "fifo":
                    os.mkfifo(alternate)
                else:
                    alternate.write_bytes(b"regular file substituted during observation")

                def replace_before_open(name, flags):
                    self.assertEqual(Path(name), path)
                    if kind == "fifo":
                        self.assertTrue(flags & os.O_NONBLOCK, "Opening the replacement FIFO must not block")
                        self.assertTrue(flags & os.O_NOFOLLOW, "Do not follow a replacement symlink")
                    alternate.replace(path)
                    return actual_open(name, flags)

                try:
                    with patch("adp_stained_glass.store.os.open", side_effect=replace_before_open), \
                            patch("adp_stained_glass.store.file_digest", side_effect=AssertionError("hashed the replacement")):
                        status = reader.read("status", operation_id=operation)
                    self.assertEqual(status["delivery"]["state"], "unavailable")
                    self.assertEqual(status["head"], initial)
                    self.assertEqual(status["receipt"], receipt)
                    self.assertEqual(database.read_bytes(), original_database)
                    if kind == "fifo":
                        self.assertTrue(stat.S_ISFIFO(path.lstat().st_mode))
                    else:
                        self.assertEqual(path.read_bytes(), b"regular file substituted during observation")
                finally:
                    alternate.unlink(missing_ok=True)
                    path.unlink()
                    path.write_bytes(original_bytes)

    def test_delivery_observation_runs_after_the_database_transaction(self):
        initial = self.initialize()
        operation = "delivery-lock-probe-svg"
        receipt = self.cli("export", "--ref", initial, "--format", "svg", "--operation-id", operation)
        artifact = receipt["result"]["artifact"]
        database = self.store / "state.sqlite3"
        original_database = database.read_bytes()
        reader = Store(self.store)
        observations = []

        def lock_probe(ref, info):
            # A separate connection cannot get this lock if observation still
            # happens inside Store.read's BEGIN IMMEDIATE transaction.
            with closing(sqlite3.connect(database, timeout=0)) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.rollback()
            observations.append(ref)
            return {"state": "ready", "path": str(reader.artifact_path(ref, info["format"]))}

        with patch.object(reader, "artifact_delivery", side_effect=lock_probe):
            status = reader.read("status", operation_id=operation)
            listing = reader.read("status", operation_id=None)
            inspected = reader.read("inspect", ref=artifact)
        self.assertEqual(observations, [artifact, artifact, artifact])
        self.assertEqual(status["receipt"], receipt)
        self.assertEqual(len(listing["artifacts"]), 1)
        for observed in (status, listing, inspected):
            self.assertEqual(observed["head"], initial)
        for observed in (status, listing["artifacts"][0], inspected):
            self.assertEqual(observed["delivery"]["state"], "ready")
        self.assertEqual(database.read_bytes(), original_database)

    def test_scale_then_move_uses_scaled_coordinates_and_recomputes_outputs(self):
        initial = self.initialize()
        scaled_revision = self.checked_commit(self.scale(initial, 0.5))
        self.assert_model(scaled_revision, self.expected(width=50, height=30, seam=30))
        self.assert_areas(scaled_revision, amber=900, blue=600)
        old_artifacts = self.assert_exports(scaled_revision, self.expected(width=50, height=30, seam=30))
        changed = self.move(scaled_revision, 34)
        expected = self.expected(width=50, height=30, seam=34)
        self.assert_model(changed, expected)
        moved_revision = self.checked_commit(changed, maximum=1100)
        self.assert_areas(moved_revision, amber=1020, blue=480)
        self.assert_exports(moved_revision, expected)
        statuses = self.cli("status")["result"]["artifacts"]
        self.assertEqual(sum(a["revision"] == scaled_revision and a["current"] is False for a in statuses), 2)
        self.assertEqual(sum(a["revision"] == moved_revision and a["current"] is True for a in statuses), 2)
        self.assertTrue(all(Path(a["path"]).is_file() for a in old_artifacts))

    def test_move_then_scale_scales_the_shared_boundary_and_material_areas(self):
        initial = self.initialize()
        moved_revision = self.checked_commit(self.move(initial, 68), maximum=4200)
        scaled_revision = self.checked_commit(self.scale(moved_revision, 0.5))
        expected = self.expected(width=50, height=30, seam=34)
        self.assert_model(scaled_revision, expected)
        self.assert_areas(scaled_revision, amber=1020, blue=480)
        self.assert_exports(scaled_revision, expected)

    def test_unsupported_units_and_holes_do_not_create_a_committed_model(self):
        wrong_units = copy.deepcopy(self.original)
        wrong_units["units"] = "in"
        hole = copy.deepcopy(self.original)
        hole["pieces"][0]["holes"] = [[[10, 10], [20, 10], [20, 20], [10, 20]]]
        for name, model in (("inches", wrong_units), ("hole", hole)):
            with self.subTest(profile=name):
                source = self.directory / f"unsupported-{name}.json"
                source.write_text(json.dumps(model), encoding="utf-8")
                target = self.directory / f"store-{name}"
                self.cli("init", "--model", source, "--operation-id", f"unsupported-{name}", error="UNSUPPORTED_PROFILE", store=target)
                self.assertIsNone(self.cli("status", store=target)["result"]["head"])

    def test_large_nondecimal_scale_exports_without_precision_loss(self):
        for index, factor in enumerate((1234.5678901234567, 8694.867830929088, 6444.006338227419)):
            with self.subTest(factor=factor):
                self.store = self.directory / f"large-scale-{index}"
                initial = self.initialize()
                revision = self.checked_commit(self.scale(initial, factor))
                expected = self.expected(width=100 * factor, height=60 * factor, seam=60 * factor)
                exported = self.cli("export", "--ref", revision, "--format", "svg", "--operation-id", self.operation("precise-svg"))
                check = verify_svg(exported["result"]["path"], expected)
                self.assertIs(check["ok"], True, check)
                # Analytic rectangle area, with a few floating-point ULPs allowed
                # for arithmetic only; the independent reader checks coordinates.
                for piece, area in (("left", (60 * factor) * (60 * factor)), ("right", (100 * factor - 60 * factor) * (60 * factor))):
                    self.assertAlmostEqual(check["metrics"]["piece_areas_mm2"][piece], area, delta=4 * math.ulp(area))

    def test_close_but_distinct_vertices_keep_the_narrow_piece_area(self):
        expected = self.expected(seam=5e-7)
        expected["pieces"][0]["outer"] = [[5e-7, 0], [5e-7, 60], [0, 60], [0, 0]]
        source = self.directory / "narrow-piece.json"
        source.write_text(json.dumps(expected), encoding="utf-8")
        revision = self.cli("init", "--model", source, "--operation-id", "narrow-init")["result"]["revision"]
        for output_format, reader in (("svg", verify_svg), ("dxf", verify_dxf)):
            with self.subTest(format=output_format):
                exported = self.cli("export", "--ref", revision, "--format", output_format, "--operation-id", f"narrow-{output_format}")
                check = reader(exported["result"]["path"], expected)
                self.assertIs(check["ok"], True, check)
                self.assertAlmostEqual(check["metrics"]["piece_areas_mm2"]["left"], 3e-5, delta=1e-14)

    def test_reassign_material_only_preserves_geometry_and_refreshes_exports(self):
        initial = self.initialize()
        original = self.cli("inspect", "--ref", initial)["result"]["model"]
        old_artifacts = self.assert_exports(initial, self.expected())
        response = self.reassign(initial)["result"]
        self.assertEqual(response["base_revision"], initial)
        self.assertIsNone(response["source_candidate"])
        self.assertEqual(response["changed_pieces"], ["left"])
        self.assertEqual(response["operation"], {"command": "reassign-material", "piece": "left", "from_material": "amber", "to_material": "blue"})
        expected = copy.deepcopy(original)
        next(piece for piece in expected["pieces"] if piece["id"] == "left")["material_id"] = "blue"
        inspected = self.cli("inspect", "--ref", response["candidate"])["result"]
        self.assertEqual(inspected["model"], expected, "Only the selected material label may change")
        self.assertEqual(inspected["model_hash"], response["model_hash"])
        self.assertEqual(set(inspected["objects"]["material_ids"]), {"amber", "blue"})
        self.assertEqual(self.head(), initial)
        revision = self.checked_commit(response["candidate"], maximum={"amber": 4200, "blue": 6000})
        report = self.assert_areas(revision, amber=0, blue=6000)
        self.assertEqual(report["piece_areas_mm2"], {"left": 3600, "right": 2400})
        self.assertEqual(self.cli("inspect", "--ref", initial)["result"]["model"], original)
        new_artifacts = self.assert_exports(revision, expected)
        statuses = {a["artifact"]: a for a in self.cli("status")["result"]["artifacts"]}
        self.assertTrue(all(statuses[a["artifact"]]["current"] is False for a in old_artifacts))
        self.assertTrue(all(statuses[a["artifact"]]["current"] is True for a in new_artifacts))
        for artifact in new_artifacts:
            with self.subTest(format=artifact["format"]):
                # Deliberately relabel the serialized output: the independent
                # aggregator must report actual labels, not expected-model labels.
                path = Path(artifact["path"])
                altered = self.directory / f"relabeled.{artifact['format']}"
                text = path.read_text(encoding="utf-8")
                self.assertIn("blue", text)
                altered.write_text(text.replace("blue", "amber"), encoding="utf-8")
                reader = verify_svg if artifact["format"] == "svg" else verify_dxf
                check = reader(altered, expected)
                self.assertIs(check["ok"], False)
                self.assertEqual(check["metrics"]["material_areas_mm2"], {"amber": 6000})

    def test_reassign_failed_seam_candidate_satisfies_the_same_material_limits(self):
        initial = self.initialize()
        source = self.move(initial, 80)
        source_model = self.cli("inspect", "--ref", source)["result"]["model"]
        caps = {"amber": 4200, "blue": 6000}
        failed = self.validate(source, maximum=caps)
        self.assertIs(failed["valid"], False)
        self.assertIn("MATERIAL_AREA_LIMIT", [v["code"] for v in failed["violations"]])
        self.commit(source, failed["validation"], error="VALIDATION_FAILED")
        response = self.reassign(source)["result"]
        self.assertEqual(response["source_candidate"], source)
        self.assertEqual(response["base_revision"], initial)
        self.assertEqual(response["changed_pieces"], ["left"])
        expected = self.expected(seam=80)
        expected["pieces"][0]["material_id"] = "blue"
        self.assertEqual(self.cli("inspect", "--ref", response["candidate"])["result"]["model"], expected)
        self.assertEqual(self.cli("inspect", "--ref", source)["result"]["model"], source_model)
        self.assertEqual(self.head(), initial)
        # Evidence binding must be checked before the old evidence's failure flag.
        self.commit(response["candidate"], failed["validation"], error="VALIDATION_MISMATCH")
        passed = self.validate(response["candidate"], maximum=caps)
        self.assertIs(passed["valid"], True, passed)
        self.assertEqual(passed["material_max_mm2"], caps)
        self.assertEqual(passed["metrics"]["material_areas_mm2"].get("amber", 0), 0)
        self.assertEqual(passed["metrics"]["material_areas_mm2"]["blue"], 6000)
        committed = self.commit(response["candidate"], passed["validation"], operation_id="composed-commit")
        self.assertEqual(committed["result"]["previous_revision"], initial)
        self.assertEqual(self.commit(response["candidate"], passed["validation"], operation_id="composed-commit"), committed)
        revision = committed["result"]["revision"]
        self.assertEqual(self.head(), revision)
        report = self.assert_areas(revision, amber=0, blue=6000)
        self.assertEqual(report["piece_areas_mm2"], {"left": 4800, "right": 1200})
        self.assertEqual(set(self.cli("inspect", "--ref", revision)["result"]["objects"]["material_ids"]), {"amber", "blue"})
        self.assert_exports(revision, expected)

    def test_reassign_rejections_replay_conflict_and_stale_sources_preserve_state(self):
        initial = self.initialize()
        for piece, material, error in (("missing-piece", "blue", "REFERENCE_NOT_FOUND"), ("left", "missing-material", "UNKNOWN_MATERIAL"), ("left", "amber", "EDIT_REJECTED")):
            with self.subTest(error=error):
                operation = self.operation("rejected-reassign")
                rejected = self.reassign(initial, piece, material, operation_id=operation, error=error)
                self.assertEqual(self.reassign(initial, piece, material, operation_id=operation, error=error), rejected)
                self.assertEqual(self.cli("status", "--operation-id", operation)["result"]["receipt"], rejected)
                self.assertEqual(self.head(), initial)
        source = self.move(initial, 80)
        response = self.reassign(source, operation_id="reassign-retry")
        self.assertEqual(self.reassign(source, operation_id="reassign-retry"), response)
        self.reassign(source, piece="right", material="amber", operation_id="reassign-retry", error="OPERATION_ID_CONFLICT")
        self.assertEqual(self.cli("status", "--operation-id", "reassign-retry")["result"]["receipt"], response)
        revision = self.checked_commit(response["result"]["candidate"], maximum={"amber": 4200, "blue": 6000})
        self.assertEqual(self.reassign(source, operation_id="reassign-retry"), response, "Receipt replay precedes stale-base rejection")
        self.reassign(source, operation_id="stale-candidate", error="STALE_BASE")
        self.reassign(initial, operation_id="stale-revision", error="STALE_BASE")
        self.assertEqual(self.head(), revision)
        # A material with zero assigned pieces remains a known reassignment target.
        restored = self.reassign(revision, material="amber")["result"]["candidate"]
        self.assert_model(restored, self.expected(seam=80))
        self.assertEqual(self.head(), revision)

    def test_seam_range_compares_keeping_materials_with_keeping_the_target_x(self):
        base = self.initialize()
        original = self.cli("inspect", "--ref", base)["result"]
        self.assertIn("seam-range", original["available_operations"])
        self.assertIn("seam-range", self.cli("capabilities")["result"]["commands"])
        original_output = self.cli("export", "--ref", base, "--format", "svg", "--operation-id", "original")
        path = Path(original_output["result"]["path"])
        original_bytes = path.read_bytes()
        db = self.store / "state.sqlite3"
        original_db = db.read_bytes()

        caps = {"amber": 4200, "blue": 6000}
        report = self.seam_range(base, caps, 80)
        self.assertEqual(report["base_revision"], base)
        self.assertEqual(report["model_hash"], original["model_hash"])
        self.assertEqual(report["seam"], "seam-1")
        self.assertEqual(report["current_x_mm"], 60)
        self.assertEqual(report["target_x_mm"], 80)
        self.assertEqual(report["material_max_mm2"], caps)
        self.assertEqual(report["piece_material_ids"], {"left": "amber", "right": "blue"})
        self.assertEqual(report["nominal_range_mm"], {
            "minimum": "0", "maximum": "70", "minimum_inclusive": False, "maximum_inclusive": True,
        })
        self.assertEqual(report["suggestion"], {
            "x_mm": 70, "material_areas_mm2": {"amber": 4200, "blue": 1800},
        })
        self.assertEqual(self.seam_range(base, dict(reversed(tuple(caps.items()))), 80), report)
        self.seam_range(base, {"unknown": 4200}, error="UNKNOWN_MATERIAL")
        self.seam_range(base, caps, "nan", error="INVALID_REQUEST")
        self.assertEqual(db.read_bytes(), original_db, "A range query must not record an edit or a receipt")

        bad = self.move(base, 80)
        failed = self.validate(bad, caps)
        self.assertIs(failed["valid"], False)
        changed = self.reassign(bad)["result"]
        self.assertEqual(changed["source_candidate"], bad)
        blue = self.validate(changed["candidate"], caps)
        self.assertIs(blue["valid"], True)
        self.assertEqual(blue["metrics"]["material_areas_mm2"], {"amber": 0, "blue": 6000})
        expected_blue = self.expected(seam=80)
        expected_blue["pieces"][0]["material_id"] = "blue"
        self.assert_model(changed["candidate"], expected_blue)
        outside = self.move(base, 71)
        check = self.validate(outside, caps)
        self.assertIs(check["valid"], False)
        self.assertEqual(check["violations"], [{
            "code": "MATERIAL_AREA_LIMIT", "material_id": "amber", "area_mm2": 4260, "maximum_mm2": 4200,
        }])
        self.commit(outside, check["validation"], error="VALIDATION_FAILED")
        self.assertEqual(self.head(), base)
        self.assert_model(base, self.original)
        self.assertEqual(path.read_bytes(), original_bytes)

        suggested = self.move(base, report["suggestion"]["x_mm"], operation_id="move-suggested")
        self.assertEqual(self.move(base, 70, operation_id="move-suggested"), suggested)
        committed = self.checked_commit(suggested, caps)
        self.assert_areas(committed, amber=4200, blue=1800)
        self.assert_exports(committed, self.expected(seam=70))
        self.seam_range(base, caps, 80, error="STALE_BASE")
        self.assertEqual(self.cli("status", "--operation-id", "original")["result"]["receipt"], original_output)
        self.assertEqual(path.read_bytes(), original_bytes)

    def test_move_and_range_keep_outer_edge_distinct_from_nearby_seam(self):
        original = self.expected(seam=5e-9)
        source = self.directory / "narrow-model.json"
        source.write_text(json.dumps(original), encoding="utf-8")
        base = self.cli("init", "--model", source, "--operation-id", "init")["result"]["revision"]
        database = self.store / "state.sqlite3"
        initial_bytes = database.read_bytes()
        caps = {"amber": 3000, "blue": 3000}
        report = self.seam_range(base, caps, 50)
        self.assertEqual(report["suggestion"], {
            "x_mm": 50, "material_areas_mm2": caps,
        })
        self.assertEqual(database.read_bytes(), initial_bytes)

        candidate = self.move(base, 50, operation_id="move-inward")
        self.assert_model(candidate, self.expected(seam=50))
        self.assertEqual(self.move(base, 50, operation_id="move-inward"), candidate)
        validation = self.validate(candidate, caps)
        self.assertTrue(validation["valid"])
        self.assertEqual(validation["metrics"]["material_areas_mm2"], caps)

        self.cli("move-seam", "--base", base, "--seam", "seam-1", "--x", 0,
                 "--operation-id", "move-outside", error="EDIT_REJECTED")
        self.assertEqual(self.head(), base)
        self.assert_model(base, original)

    def test_seam_range_handles_exact_fractional_bounds_and_non_actionable_ranges(self):
        base = self.initialize()
        singleton = self.seam_range(base, {"amber": 4200, "blue": 1800})
        self.assertEqual(singleton["nominal_range_mm"], {
            "minimum": "70", "maximum": "70", "minimum_inclusive": True, "maximum_inclusive": True,
        })
        self.assertEqual(singleton["suggestion"]["x_mm"], 70)
        empty = self.seam_range(base, {"amber": 4200, "blue": 1700})
        self.assertIsNone(empty["nominal_range_mm"])
        self.assertIsNone(empty["suggestion"])
        zero = self.seam_range(base, {"amber": 0})
        self.assertIsNone(zero["nominal_range_mm"], "A seam on the panel edge is outside the domain")
        too_narrow = self.seam_range(base, {"amber": 1e-8})
        self.assertEqual(too_narrow["nominal_range_mm"]["maximum"], "1/6000000000")
        self.assertIsNone(too_narrow["suggestion"], "The nominal range is too narrow for a valid move")

        caps = {"amber": 4250, "blue": 1780}
        fraction = self.seam_range(base, caps, 70)
        self.assertEqual(fraction["nominal_range_mm"], {
            "minimum": "211/3", "maximum": "425/6", "minimum_inclusive": True, "maximum_inclusive": True,
        })
        x = fraction["suggestion"]["x_mm"]
        self.assertLessEqual(Fraction(211, 3), Fraction(str(x)))
        self.assertLessEqual(Fraction(str(x)), Fraction(425, 6))
        proposed = self.move(base, x)
        self.assertIs(self.validate(proposed, caps)["valid"], True)

        shared = self.checked_commit(self.reassign(base)["result"]["candidate"])
        full = self.seam_range(shared, {"amber": 0, "blue": 6000}, 20)
        self.assertEqual(full["nominal_range_mm"], {
            "minimum": "0", "maximum": "100", "minimum_inclusive": False, "maximum_inclusive": False,
        })
        self.assertEqual(full["suggestion"], {"x_mm": 20, "material_areas_mm2": {"amber": 0, "blue": 6000}})
        short = self.seam_range(shared, {"blue": 5900})
        self.assertIsNone(short["nominal_range_mm"])
        self.assertIsNone(short["suggestion"])
        self.assertEqual(self.head(), shared)

    def test_seam_range_rejects_inconsistent_revision_without_mutating_the_store(self):
        base = self.initialize()
        caps = {"amber": 3800, "blue": 3300}
        normal = self.seam_range(base, caps, 55)
        self.assertEqual(normal["nominal_range_mm"], {
            "minimum": "45", "maximum": "190/3", "minimum_inclusive": True, "maximum_inclusive": True,
        })
        original_db = self.store / "state.sqlite3"
        original_bytes = original_db.read_bytes()
        with closing(sqlite3.connect(original_db)) as connection:
            body_text, = connection.execute("SELECT body FROM records WHERE id=?", (base,)).fetchone()
        body = json.loads(body_text)
        reassigned = copy.deepcopy(body)
        left, right = reassigned["model"]["pieces"]
        left["material_id"], right["material_id"] = right["material_id"], left["material_id"]
        changed_model = json.dumps(reassigned)
        model_bytes = json.dumps(reassigned["model"], ensure_ascii=True, sort_keys=True,
                                 separators=(",", ":")).encode("ascii")
        reassigned["model_hash"] = hashlib.sha256(model_bytes).hexdigest()

        cases = {
            "changed-model": changed_model,
            "changed-model-and-hash": json.dumps(reassigned),
            "changed-revision-metadata": json.dumps({**body, "parent_revision": base}),
            "missing-model": json.dumps({key: value for key, value in body.items() if key != "model"}),
            "malformed-json": "{",
        }
        for name, contents in cases.items():
            with self.subTest(damage=name):
                clone = self.directory / name
                clone.mkdir()
                db = clone / original_db.name
                shutil.copyfile(original_db, db)
                with closing(sqlite3.connect(db)) as connection, connection:
                    connection.execute("UPDATE records SET body=? WHERE id=?", (contents, base))
                damaged_bytes = db.read_bytes()
                error = self.seam_range(base, caps, 55, error="STORE_INTEGRITY_ERROR", store=clone)
                self.assertEqual(error["details"]["revision"], base)
                self.assertEqual(db.read_bytes(), damaged_bytes)
        self.assertEqual(original_db.read_bytes(), original_bytes)
        self.assertEqual(self.seam_range(base, caps, 55), normal)

    def cut_guide(self, revision, gap, operation_id=None, error=None):
        return self.cli("export-cut-guide", "--ref", revision, f"--gap-mm={gap}",
                        "--operation-id", operation_id or self.operation("guide"), error=error)

    def test_cut_guide_artifact_identity_and_independent_reread(self):
        revision = self.initialize()
        original_area = self.assert_areas(revision, amber=3600, blue=2400)
        zero = self.cut_guide(revision, "0")["result"]
        design = self.cli("export", "--ref", revision, "--format", "svg", "--operation-id", "design")["result"]
        guide = self.cut_guide(revision, "2")["result"]
        four = self.cut_guide(revision, "4")["result"]
        self.assertEqual(len({item["artifact"] for item in (zero, design, guide, four)}), 4)
        self.assertTrue(verify_svg(design["path"], self.original)["ok"])
        self.assertNotIn("artifact_kind", design)
        self.assertEqual(guide["artifact_kind"], "cut_guide")
        self.assertEqual(guide["revision"], revision)
        self.assertEqual(guide["source_seam"], self.original["shared_seams"][0])
        self.assertEqual(guide["piece_material_ids"], {"left": "amber", "right": "blue"})
        self.assertEqual(self.cut_guide(revision, "2.00")["result"], guide)
        self.assertEqual(self.cut_guide(revision, "-0.0")["result"], zero)

        ns = "{http://www.w3.org/2000/svg}"
        for receipt, gap, left, right, areas, net in (
            (zero, "0", 60, 60, {"left": 3600, "right": 2400}, 6000),
            (guide, "2", 59, 61, {"left": 3540, "right": 2340}, 5880),
            (four, "4", 58, 62, {"left": 3480, "right": 2280}, 5760),
        ):
            with self.subTest(gap=gap):
                svg = ET.parse(receipt["path"]).getroot()
                self.assertEqual((svg.get("width"), svg.get("height"), svg.get("viewBox")),
                                 ("100mm", "60mm", "0 0 100 60"))
                contours = {p.get("id"): p.get("d").split() for p in svg.findall(ns + "path")}
                self.assertEqual(contours, {
                    "left": ["M", "0,0", "L", f"{left},0", "L", f"{left},60", "L", "0,60", "Z"],
                    "right": ["M", f"{right},0", "L", "100,0", "L", "100,60", "L", f"{right},60", "Z"],
                })
                self.assertEqual(receipt["parameters"], {"gap_mm": gap})
                self.assertTrue(receipt["verified"])
                self.assertEqual(receipt["verification"]["piece_areas_mm2"], areas)
                self.assertEqual(receipt["verification"]["net_area_mm2"], net)
                self.assertEqual(receipt["sha256"], hashlib.sha256(Path(receipt["path"]).read_bytes()).hexdigest())

        # Keep the expected request external to the tested SVG, including when
        # coordinates and metadata agree with each other for a different gap.
        def reread(path):
            return verify_cut_guide_svg(path, self.original, revision=revision,
                                        model_hash=guide["model_hash"], profile=guide["guide_profile"], gap_mm="2")

        self.assertEqual(reread(guide["path"])["metrics"], guide["verification"])
        self.assertFalse(reread(four["path"])["ok"])
        altered = self.directory / "altered.svg"
        for original, replacement in (
            (revision, "rev_wrong"),
            ("59,0", "59.00000001,0"),
            ('viewBox="0 0 100 60"', 'viewBox="0/2 0 100 60"'),
            ('data-material-id="amber"', 'data-material-id="blue"'),
        ):
            with self.subTest(altered=original):
                svg_text = Path(guide["path"]).read_text(encoding="utf-8")
                self.assertIn(original, svg_text)
                altered.write_text(svg_text.replace(original, replacement, 1), encoding="utf-8")
                self.assertFalse(reread(altered)["ok"])
        self.assertEqual(self.assert_areas(revision, amber=3600, blue=2400), original_area)
        self.assertEqual(self.cli("inspect")["result"]["model"], self.original)

    def test_cut_guide_replay_restores_bytes_and_follows_committed_edits(self):
        revision = self.initialize()
        receipt = self.cut_guide(revision, "2", "guide-replay")
        artifact = receipt["result"]["artifact"]
        path = Path(receipt["result"]["path"])
        expected_bytes = path.read_bytes()
        self.assertIn("export-cut-guide", self.cli("inspect")["result"]["available_operations"])
        path.unlink()
        status = self.cli("status", "--operation-id", "guide-replay")["result"]
        self.assertEqual((status["receipt"], status["delivery"]["state"]), (receipt, "missing"))
        self.assertFalse(path.exists())
        self.assertEqual(self.cut_guide(revision, "20e-1", "guide-replay"), receipt)
        self.assertEqual(path.read_bytes(), expected_bytes)
        self.cut_guide(revision, "4", "guide-replay", error="OPERATION_ID_CONFLICT")
        self.cut_guide(revision, "2.000000000000000001", "guide-replay", error="OPERATION_ID_CONFLICT")

        scaled = self.checked_commit(self.scale(revision, 1.25))
        moved = self.move(scaled, 80)
        reassigned = self.reassign(moved)["result"]["candidate"]
        current = self.checked_commit(reassigned, maximum={"amber": 0, "blue": 9375})
        self.assertNotIn("export-cut-guide", self.cli("inspect", "--ref", revision)["result"]["available_operations"])
        path.write_bytes(b"damaged guide")
        inspect = self.cli("inspect", "--ref", artifact)["result"]
        self.assertFalse(inspect["current"])
        self.assertEqual(inspect["delivery"]["state"], "hash_mismatch")
        self.cut_guide(revision, "2", error="STALE_REVISION")
        self.cut_guide(current, "2", "guide-replay", error="OPERATION_ID_CONFLICT")
        self.assertEqual(self.cut_guide(revision, "2.0", "guide-replay"), receipt)
        self.assertEqual(path.read_bytes(), expected_bytes)
        status = self.cli("status", "--operation-id", "guide-replay")["result"]
        self.assertEqual((status["head"], status["receipt"], status["delivery"]["state"]), (current, receipt, "ready"))
        self.assertFalse(self.cli("inspect", "--ref", artifact)["result"]["current"])
        self.assertEqual(len(self.cli("status")["result"]["artifacts"]), 1)
        # The new guide uses the scaled panel, edited seam and committed material IDs.
        new_guide = self.cut_guide(current, "4")["result"]
        self.assertEqual(new_guide["revision"], current)
        self.assertEqual(new_guide["source_seam"]["points_mm"], [[80, 0], [80, 75]])
        self.assertEqual(new_guide["piece_material_ids"], {"left": "blue", "right": "blue"})
        self.assertEqual(new_guide["verification"]["piece_areas_mm2"], {"left": 5850, "right": 3225})
        self.assertEqual(new_guide["verification"]["material_areas_mm2"], {"blue": 9075})
        expected = self.expected(width=125, height=75, seam=80)
        expected["pieces"][0]["material_id"] = "blue"
        self.assertTrue(verify_cut_guide_svg(new_guide["path"], expected, revision=current,
                                            model_hash=new_guide["model_hash"], profile=new_guide["guide_profile"],
                                            gap_mm="4")["ok"])
        self.assert_areas(current, amber=0, blue=9375)

    def test_cut_guide_rejects_invalid_and_unresolvable_gaps(self):
        revision = self.initialize()
        for gap in ("-1", "-1e-999", "80", "81", "NaN", "Infinity", "-Infinity"):
            with self.subTest(invalid=gap):
                self.cut_guide(revision, gap, error="INVALID_CUT_GAP")
        for gap in ("1e-999", "1e-15"):
            with self.subTest(unresolvable=gap):
                self.cut_guide(revision, gap, error="CUT_GUIDE_PRECISION")
        self.assertEqual(self.cli("status")["result"]["artifacts"], [])
        self.assertEqual(self.head(), revision)

        # A resolvable gap below the old design-SVG absolute tolerance survives.
        small = self.cut_guide(revision, "1e-7")["result"]
        self.assertEqual(small["verification"]["strip_area_mm2"], 6e-6)
        svg = Path(small["path"]).read_text(encoding="utf-8")
        self.assertIn("59.99999995,0", svg)
        self.assertIn("60.00000005,0", svg)
        current = self.checked_commit(self.move(revision, 80))
        self.cut_guide(current, "39.99999999999999", error="CUT_GUIDE_PRECISION")
        self.assertEqual(self.head(), current)
        self.assertEqual(len(self.cli("status")["result"]["artifacts"]), 1)

    def test_cut_guide_saves_verified_bytes_before_delivery_and_rolls_back_mismatch(self):
        revision = self.initialize()
        write_svg = io_probe.export_cut_guide_svg

        def write_mismatching_svg(size, pieces, provenance, path):
            write_svg(size, pieces, provenance, path)
            text = path.read_text(encoding="utf-8")
            self.assertIn("59,0", text)
            path.write_text(text.replace("59,0", "58,0").replace("59,60", "58,60"), encoding="utf-8")

        # Inject a valid rectangle with the wrong gap on the producer side.
        # The independent reader and transaction are real.
        with patch.object(io_probe, "export_cut_guide_svg", side_effect=write_mismatching_svg):
            failure = Store(self.store).write("export_cut_guide", "bad-guide", ref=revision, gap_mm="2")
        self.assertFalse(failure["ok"])
        self.assertEqual(failure["error"]["code"], "OUTPUT_VERIFICATION_FAILED")
        self.assertIn("requested symmetric gap", str(failure["error"]["details"]["errors"]))
        self.assertEqual(self.cut_guide(revision, "2", "bad-guide", error="OUTPUT_VERIFICATION_FAILED"), failure)
        self.assertEqual(self.cli("status")["result"], {
            "head": revision, "profile": "two-rectilinear-pieces-mm-v1", "artifacts": [],
        })
        self.assertFalse((self.store / "artifacts").exists())

        # A valid new operation saves its receipt before the first delivery.
        blocker = self.store / "artifacts"
        blocker.write_bytes(b"blocks the output directory")
        first = self.cut_guide(revision, "2", "delivery-guide", error="LOCAL_IO_ERROR")
        details = first["error"]["details"]
        self.assertTrue(details["receipt_saved"])
        self.assertTrue(details["retryable"])
        self.assertEqual(details["operation_id"], "delivery-guide")
        status = self.cli("status", "--operation-id", "delivery-guide")["result"]
        receipt = status["receipt"]
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["result"]["artifact"], details["artifact"])
        self.assertNotEqual(status["delivery"]["state"], "ready")
        self.assertEqual(blocker.read_bytes(), b"blocks the output directory")
        blocker.unlink()
        self.assertEqual(self.cut_guide(revision, "2.0", "delivery-guide"), receipt)
        status = self.cli("status", "--operation-id", "delivery-guide")["result"]
        self.assertEqual((status["head"], status["receipt"], status["delivery"]["state"]), (revision, receipt, "ready"))
        delivered = Path(status["delivery"]["path"])
        self.assertEqual(hashlib.sha256(delivered.read_bytes()).hexdigest(), receipt["result"]["sha256"])
        self.assertEqual(len(self.cli("status")["result"]["artifacts"]), 1)
        self.assert_areas(revision, amber=3600, blue=2400)

    def test_reassign_legacy_v1_store_preserves_original_revision_and_receipt(self):
        # Construct the documented pre-catalog SQLite shape, independently of
        # current Store/init code. This is a synthetic compatibility fixture.
        encode = lambda value: json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = lambda value: hashlib.sha256(encode(value).encode("ascii")).hexdigest()
        profile = "two-rectilinear-pieces-mm-v1"
        body = {"model": self.original, "model_hash": digest(self.original), "parent_revision": None, "profile": profile}
        revision = "rev_" + digest(body)
        receipt = {"ok": True, "operation_id": "legacy-init", "result": {"revision": revision, "model_hash": body["model_hash"], "profile": profile}}
        # Pre-guide artifact and export receipt with no kind/profile discriminator.
        # Seed actual design SVG bytes and verify delivery via the old receipt.
        metadata = encode({"schema": "sg-probe-1", "panel_voids": [], "shared_seams": self.original["shared_seams"]})
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="60mm" viewBox="0 0 100 60">'
               f'<metadata>{metadata}</metadata>'
               '<path id="left" data-material-id="amber" d="M 0,0 L 60,0 L 60,60 L 0,60 Z"/>'
               '<path id="right" data-material-id="blue" d="M 60,0 L 100,0 L 100,60 L 60,60 Z"/>'
               '</svg>').encode("utf-8")
        old_info = {"revision": revision, "model_hash": body["model_hash"], "format": "svg", "units": "mm",
                    "sha256": hashlib.sha256(svg).hexdigest(), "verified": True}
        old_artifact = "art_" + digest(old_info)
        self.store.mkdir()
        old_path = self.store / "artifacts" / f"{old_artifact}.svg"
        old_export = {"ok": True, "operation_id": "legacy-export",
                      "result": {"artifact": old_artifact, **old_info, "path": str(old_path)}}
        export_request = digest({"command": "export", "arguments": {"ref": revision, "format": "svg"}})
        database = self.store / "state.sqlite3"
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("CREATE TABLE records (id TEXT PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL, payload BLOB)")
            connection.execute("CREATE TABLE receipts (operation_id TEXT PRIMARY KEY, request_hash TEXT NOT NULL, body TEXT NOT NULL)")
            connection.execute("INSERT INTO meta VALUES ('head', ?)", (revision,))
            connection.execute("INSERT INTO records VALUES (?, 'rev', ?, NULL)", (revision, encode(body)))
            connection.execute("INSERT INTO receipts VALUES (?, ?, ?)", ("legacy-init", digest({"command": "init", "arguments": {"model": self.original}}), encode(receipt)))
            connection.execute("INSERT INTO records VALUES (?, 'art', ?, ?)", (old_artifact, encode(old_info), svg))
            connection.execute("INSERT INTO receipts VALUES (?, ?, ?)", ("legacy-export", export_request, encode(old_export)))
            connection.execute("PRAGMA user_version = 1")
        self.assertEqual(self.head(), revision)
        self.assertEqual(self.cli("status", "--operation-id", "legacy-init")["result"]["receipt"], receipt)
        legacy_range = self.seam_range(revision, {"amber": 4200}, 80)
        self.assertEqual(legacy_range["model_hash"], body["model_hash"])
        self.assertEqual(legacy_range["suggestion"]["x_mm"], 70)
        with closing(sqlite3.connect(database)) as connection:
            self.assertIsNone(connection.execute("SELECT value FROM meta WHERE key='material_ids'").fetchone())
        self.assertEqual(self.cli("export", "--ref", revision, "--format", "svg", "--operation-id", "legacy-export"), old_export)
        self.assertEqual(old_path.read_bytes(), svg)
        self.assertTrue(verify_svg(old_path, self.original)["ok"])
        guide = self.cut_guide(revision, "0")["result"]
        self.assertNotEqual(guide["artifact"], old_artifact)
        self.assertEqual(self.cli("export", "--ref", revision, "--format", "svg",
                                  "--operation-id", "reuse-legacy")["result"], old_export["result"])
        candidate = self.reassign(revision)["result"]["candidate"]
        committed = self.checked_commit(candidate, maximum={"amber": 4200, "blue": 6000})
        self.assert_areas(committed, amber=0, blue=6000)
        self.assertEqual(self.cli("inspect", "--ref", revision)["result"]["model"], self.original)
        self.assertEqual(self.cli("status", "--operation-id", "legacy-init")["result"]["receipt"], receipt)
        with closing(sqlite3.connect(database)) as connection, connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT body FROM records WHERE id = ?", (revision,)).fetchone()[0], encode(body))
            self.assertEqual(connection.execute("SELECT body, payload FROM records WHERE id = ?", (old_artifact,)).fetchone(),
                             (encode(old_info), svg))
            self.assertEqual(connection.execute("SELECT request_hash, body FROM receipts WHERE operation_id = 'legacy-export'").fetchone(),
                             (export_request, encode(old_export)))
            self.assertEqual(json.loads(connection.execute("SELECT value FROM meta WHERE key = 'material_ids'").fetchone()[0]), ["amber", "blue"])

    def pdf_fixture(self, content, *, rotate=0):
        path = self.directory / f"{self.operation('input')}.pdf"
        writer = PdfWriter()
        page = writer.add_blank_page(width=432, height=360)
        page.rotate(rotate)
        stream = DecodedStreamObject()
        stream.set_data(content)
        page[NameObject("/Contents")] = stream
        writer.write(path)
        return path

    def test_pdf_preflight_reads_scaled_source_geometry_without_opening_store(self):
        path = self.pdf_fixture(
            b"q 2 0 0 1 10 20 cm 1 0 0 1 5 5 cm "
            b"0 0 72 72 re S 72 0 m 144 0 l 144 72 l 72 72 l h S Q "
            b"q 0 0 1 1 re W n Q 400 350 m 410 350 l S"
        )
        before = path.read_bytes()
        args = ("inspect-pdf", "--pdf", path, "--page", 1, "--region-mm", 0, 0, 230, 75,
                "--scale", 2, "--outline", "closed-1", "--reference-mm", 102, 51)
        result = self.cli(*args)["result"]
        self.assertEqual(result, self.cli(*args)["result"])
        self.assertFalse(self.store.exists())
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(result["document_sha256"], hashlib.sha256(before).hexdigest())
        self.assertEqual(result["target"]["fit"], "requires_piece_and_material_mapping")
        self.assertEqual(result["open_paths"], [])
        self.assertEqual(len(result["closed_outlines"]), 2)
        left, right = result["closed_outlines"]
        conversion = 50.8 / 72
        expected = ([20, 25, 164, 97], [164, 25, 308, 97])
        for measured, truth in zip((left, right), expected):
            for actual, nominal in zip(measured["bounds_mm"], truth):
                self.assertAlmostEqual(actual, nominal * conversion)
        for delta, expected_delta in zip(result["reference"]["reference_minus_measured_mm"], (0.4, 0.2)):
            self.assertAlmostEqual(delta, expected_delta)

    def test_pdf_preflight_retains_open_path_and_reports_unknown_region_content(self):
        path = self.pdf_fixture(
            b"0 50 m 410 50 l S 40 50 m 70 50 l S "
            b"50 90 m 55 60 65 60 70 90 c S "
            b"q 30 30 60 60 re W n 40 40 20 20 re S Q"
        )
        args = ("inspect-pdf", "--pdf", path, "--page", 1, "--region-mm", 5, 5, 80, 80)
        result = self.cli(*args)["result"]
        self.assertEqual(result["target"]["fit"], "inconclusive")
        self.assertEqual(result["closed_outlines"], [])
        self.assertEqual(len(result["open_paths"]), 1)
        self.assertEqual(len(result["open_paths"][0]["vertices_mm"]), 2)
        self.assertEqual({item["code"] for item in result["findings"]},
                         {"PATH_CROSSES_REGION", "CURVED_PATH", "CLIPPED_PATH"})
        self.cli(*args, "--outline", "closed-1", "--reference-mm", 1, 2, error="REFERENCE_NOT_FOUND")
        self.cli("inspect-pdf", "--pdf", path, "--page", 1, "--region-mm", 0, 0, 153, 80, error="INVALID_REQUEST")
        rotated = self.pdf_fixture(b"10 10 30 30 re S", rotate=90)
        self.cli("inspect-pdf", "--pdf", rotated, "--page", 1, "--region-mm", 0, 0, 40, 40, error="UNSUPPORTED_PDF")
        self.assertFalse(self.store.exists())

    def test_linework_reports_gap_reverse_duplicate_and_unjoined_crossing(self):
        path = self.pdf_fixture(b"10 10 120 90 re S "
                                b"10 70 m 130 70 l S 130 70 m 10 70 l S "
                                b"70 10 m 70 49 l S 70 50 m 70 100 l S")
        before = path.read_bytes()
        options = ("--pdf", path, "--page", 1, "--region-mm", 0, 0, 60, 44)
        preflight = self.cli("inspect-pdf", *options)["result"]
        self.assertEqual(preflight["findings"], [])
        with_gap = ("inspect-linework", *options, "--near-mm", 0.5)
        result = self.cli(*with_gap)["result"]
        self.assertEqual(result, self.cli(*with_gap)["result"])
        self.assertEqual(result["document_sha256"], hashlib.sha256(before).hexdigest())
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(self.store.exists())
        self.assertEqual((result["coverage"], result["assessment"]), ("complete", "issues_found"))
        self.assertEqual(len(result["segments"]), 8)
        duplicate, crossing, lower, upper = result["findings"]
        self.assertEqual(duplicate["code"], "DUPLICATE_SEGMENT")
        self.assertEqual(duplicate["segment_ids"], ["open-1.1", "open-2.1"])
        self.assertAlmostEqual(duplicate["length_mm"], 120 * 25.4 / 72)
        self.assertEqual(crossing["code"], "INTERIOR_CROSSING")
        for coordinate in crossing["point_mm"]:
            self.assertAlmostEqual(coordinate, 70 * 25.4 / 72)
        for finding, y in zip((lower, upper), (49, 50)):
            self.assertEqual(finding["code"], "NEAR_MISS")
            self.assertAlmostEqual(finding["point_mm"][1], y * 25.4 / 72)
            self.assertAlmostEqual(finding["nearest_point_mm"][1], (99 - y) * 25.4 / 72)
            self.assertAlmostEqual(finding["distance_mm"], 25.4 / 72)

    def test_linework_accepts_exact_t_junctions_even_when_path_direction_reverses(self):
        for seam in (b"10 45 m 130 45 l S", b"130 45 m 10 45 l S"):
            with self.subTest(seam=seam):
                path = self.pdf_fixture(b"10 10 120 90 re S " + seam)
                result = self.cli("inspect-linework", "--pdf", path, "--page", 1,
                                  "--region-mm", 0, 0, 60, 44, "--near-mm", 0.5)["result"]
                self.assertEqual((result["assessment"], result["findings"]), ("clear", []))
                self.assertAlmostEqual(result["segments"][-1]["length_mm"], 120 * 25.4 / 72)

    def test_linework_reports_partial_overlap_and_keeps_unsupported_content_inconclusive(self):
        path = self.pdf_fixture(b"10 20 m 80 20 l S 30 20 m 60 20 l S "
                                b"10 30 m 10 30 l 10 60 l S "
                                b"30 40 m 40 50 45 60 55 50 c S")
        args = ("inspect-linework", "--pdf", path, "--page", 1, "--region-mm", 0, 0, 60, 44)
        result = self.cli(*args, "--near-mm", 0)["result"]
        self.assertEqual((result["coverage"], result["assessment"]), ("partial", "inconclusive"))
        self.assertEqual([row["code"] for row in result["source_findings"]], ["CURVED_PATH"])
        self.assertEqual([row["code"] for row in result["findings"]],
                         ["ZERO_LENGTH_SEGMENT", "PARTIAL_OVERLAP"] + ["DANGLING_ENDPOINT"] * 4)
        self.assertAlmostEqual(result["findings"][1]["length_mm"], 30 * 25.4 / 72)
        self.cli(*args, "--near-mm", "nan", error="INVALID_REQUEST")
        self.cli(*args, "--near-mm=-0.1", error="INVALID_REQUEST")
        self.assertFalse(self.store.exists())

    def split_args(self, revision, *, piece="left", x=25, op="split"):
        return ("split-piece", "--base", revision, "--piece", piece, "--x", x,
                "--left-id", "child-left", "--right-id", "child-right", "--seam-id", "split-seam", "--operation-id", op)

    def strip_guide(self, revision, gaps, operation_id=None, error=None):
        flags = [argument for gap in gaps for argument in ("--seam-gap", gap)]
        return self.cli("export-strip-cut-guide", "--ref", revision, *flags,
                        "--operation-id", operation_id or self.operation("strip-guide"), error=error)

    def test_strip_cut_guide_exports_verified_seam_gaps_and_replays(self):
        parent = self.initialize()
        gaps = ("split-seam=2", "seam-1=2")
        self.strip_guide(parent, gaps, error="UNSUPPORTED_PROFILE")
        candidate = self.cli(*self.split_args(parent))["result"]["candidate"]
        self.strip_guide(candidate, gaps, error="REFERENCE_NOT_FOUND")
        revision = self.checked_commit(candidate)
        model = self.cli("inspect")["result"]["model"]
        self.assertIn("export-strip-cut-guide", self.cli("inspect")["result"]["available_operations"])
        old_export = self.cli("export", "--ref", revision, "--format", "svg", "--operation-id", "design")
        design_path = Path(old_export["result"]["path"])
        design_bytes = design_path.read_bytes()
        equal = self.strip_guide(revision, gaps, "equal")
        guide = equal["result"]
        self.assertEqual(guide["guide_profile"], "three-strip-cut-guide-v1")
        self.assertEqual(guide["revision"], revision)
        self.assertEqual(guide["parameters"]["gap_mm_by_seam"], {"seam-1": "2", "split-seam": "2"})
        self.assertEqual(guide["verification"]["piece_areas_mm2"],
                         {"child-left": 1440, "child-right": 1980, "right": 2340})
        self.assertEqual(guide["verification"]["net_area_mm2"], 5760)
        self.assertEqual(guide["verification"]["gap_mm_by_seam"], {"seam-1": 2, "split-seam": 2})
        unequal = self.strip_guide(revision, ("split-seam=1.5", "seam-1=2.5"))["result"]
        self.assertNotEqual(unequal["artifact"], guide["artifact"])
        self.assertEqual(unequal["verification"]["piece_areas_mm2"],
                         {"child-left": 1455, "child-right": 1980, "right": 2325})
        self.assertEqual(unequal["verification"]["net_area_mm2"], 5760)
        zero = self.strip_guide(revision, ("split-seam=0", "seam-1=0"))["result"]
        self.assertNotEqual(zero["artifact"], old_export["result"]["artifact"])
        self.assertEqual(zero["verification"]["net_area_mm2"], 6000)
        self.assertEqual(self.assert_areas(revision, amber=3600, blue=2400)["piece_areas_mm2"],
                         {"child-left": 1500, "child-right": 2100, "right": 2400})
        self.assertEqual(self.cli("inspect")["result"]["model"], model)

        path = Path(guide["path"])
        original = path.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(), guide["sha256"])
        changed = self.checked_commit(self.reassign(revision, piece="child-right")["result"]["candidate"])
        self.strip_guide(revision, gaps, error="STALE_REVISION")
        path.unlink()
        self.assertEqual(self.strip_guide(revision, ("seam-1=2.0", "split-seam=20e-1"), "equal"), equal)
        self.assertEqual(path.read_bytes(), original)
        self.strip_guide(revision, ("split-seam=1", "seam-1=3"), "equal", error="OPERATION_ID_CONFLICT")
        self.assertEqual(self.head(), changed)
        self.assertEqual(design_path.read_bytes(), design_bytes)

    def test_strip_cut_guide_refuses_collapsed_or_unreadable_output_without_replacing_prior_artifacts(self):
        base = self.initialize()
        split = self.cli(*self.split_args(base, x=58))["result"]["candidate"]
        revision = self.checked_commit(split)
        source = self.cli("inspect")["result"]["model"]
        good = self.strip_guide(revision, ("split-seam=1", "seam-1=1"))["result"]
        path = Path(good["path"])
        bytes_before = path.read_bytes()
        artifacts = self.cli("status")["result"]["artifacts"]
        for gaps, code in (
            (("split-seam=2", "seam-1=2"), "INVALID_CUT_GAP"),
            (("split-seam=3", "seam-1=2"), "INVALID_CUT_GAP"),
            (("split-seam=1", "seam-1=1e-15"), "CUT_GUIDE_PRECISION"),
            (("split-seam=1",), "INVALID_CUT_GAP"),
            (("split-seam=1", "unknown=2"), "INVALID_CUT_GAP"),
            (("split-seam=1", "split-seam=2"), "INVALID_CUT_GAP"),
        ):
            with self.subTest(gaps=gaps):
                failed = self.strip_guide(revision, gaps, self.operation("reject"), error=code)
                self.assertNotIn("result", failed)
        rejected_gaps = ("split-seam=2", "seam-1=2")
        failed = self.strip_guide(revision, rejected_gaps, "collapse", error="INVALID_CUT_GAP")
        self.assertEqual(failed["error"]["details"]["piece_id"], "child-right")
        self.assertEqual(self.strip_guide(revision, rejected_gaps, "collapse", error="INVALID_CUT_GAP"), failed)

        write_svg = io_probe.export_cut_guide_svg

        def wrong_material(size, pieces, provenance, output):
            altered = copy.deepcopy(pieces)
            altered[0]["material_id"] = "wrong"
            return write_svg(size, altered, provenance, output)

        with patch.object(io_probe, "export_cut_guide_svg", side_effect=wrong_material):
            rejected = Store(self.store).write("export_strip_cut_guide", "bad-serialization", ref=revision,
                                               gap_mm_by_seam={"split-seam": "0.5", "seam-1": "0.5"})
        self.assertEqual(rejected["error"]["code"], "OUTPUT_VERIFICATION_FAILED")
        self.assertEqual(self.head(), revision)
        self.assertEqual(self.cli("inspect")["result"]["model"], source)
        self.assertEqual(self.cli("status")["result"]["artifacts"], artifacts)
        self.assertEqual(path.read_bytes(), bytes_before)

    def test_split_piece_commits_verified_three_strip_model_with_lineage_and_replay(self):
        before = self.initialize()
        prior = self.cli("inspect", "--ref", before)["result"]["model"]
        existing_export = self.cli("export", "--ref", before, "--format", "svg", "--operation-id", "old-export")
        previous_bytes = Path(existing_export["result"]["path"]).read_bytes()
        args = self.split_args(before)
        response = self.cli(*args)
        candidate = response["result"]["candidate"]
        self.assertEqual(self.cli(*args), response)
        self.cli(*self.split_args(before, x=30), error="OPERATION_ID_CONFLICT")
        self.cli(*self.split_args(before, x=60, op="boundary"), error="EDIT_REJECTED")
        self.assertEqual(self.head(), before)
        operation = response["result"]["operation"]
        self.assertEqual((operation["source_piece"], operation["child_pieces"], operation["material_id"]),
                         ("left", ["child-left", "child-right"], "amber"))
        invalid = self.validate(candidate, maximum={"amber": 3599})
        self.assertFalse(invalid["valid"])
        self.commit(candidate, invalid["validation"], error="VALIDATION_FAILED")
        self.assertEqual(self.head(), before)

        alternate = self.cli(*self.split_args(before, piece="right", x=80, op="split-right"))["result"]["candidate"]
        alternate_model = self.cli("inspect", "--ref", alternate)["result"]["model"]
        original_seam = next(s for s in alternate_model["shared_seams"] if s["id"] == "seam-1")
        self.assertEqual((original_seam["left_piece"], original_seam["right_piece"]), ("left", "child-left"))
        alternate_validation = self.validate(alternate)["validation"]
        validation = self.validate(candidate)
        self.assertEqual(validation["profile"], "three-vertical-rectangles-mm-v1")
        metrics = validation["metrics"]
        self.assertEqual((metrics["union_area_mm2"], metrics["gap_area_mm2"], metrics["overlap_area_mm2"]), (6000, 0, 0))
        self.commit(candidate, alternate_validation, error="VALIDATION_MISMATCH")
        after = self.commit(candidate, validation["validation"])["result"]["revision"]
        self.commit(alternate, alternate_validation, error="STALE_BASE")
        self.assertEqual(self.cli(*args), response)
        self.assertEqual(self.cli("inspect", "--ref", before)["result"]["model"], prior)
        self.assertEqual(self.cli("export", "--ref", before, "--format", "svg", "--operation-id", "old-export"), existing_export)
        self.assertEqual(Path(existing_export["result"]["path"]).read_bytes(), previous_bytes)
        self.assertEqual(self.assert_areas(after, amber=3600, blue=2400)["piece_areas_mm2"],
                         {"child-left": 1500, "child-right": 2100, "right": 2400})

        expected = copy.deepcopy(self.original)
        expected["pieces"] = [
            {"id": "child-left", "material_id": "amber", "outer": [[0,0], [25,0], [25,60], [0,60]]},
            {"id": "child-right", "material_id": "amber", "outer": [[25,0], [60,0], [60,60], [25,60]]},
            expected["pieces"][1],
        ]
        expected["shared_seams"][0]["left_piece"] = "child-right"
        expected["shared_seams"].append({"id": "split-seam", "left_piece": "child-left", "right_piece": "child-right",
                                         "points_mm": [[25,0], [25,60]]})
        self.assert_exports(after, expected)
        self.cli(*self.split_args(after, piece="child-left", x=5, op="split-again"), error="UNSUPPORTED_PROFILE")
        self.cut_guide(after, "2", error="UNSUPPORTED_PROFILE")
        self.seam_range(after, {"amber": 4200}, error="UNSUPPORTED_PROFILE")
        scaled = self.validate(self.scale(after, 2))
        self.assertTrue(scaled["valid"])
        self.assertEqual(scaled["metrics"]["piece_areas_mm2"],
                         {"child-left": 6000, "child-right": 8400, "right": 9600})
        reassigned = self.reassign(after, "child-right")["result"]["candidate"]
        checked_reassignment = self.validate(reassigned)
        self.assertTrue(checked_reassignment["valid"])
        self.assertEqual(checked_reassignment["metrics"]["material_areas_mm2"], {"amber": 1500, "blue": 4500})
        self.assertEqual(self.head(), after)

    def test_split_piece_exports_distinct_narrow_child_contours(self):
        parent_x, split_x = 99.9999995, 99.99999975
        model = self.expected(seam=parent_x)
        fixture = self.directory / "narrow.json"
        fixture.write_text(json.dumps(model), encoding="utf-8")
        parent = self.cli("init", "--model", fixture, "--operation-id", "narrow")["result"]["revision"]
        candidate = self.cli(*self.split_args(parent, piece="right", x=split_x))["result"]["candidate"]
        revision = self.checked_commit(candidate)
        model["pieces"][1:] = [
            {"id": "child-left", "material_id": "blue", "outer": [[parent_x,0], [split_x,0], [split_x,60], [parent_x,60]]},
            {"id": "child-right", "material_id": "blue", "outer": [[split_x,0], [100,0], [100,60], [split_x,60]]},
        ]
        model["shared_seams"][0]["right_piece"] = "child-left"
        model["shared_seams"].append({"id": "split-seam", "left_piece": "child-left", "right_piece": "child-right",
                                      "points_mm": [[split_x,0], [split_x,60]]})
        self.assert_exports(revision, model)


if __name__ == "__main__":
    unittest.main()
