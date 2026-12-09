"""Public CLI workflows with analytic expectations and independent output readers.

These tests use only the redistributable synthetic two-rectangle fixture. They
test state/geometry/serialization contracts, not the feasibility of glass cuts.
SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PACKAGE = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
FIXTURE = PACKAGE / "examples" / "two-rectangles.json"
INSTALLED_ONLY = os.environ.get("ADP_STAINED_GLASS_TEST_INSTALLED") == "1"
sys.dont_write_bytecode = True
if not INSTALLED_ONLY:
    sys.path.insert(0, str(PACKAGE / "src"))

from adp_stained_glass.verify_outputs import verify_dxf, verify_svg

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

    def validate(self, candidate, maximum=None, operation_id=None):
        args = ["validate", "--candidate", candidate, "--operation-id", operation_id or self.operation("validate")]
        if maximum is not None:
            args.extend(["--material-max", f"amber={maximum}"])
        return self.cli(*args)["result"]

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
                self.assertEqual(check["metrics"]["contour_count"], 2)
                self.assertAlmostEqual(check["metrics"]["net_area_mm2"], expected["panel_size"][0] * expected["panel_size"][1], places=6)
                self.assertEqual(set(check["metrics"]["piece_areas_mm2"]), {"left", "right"})
                # Guard against treating an exporter's own metadata as geometry truth.
                wrong = self.expected(expected["panel_size"][0], expected["panel_size"][1], expected["shared_seams"][0]["points_mm"][0][0] + 1)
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


if __name__ == "__main__":
    unittest.main()
