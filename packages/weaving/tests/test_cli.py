# SPDX-License-Identifier: Apache-2.0
"""Black-box checks using a synthetic draft and hand-traced expected outputs."""

import hashlib
from itertools import groupby, product
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest


PACKAGE = Path(__file__).resolve().parents[1]
FIXTURE = PACKAGE / "examples" / "repeat-boundary.wif"
EIGHT_SHAFT = PACKAGE / "examples" / "eight-shaft-twill.wif"
DIRECT_TIE = PACKAGE / "examples" / "direct-tie-preview.wif"
ORIGINAL_DRAWDOWN = [[1, 0, 0, 1], [0, 1, 1, 0], [0, 1, 0, 1], [1, 0, 0, 1]]
EDITED_DRAWDOWN = [[1, 0, 0, 1], [0, 1, 1, 0], [0, 1, 0, 1], [1, 0, 1, 0]]
WARP_COLORS = b"[WARP COLORS]\n1=1\n2=2\n3=1\n4=2\n"
WEFT_COLORS = b"[WEFT COLORS]\n1=2\n2=1\n3=2\n4=1\n"


def with_complete_color_lists(raw):
    # A project-authored 4×4 example with all colors explicit and no defaults.
    raw = raw.replace(b"\r\n", b"\n")
    raw = raw.replace(b"[CONTENTS]\n", b"[CONTENTS]\nWARP COLORS=true\nWEFT COLORS=true\n")
    raw = raw.replace(b"\nColor=1\n", b"\n").replace(b"\nColor=2\n", b"\n")
    return raw.rstrip(b"\n") + b"\n\n" + WARP_COLORS + b"\n" + WEFT_COLORS


def repeated_longest(matrix):
    lanes = [*matrix, *zip(*matrix)]
    if any(len(set(lane)) == 1 for lane in lanes):
        return float("inf")
    return max(sum(1 for _ in run) for lane in lanes for _, run in groupby(lane * 2))


class WeavingCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entrypoint = Path(sys.executable).with_name(
            "adp-weaving.exe" if sys.platform == "win32" else "adp-weaving"
        )
        cls.entrypoint = str(entrypoint) if entrypoint.is_file() else shutil.which("adp-weaving")
        if cls.entrypoint is None:
            raise RuntimeError("Install the weaving package in the test environment first")

    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(dir=PACKAGE / "tests", prefix=".test-run-")
        self.addCleanup(sandbox.cleanup)
        self.sandbox = Path(sandbox.name)
        self.state = self.sandbox / "state"
        self.source_path = self.sandbox / "input.wif"
        self.source = FIXTURE.read_bytes()
        self.source_path.write_bytes(self.source)

    def cli(self, *args, error=None, with_state=True):
        workspace = ["--state", str(self.state)] if with_state else []
        process = subprocess.run(
            [self.entrypoint, *workspace, *map(str, args)],
            cwd=self.sandbox,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        try:
            response = json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"{args!r} did not return JSON ({exc}): {process.stdout!r} {process.stderr!r}")
        if error is None:
            self.assertEqual(process.returncode, 0, f"{args!r}: {response!r} {process.stderr!r}")
            self.assertIs(response["ok"], True)
        else:
            self.assertNotEqual(process.returncode, 0, f"unexpected success: {args!r} {response!r}")
            self.assertIs(response["ok"], False)
            self.assertEqual(response["error"]["code"], error, f"{args!r}: {response!r}")
        return response

    def operation(self, command, identifier, *args, error=None):
        return self.cli(command, "--operation-id", identifier, *args, error=error)

    def import_source(self):
        expected_hash = hashlib.sha256(self.source).hexdigest()
        self.cli("inspect", "--input", self.source_path)
        result = self.operation("import", "source", "--input", self.source_path,
                                "--sha256", expected_hash)["result"]
        self.assertEqual(result["sha256"], expected_hash)
        inspected = self.cli("inspect", "--ref", result["ref"])["result"]
        self.assertEqual(inspected["sha256"], expected_hash)
        return result

    def verify(self, identifier, reference, *flags):
        return self.operation("verify", identifier, "--ref", reference, *flags)["result"]

    def test_inspect_rejection_hash_covers_only_a_complete_input_read(self):
        valid = [(self.source, 4), (EIGHT_SHAFT.read_bytes(), 8)]
        for raw, shafts in valid:
            with self.subTest(shafts=shafts):
                self.source_path.write_bytes(raw)
                result = self.cli("inspect", "--input", self.source_path)["result"]
                self.assertEqual(result["profile"], f"preserving-{shafts}shaft-v0.1")
                self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())

        limit = 1024 * 1024
        max_size_comment = b";" + b"x" * (limit - 1)
        for raw, code in (
            (b"", "WIF_HEADER_REQUIRED"),
            (self.source.replace(b"Shafts=4", b"Shafts=6", 1), "UNSUPPORTED_SHAFT_COUNT"),
            (b"[WIF\n", "MALFORMED_SECTION"),
            (max_size_comment, "WIF_HEADER_REQUIRED"),
        ):
            with self.subTest(code=code, byte_count=len(raw)):
                self.source_path.write_bytes(raw)
                response = self.cli("inspect", "--input", self.source_path, error=code)
                self.assertEqual(response["error"]["details"]["input_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(self.source_path.read_bytes(), raw)

        self.source_path.write_bytes(max_size_comment + b"x")
        oversize = self.cli("inspect", "--input", self.source_path, error="INPUT_SIZE_LIMIT")
        unread = self.cli("inspect", "--input", self.sandbox / "absent.wif", error="FILE_IO_ERROR")
        for response in (oversize, unread):
            self.assertNotIn("input_sha256", response["error"]["details"])
        self.assertFalse(self.state.exists())

        self.source_path.write_bytes(b"")
        invalid_import = self.operation("import", "empty-source", "--input", self.source_path, error="WIF_HEADER_REQUIRED")
        invalid_compare = self.cli("compare-edits", "--original", self.source_path, "--exported", self.source_path,
                                   "--allowed-edits", "[]", error="WIF_HEADER_REQUIRED")
        missing_ref = self.cli("inspect", "--ref", "absent", error="REF_NOT_FOUND")
        for response in (invalid_import, invalid_compare, missing_ref):
            self.assertNotIn("input_sha256", response["error"]["details"])
        self.assertEqual(self.source_path.read_bytes(), b"")

    def test_dense_assignment_diagnostic_preserves_source_and_failed_receipt(self):
        original = self.import_source()
        code = "UNSUPPORTED_SPARSE_OR_EXTRA"
        source = self.source.replace(b"\r\n", b"\n")
        cases = (
            (b"[THREADING]\n1=1\n2=2\n3=3\n", b"[THREADING]\n2=2\n", "THREADING", [1, 3], 0),
            (b"[TIEUP]\n1=1,4\n", b"[TIEUP]\n9=2\n1=1,4\n", "TIEUP", [], 1),
            (b"[TREADLING]\n1=1\n2=2\n", b"[TREADLING]\n1=1\n5=2\n", "TREADLING", [2], 1),
        )
        for before, after, section, missing, extra in cases:
            with self.subTest(section=section):
                self.assertIn(before, source)
                malformed = source.replace(before, after, 1)
                sample = self.sandbox / f"{section}.wif"
                sample.write_bytes(malformed)
                details = {"kind": "unsupported", "section": section, "expected_index_count": 4,
                           "missing_indices": missing, "unexpected_key_count": extra}
                diagnostic = self.cli("inspect", "--input", sample, error=code, with_state=False)
                self.assertEqual(diagnostic["error"]["details"], {
                    **details, "input_sha256": hashlib.sha256(malformed).hexdigest(),
                })
                if section == "TREADLING":
                    failed = self.operation("import", "bad-picks", "--input", sample, error=code)
                    self.assertEqual(failed["error"]["details"], details)
                    self.assertEqual(
                        self.operation("import", "bad-picks", "--input", sample, error=code),
                        {**failed, "replayed": True},
                    )
                    status = self.cli("status", "--operation-id", "bad-picks")["result"]
                    self.assertEqual(status["receipt"], failed)
                self.assertEqual(sample.read_bytes(), malformed)
        head = self.cli("inspect", "--draft", original["draft_id"])["result"]
        self.assertEqual(head["ref"], original["ref"])
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_direct_tie_preview_compares_independent_lifts_and_repeat_boundaries(self):
        original = DIRECT_TIE.read_bytes()
        sample = self.sandbox / "direct.wif"
        sample.write_bytes(original)
        preview = ("preview-direct-tie", "--input", sample, "--max-float", 3)
        # Hand-trace the example's permuted tie-up: 1→3, 2→1, 3→4, 4→2.
        lifts = [[1, 2], [3], [3, 4], [1, 2]]
        matrix = [[1, 0, 1, 0, 1], [0, 1, 0, 0, 0], [0, 1, 0, 1, 0], [1, 0, 1, 0, 1]]
        reference = "--expected-lifts", json.dumps(lifts)
        finite = self.cli(*preview, *reference)["result"]
        self.assertEqual(finite["input_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(finite["picks"], [
            {"pick": pick, "treadles": treadles, "active_shafts": lifted}
            for pick, (treadles, lifted) in enumerate(zip([[2, 4], [1], [1, 3], [2, 4]], lifts), 1)
        ])
        self.assertEqual(finite["drawdown"], matrix)
        self.assertEqual(finite["liftplan_comparison"], {"matches": True, "mismatches": []})
        self.assertEqual(finite["float_audit"]["boundary_runs"], [])
        self.assertEqual(finite["float_audit"]["max_bounded_length"], 3)
        self.assertTrue(finite["float_audit"]["passed"])

        repeated = self.cli(*preview, *reference, "--periodic-ends", "--periodic-picks")["result"]
        audit = repeated["float_audit"]
        weft_wrap = {"kind": "weft", "side": "face", "thread": 1, "start": 2, "length": 4,
                     "wraps": True, "unbound": False}
        warp_wrap = {"kind": "warp", "side": "face", "thread": 0, "start": 3, "length": 2,
                     "wraps": True, "unbound": False}
        self.assertIn(warp_wrap, audit["boundary_runs"])
        self.assertIn(weft_wrap, audit["boundary_runs"])
        self.assertEqual(audit["max_bounded_length"], repeated_longest(matrix))
        self.assertEqual(audit["violations"], [weft_wrap])
        self.assertFalse(audit["passed"])
        self.assertEqual(self.cli(*preview, *reference, "--periodic-ends", "--periodic-picks")["result"], repeated)

        wrong = self.cli("preview-direct-tie", "--input", sample,
                         "--expected-lifts", "[[2,1],[2],[4,3],[2,1]]")["result"]
        self.assertEqual(wrong["liftplan_comparison"], {
            "matches": False, "mismatches": [{"pick": 2, "expected_shafts": [2], "actual_shafts": [3]}],
        })
        self.assertIsNone(wrong["float_audit"]["passed"])
        self.assertEqual(set(repeated) & {"ref", "artifact_id", "draft_id"}, set())
        card = self.cli("capabilities")["result"]["commands"]["preview-direct-tie"]
        self.assertEqual(set(card["result_fields"]), set(repeated))
        self.assertEqual(card["profile"], repeated["profile"])
        self.assertFalse(card["operation_id_required"])
        self.assertEqual(sample.read_bytes(), original)
        self.assertFalse(self.state.exists())

    def test_direct_tie_preview_rejects_missing_duplicate_conflicting_or_unsupported_input(self):
        original = DIRECT_TIE.read_bytes().replace(b"\r\n", b"\n")
        sample = self.sandbox / "direct.wif"
        cases = (
            (b"\n2=1\n3=1,3", b"\n3=1,3", "UNSUPPORTED_SPARSE_OR_EXTRA", "TREADLING"),
            (b"\n3=1,3\n", b"\n3=1,1\n", "DUPLICATE_ASSIGNMENT", "TREADLING"),
            (b"\n3=1,3\n", b"\n3=0,3\n", "VALUE_OUT_OF_RANGE", "TREADLING"),
            (b"[THREADING]\n1=1", b"[THREADING]\n1=1,3", "UNSUPPORTED_MULTI_ASSIGNMENT", "THREADING"),
            (b"[TIEUP]\n1=3\n2=1", b"[TIEUP]\n1=3\n2=3", "UNSUPPORTED_DIRECT_TIEUP", None),
            (b"[TIEUP]\n1=3", b"[TIEUP]\n1=1,3", "UNSUPPORTED_DIRECT_TIEUP", None),
            (b"Rising Shed=yes", b"Rising Shed=no", "UNSUPPORTED_DIRECT_TIE_PROFILE", None),
            (b"Treadles=4", b"Treadles=5", "UNSUPPORTED_DIRECT_TIE_PROFILE", None),
            (b"TREADLING=true", b"TREADLING=false", "CONTENTS_MISMATCH", None),
            (b"LIFTPLAN=false", b"LIFTPLAN=true", "CONTENTS_MISMATCH", None),
            (b"LIFTPLAN=false", b"LIFTPLAN=true\n\n[LIFTPLAN]\n1=1,2", "UNSUPPORTED_LIFTPLAN_OR_DUAL", None),
        )
        for before, after, code, section in cases:
            with self.subTest(code=code, before=before):
                self.assertIn(before, original)
                raw = original.replace(before, after, 1)
                sample.write_bytes(raw)
                response = self.cli("preview-direct-tie", "--input", sample, error=code)
                if section is not None:
                    self.assertEqual(response["error"]["details"]["section"], section)
                self.assertEqual(sample.read_bytes(), raw)
        self.cli("preview-direct-tie", "--input", EIGHT_SHAFT, error="UNSUPPORTED_DIRECT_TIE_PROFILE")
        sample.write_bytes(original)
        for reference in ("[", "null", "[[1,2]]", "[[1,2],[3,3],[3,4],[1,2]]", "[[1,2],[true],[3,4],[1,2]]"):
            with self.subTest(reference=reference):
                self.cli("preview-direct-tie", "--input", sample, "--expected-lifts", reference,
                         error="INVALID_EXPECTED_LIFTS")
        self.cli("preview-direct-tie", "--input", sample, "--max-float", "0", error="INVALID_FLOAT_LIMIT")
        self.assertFalse(self.state.exists())

    def test_direct_tie_preview_reports_unbound_floats_without_importing_or_changing_state(self):
        draft = self.import_source()
        before = self.cli("inspect", "--draft", draft["draft_id"])
        raw = DIRECT_TIE.read_bytes().replace(b"\r\n", b"\n")
        raw = raw.replace(b"\n2=1\n3=1,3\n", b"\n2=1,2\n3=1,2,3\n")
        sample = self.sandbox / "unbound.wif"
        sample.write_bytes(raw)
        preview = self.cli("preview-direct-tie", "--input", sample, "--periodic-picks", "--max-float", 20)
        audit = preview["result"]["float_audit"]
        self.assertEqual(audit["unbound_run_count"], 2)
        self.assertEqual([run["thread"] for run in audit["violations"] if run["unbound"]], [0, 4])
        self.assertFalse(audit["passed"])
        rejected = self.cli("inspect", "--input", sample, error="UNSUPPORTED_MULTI_ASSIGNMENT")
        self.assertEqual(rejected["error"]["details"]["index"], 1)
        self.cli("compare-edits", "--original", sample, "--exported", sample, "--allowed-edits", "[]",
                 error="UNSUPPORTED_MULTI_ASSIGNMENT")
        failed = self.operation("import", "multi-treadle", "--input", sample, error="UNSUPPORTED_MULTI_ASSIGNMENT")
        self.assertEqual(self.operation("import", "multi-treadle", "--input", sample,
                                       error="UNSUPPORTED_MULTI_ASSIGNMENT"), {**failed, "replayed": True})
        self.assertEqual(self.cli("inspect", "--draft", draft["draft_id"]), before)
        self.assertEqual(sample.read_bytes(), raw)
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_color_range_allows_boundary_spacing_but_rejects_split_digits(self):
        original = self.cli("inspect", "--input", self.source_path)["result"]["domain"]
        good = self.source.replace(b"Range=0,255", b"Range=0\t, \t255\t; range comment")
        self.assertNotEqual(good, self.source)
        self.source_path.write_bytes(good)
        self.assertEqual(self.cli("inspect", "--input", self.source_path)["result"]["domain"], original)
        for value in (b"0,2 55", b"0,2\t55", b"0,999"):
            with self.subTest(value=value):
                invalid = self.source.replace(b"Range=0,255", b"Range=" + value)
                self.source_path.write_bytes(invalid)
                self.cli("inspect", "--input", self.source_path, error="UNSUPPORTED_COLOR_RANGE")
                self.assertEqual(self.source_path.read_bytes(), invalid)

    def test_color_lists_require_complete_coverage_only_when_default_is_absent(self):
        source = with_complete_color_lists(self.source)
        warp_header = b"[WARP]\nThreads=4\n"
        weft_header = b"[WEFT]\nThreads=4\n"
        self.source_path.write_bytes(source)
        complete = self.cli("inspect", "--input", self.source_path)["result"]
        self.assertEqual(complete["domain"]["warp_colors"], [1, 2, 1, 2])
        self.assertEqual(complete["domain"]["weft_colors"], [2, 1, 2, 1])
        self.assertNotIn("DEFAULT_COLOR_USED", [entry["code"] for entry in complete["diagnostics"]])

        for axis, header, full, default, other in (
            ("warp", warp_header, WARP_COLORS, 1, [2, 1, 2, 1]),
            ("weft", weft_header, WEFT_COLORS, 2, [1, 2, 1, 2]),
        ):
            missing_last = full.rsplit(b"4=", 1)[0]
            sparse_without_default = source.replace(full, missing_last)
            with self.subTest(axis=axis, default="absent"):
                self.source_path.write_bytes(sparse_without_default)
                error = self.cli("inspect", "--input", self.source_path, error="MISSING_FIELD")["error"]
                self.assertEqual(error["details"], {
                    "section": axis.upper(), "key": "color", "kind": "invalid",
                    "input_sha256": hashlib.sha256(sparse_without_default).hexdigest(),
                })
            with self.subTest(axis=axis, default=default):
                self.source_path.write_bytes(sparse_without_default.replace(header, header + f"Color={default}\n".encode()))
                result = self.cli("inspect", "--input", self.source_path)["result"]
                self.assertEqual(result["domain"][f"{axis}_colors"], [default, 3 - default, default, default])
                other_axis = "weft" if axis == "warp" else "warp"
                self.assertEqual(result["domain"][f"{other_axis}_colors"], other)
                defaults = [entry for entry in result["diagnostics"] if entry["code"] == "DEFAULT_COLOR_USED"]
                self.assertEqual(defaults, [{"code": "DEFAULT_COLOR_USED", "section": axis.upper(), "default": default}])

        for invalid, code in (
            (source.replace(warp_header, warp_header + b"Color=0\n"), "VALUE_OUT_OF_RANGE"),
            (source.replace(WARP_COLORS, WARP_COLORS.replace(b"4=2\n", b"5=2\n")), "INVALID_COLOR_INDEX"),
            (source.replace(WEFT_COLORS, WEFT_COLORS.replace(b"4=1\n", b"4=3\n")), "VALUE_OUT_OF_RANGE"),
            (source.replace(WARP_COLORS, WARP_COLORS + b"02=1\n"), "DUPLICATE_KEY"),
            (source.replace(b"WARP COLORS=true\n", b"WARP COLORS=false\n"), "CONTENTS_MISMATCH"),
        ):
            with self.subTest(code=code):
                self.assertNotEqual(invalid, source)
                self.source_path.write_bytes(invalid)
                self.cli("inspect", "--input", self.source_path, error=code)

        without_developers = source.replace(b"\nDevelopers=Agent Domain Platforms contributors\n", b"\n")
        self.assertNotEqual(without_developers, source)
        self.source_path.write_bytes(without_developers)
        error = self.cli("inspect", "--input", self.source_path, error="MISSING_FIELD")["error"]
        self.assertEqual(error["details"], {
            "section": "WIF", "key": "developers", "kind": "invalid",
            "input_sha256": hashlib.sha256(without_developers).hexdigest(),
        })

    def test_rethread_help_with_redirected_cp949_output(self):
        process = subprocess.run(
            [self.entrypoint, "rethread", "--help"],
            capture_output=True,
            encoding="cp949",
            env={**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp949"},
            timeout=30,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("--end", process.stdout)
        self.assertIn("--shaft", process.stdout)
        self.assertEqual(process.stderr, "")

    def test_failed_candidate_then_alternate_commit_and_byte_exact_export(self):
        # Retain BOM, metadata, free-form lines, inline comments and mixed newlines.
        lines = with_complete_color_lists(self.source).splitlines()
        self.source = b"\xef\xbb\xbf" + b"".join(
            line.replace(b"Repeat boundary", "Répétition".encode()) + (b"\r\n" if index % 2 else b"\n")
            for index, line in enumerate(lines)
        )
        self.source_path.write_bytes(self.source)
        original = self.import_source()
        base = original["ref"]
        repeat_policy = ("--periodic-ends", "--periodic-picks", "--max-float", "2")
        original_output = self.sandbox / "unmodified.wif"
        self.operation("export", "export-unmodified", "--ref", base, "--out", original_output)
        self.assertEqual(original_output.read_bytes(), self.source)

        bad = self.operation("patch", "bad-patch", "--ref", base, "--edits", '{"2":1}')["result"]
        failed_evidence = self.verify("bad-check", bad["ref"], *repeat_policy)
        self.assertIs(failed_evidence["data"]["passed"], False)
        # Treadle 1 ties shaft 4. With this change every pick raises warp 4.
        self.assertIn({"kind": "warp", "side": "face", "thread": 3, "start": 0, "length": None,
                       "wraps": True, "unbound": True}, failed_evidence["data"]["violations"])
        bad_commit_args = ("--ref", bad["ref"], "--evidence", failed_evidence["artifact_id"])
        failed_commit = self.operation("commit", "bad-commit", *bad_commit_args, error="VALIDATION_FAILED")
        bad_status = self.cli("status", "--operation-id", "bad-commit")["result"]
        self.assertEqual(bad_status["state"], "failed")
        self.assertEqual(bad_status["receipt"], failed_commit)
        replayed_failure = self.operation("commit", "bad-commit", *bad_commit_args, error="VALIDATION_FAILED")
        self.assertEqual(replayed_failure, {**failed_commit, "replayed": True})
        self.assertEqual(self.cli("status", "--operation-id", "bad-commit")["result"], bad_status)
        still_committed = self.cli("inspect", "--draft", original["draft_id"])["result"]
        self.assertEqual(still_committed["ref"], base)
        self.assertEqual(self.source_path.read_bytes(), self.source)

        stale = self.operation("patch", "stale-patch", "--ref", base, "--edits", '{"4":3}')["result"]
        stale_evidence = self.verify("stale-check", stale["ref"], "--max-float", "4")
        self.assertTrue(stale_evidence["data"]["passed"])

        patch_args = ("--ref", base, "--edits", '{"4":4}')
        alternate = self.operation("patch", "alternate", *patch_args)
        candidate = alternate["result"]
        self.assertEqual(candidate["parent_revision"], base)
        replay = self.operation("patch", "alternate", *patch_args)
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["result"]["ref"], candidate["ref"])
        self.operation("patch", "alternate", "--ref", base, "--edits", '{"4":2}',
                       error="OPERATION_ID_CONFLICT")

        original_draft = self.operation("derive", "derive-old", "--ref", base)["result"]
        self.operation("verify", "wrong-drawdown", "--ref", candidate["ref"], "--drawdown",
                       original_draft["artifact_id"], error="ARTIFACT_MISMATCH")
        self.operation("commit", "wrong-evidence", "--ref", candidate["ref"], "--evidence",
                       stale_evidence["artifact_id"], error="EVIDENCE_MISMATCH")

        drawdown = self.operation("derive", "derive-new", "--ref", candidate["ref"])["result"]
        self.assertEqual(drawdown["data"]["matrix"], EDITED_DRAWDOWN)
        evidence = self.verify("good-check", candidate["ref"], "--drawdown", drawdown["artifact_id"],
                               *repeat_policy)
        self.assertTrue(evidence["data"]["passed"])
        commit_args = ("--ref", candidate["ref"], "--evidence", evidence["artifact_id"])
        committed = self.operation("commit", "commit", *commit_args)["result"]
        retried = self.operation("commit", "commit", *commit_args)
        self.assertTrue(retried["replayed"])
        self.assertEqual(retried["result"]["ref"], committed["ref"])
        self.operation("commit", "stale-commit", "--ref", stale["ref"], "--evidence",
                       stale_evidence["artifact_id"], error="STALE_REVISION")
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"],
                         committed["ref"])

        output = self.sandbox / "edited.wif"
        export_args = ("--ref", committed["ref"], "--out", output)
        exported = self.operation("export", "export", *export_args)["result"]
        token = b"4 = 1  ; keep the spacing and this comment"
        self.assertEqual(self.source.count(token), 1)
        expected = self.source.replace(token, b"4 = 4  ; keep the spacing and this comment")
        self.assertEqual(output.read_bytes(), expected)
        self.assertTrue(self.operation("export", "export", *export_args)["replayed"])
        self.operation("export", "second-export", *export_args, error="OUTPUT_EXISTS")
        receipt = self.cli("status", "--operation-id", "export")["result"]
        self.assertEqual(receipt["state"], "succeeded")
        self.assertEqual(receipt["receipt"]["result"], exported)
        self.assertEqual(output.read_bytes(), expected)
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_finite_and_periodic_audit_with_same_drawdown_artifact(self):
        original = self.import_source()
        base = original["ref"]
        drawdown = self.operation("derive", "derive", "--ref", base)["result"]
        artifact_id = drawdown["artifact_id"]
        artifact = self.cli("artifact", "--artifact", artifact_id)["result"]
        self.assertEqual(artifact["artifact_id"], artifact_id)
        self.assertEqual(artifact["data"]["matrix"], ORIGINAL_DRAWDOWN)

        common = ("--drawdown", artifact_id, "--max-float", "2")
        finite = self.verify("finite", base, *common)
        periodic = self.verify("periodic", base, *common, "--periodic-ends", "--periodic-picks")
        self.assertIs(finite["data"]["passed"], True)
        self.assertEqual(finite["data"]["violations"], [])
        self.assertIs(periodic["data"]["passed"], False)
        # Warp 3 at the back and warp 4 on the face both cross the boundary
        # from picks 3 and 4 to pick 1. The diagnostic coordinates are zero-based.
        run = {"kind": "warp", "start": 2, "length": 3, "wraps": True, "unbound": False}
        self.assertCountEqual(
            periodic["data"]["violations"],
            [dict(run, side="back", thread=2), dict(run, side="face", thread=3)],
        )

        report = self.sandbox / "periodic-report.json"
        self.operation("export", "report", "--artifact", periodic["artifact_id"], "--out", report)
        exported_report = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(exported_report, periodic)
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], base)
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_rethread_composes_with_treadling_and_recovers_without_losing_bytes(self):
        # Annotate both target rows so the expected edits can use unique literal bytes.
        source = self.source.replace(b"\r\n", b"\n")
        thread_token = b"3 = 3  ; keep threading comment"
        pick_token = b"2 = 2  ; keep treadling comment"
        source = source.replace(b"[THREADING]\n1=1\n2=2\n3=3", b"[THREADING]\n1=1\n2=2\n" + thread_token)
        source = source.replace(b"[TREADLING]\n1=1\n2=2", b"[TREADLING]\n1=1\n" + pick_token)
        self.source = b"\xef\xbb\xbf" + b"".join(
            line.replace(b"Repeat boundary", "Répétition".encode()) + (b"\r\n" if index % 2 else b"\n")
            for index, line in enumerate(source.splitlines())
        )
        self.source_path.write_bytes(self.source)
        self.assertEqual(self.source.count(thread_token), 1)
        self.assertEqual(self.source.count(pick_token), 1)
        expected = self.source.replace(thread_token, b"3 = 1  ; keep threading comment")
        expected = expected.replace(pick_token, b"2 = 4  ; keep treadling comment")

        original = self.import_source()
        base = original["ref"]
        self.operation("rethread", "bad-end", "--ref", base, "--end", "0", "--shaft", "1",
                       error="INVALID_END")
        self.operation("rethread", "bad-shaft", "--ref", base, "--end", "3", "--shaft", "5",
                       error="INVALID_SHAFT")
        noop = self.operation("rethread", "noop-end", "--ref", base, "--end", "3", "--shaft", "3")["result"]
        self.assertTrue(noop["no_op"])
        self.assertEqual(noop["sha256"], original["sha256"])
        self.assertEqual(noop["changes"], [])
        self.assertEqual(noop["changed_cells"], [])

        rethread_args = ("--ref", base, "--end", "3", "--shaft", "1")
        threaded = self.operation("rethread", "rethread", *rethread_args)["result"]
        self.assertEqual(threaded["input_ref"], base)
        self.assertEqual(threaded["parent_revision"], base)
        self.assertEqual(threaded["changes"], [{"section": "THREADING", "index": 3, "before": 3, "after": 1}])
        self.assertEqual(threaded["changed_cells"], [
            {"pick": 1, "end": 3, "before": 0, "after": 1},
            {"pick": 2, "end": 3, "before": 1, "after": 0},
            {"pick": 4, "end": 3, "before": 0, "after": 1},
        ])

        policy = ("--periodic-ends", "--periodic-picks", "--max-float", "3")
        bad = self.operation("patch", "preferred", "--ref", threaded["ref"], "--edits", '{"2":1}')["result"]
        failed = self.verify("preferred-check", bad["ref"], *policy)
        failed_matrix = self.cli("artifact", "--artifact", failed["data"]["drawdown_artifact"])["result"]
        self.assertEqual(failed_matrix["data"]["matrix"], [[1, 0, 1, 1], [1, 0, 1, 1], [0, 1, 0, 1], [1, 0, 1, 1]])
        self.assertFalse(failed["data"]["passed"])
        # End 4 has four warp-face cells and stays up across every repetition.
        self.assertEqual(failed["data"]["violations"], [
            {"kind": "warp", "side": "face", "thread": 3, "start": 0, "length": None,
             "wraps": True, "unbound": True}
        ])
        self.operation("commit", "reject-preferred", "--ref", bad["ref"], "--evidence",
                       failed["artifact_id"], error="VALIDATION_FAILED")
        current = self.cli("inspect", "--draft", original["draft_id"])["result"]
        self.assertEqual(current["ref"], base)
        self.assertEqual(self.source_path.read_bytes(), self.source)

        alternate = self.operation("patch", "alternate", "--ref", threaded["ref"], "--edits", '{"2":4}')["result"]
        self.assertEqual(alternate["input_ref"], threaded["ref"])
        self.assertEqual(alternate["parent_revision"], base)
        self.assertEqual(alternate["changes"], [{"section": "TREADLING", "index": 2, "before": 2, "after": 4}])
        self.assertEqual(alternate["changed_cells"], [
            {"pick": 2, "end": 1, "before": 0, "after": 1},
            {"pick": 2, "end": 2, "before": 1, "after": 0},
            {"pick": 2, "end": 3, "before": 0, "after": 1},
        ])
        drawdown = self.operation("derive", "alternate-drawdown", "--ref", alternate["ref"])["result"]
        self.assertEqual(drawdown["data"]["matrix"], [[1, 0, 1, 1], [1, 0, 1, 0], [0, 1, 0, 1], [1, 0, 1, 1]])
        self.operation("verify", "wrong-artifact", "--ref", alternate["ref"], "--drawdown",
                       failed_matrix["artifact_id"], *policy, error="ARTIFACT_MISMATCH")
        evidence = self.verify("alternate-check", alternate["ref"], "--drawdown", drawdown["artifact_id"], *policy)
        self.assertTrue(evidence["data"]["passed"])
        self.assertEqual(evidence["sha256"], hashlib.sha256(expected).hexdigest())
        self.operation("commit", "wrong-proof", "--ref", alternate["ref"], "--evidence",
                       failed["artifact_id"], error="EVIDENCE_MISMATCH")
        committed = self.operation("commit", "commit-alternate", "--ref", alternate["ref"], "--evidence",
                                   evidence["artifact_id"])["result"]

        replay = self.operation("rethread", "rethread", *rethread_args)
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["result"], threaded)
        self.operation("rethread", "rethread", "--ref", base, "--end", "3", "--shaft", "2",
                       error="OPERATION_ID_CONFLICT")
        self.operation("patch", "stale-extension", "--ref", threaded["ref"], "--edits", '{"2":2}',
                       error="STALE_REVISION")
        output = self.sandbox / "composed.wif"
        self.operation("export", "export-composed", "--ref", committed["ref"], "--out", output)
        self.assertEqual(output.read_bytes(), expected)
        self.assertEqual(self.source_path.read_bytes(), self.source)
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], committed["ref"])

    def test_compare_edits_respects_approved_values_and_locates_extra_comment(self):
        self.source = self.source.replace(b"\r\n", b"\n")
        self.source_path.write_bytes(self.source)
        expected = self.source.replace(b"2=2\n3=3\n4=4", b"2=2\n3=1\n4=4")
        expected = expected.replace(b"[TREADLING]\n1=1\n2=2", b"[TREADLING]\n1=1\n2=4")
        self.assertEqual(sum(before != after for before, after in zip(self.source, expected)), 2)
        output = self.sandbox / "approved.wif"
        output.write_bytes(expected)
        edits = '[{"section":"THREADING","index":3,"value":1},{"section":"TREADLING","index":2,"value":4}]'
        args = ("compare-edits", "--original", self.source_path, "--exported")
        success = self.cli(*args, output, "--allowed-edits", edits, with_state=False)["result"]
        self.assertTrue(success["matches"])
        self.assertEqual(success["profile"], "preserving-4shaft-v0.1")
        self.assertEqual(success["changes"], [
            {"section": "THREADING", "index": 3, "before": 3, "after": 1},
            {"section": "TREADLING", "index": 2, "before": 2, "after": 4},
        ])
        self.assertEqual(success["original_sha256"], hashlib.sha256(self.source).hexdigest())
        self.assertEqual(success["expected_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual(success["exported_sha256"], success["expected_sha256"])
        self.assertIsNone(success["first_mismatch"])
        self.assertEqual(self.cli(*args, output, "--allowed-edits", edits)["result"], success)
        self.assertFalse(self.state.exists())

        changed = expected.replace(b"keep the spacing", b"Keep the spacing")
        tampered = self.sandbox / "extra-comment.wif"
        tampered.write_bytes(changed)
        mismatch = self.cli(*args, tampered, "--allowed-edits", edits, with_state=False)["result"]
        self.assertFalse(mismatch["matches"])
        self.assertEqual(mismatch["first_mismatch"], {
            "byte_offset": expected.index(b"keep the spacing"), "line": 65, "byte_column": 10,
            "expected_byte": ord("k"), "exported_byte": ord("K"), "coordinate_basis": "expected_export",
        })
        self.assertEqual(mismatch["exported_sha256"], hashlib.sha256(changed).hexdigest())
        missing = self.cli(*args, self.source_path, "--allowed-edits", edits, with_state=False)["result"]
        self.assertFalse(missing["matches"])
        self.assertEqual(missing["first_mismatch"]["expected_byte"], ord("1"))
        self.assertEqual(missing["first_mismatch"]["exported_byte"], ord("3"))
        self.assertEqual(output.read_bytes(), expected)
        self.assertEqual(tampered.read_bytes(), changed)
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_compare_edits_handles_token_width_and_invalid_approvals(self):
        source = self.source.replace(b"\r\n", b"\n")
        source = source.replace(b"[THREADING]\n1=1\n2=2\n3=3", b"[THREADING]\n1=1\n2=2\n3=003")
        self.source_path.write_bytes(b"\xef\xbb\xbf; caf\xc3\xa9\r\n" + source.replace(b"\n", b"\r\n"))
        original = self.source_path.read_bytes()
        expected = original.replace(b"\r\n3=003\r\n", b"\r\n3=1\r\n")
        output = self.sandbox / "shorter-token.wif"
        output.write_bytes(expected)
        args = ("compare-edits", "--original", self.source_path, "--exported")
        edits = '[{"section":"THREADING","index":3,"value":1}]'
        self.assertTrue(self.cli(*args, output, "--allowed-edits", edits, with_state=False)["result"]["matches"])
        noop = self.cli(*args, self.source_path, "--allowed-edits", edits.replace('"value":1', '"value":3'),
                        with_state=False)["result"]
        self.assertTrue(noop["matches"])
        self.assertEqual(noop["changes"], [])

        altered = expected.replace(b"keep the spacing", b"Keep the spacing")
        output.write_bytes(altered)
        result = self.cli(*args, output, "--allowed-edits", edits, with_state=False)["result"]
        self.assertFalse(result["matches"])
        self.assertEqual(result["first_mismatch"], {
            "byte_offset": expected.index(b"keep the spacing"), "line": 66, "byte_column": 10,
            "expected_byte": ord("k"), "exported_byte": ord("K"), "coordinate_basis": "expected_export",
        })
        output.write_bytes(expected + b"\r\n")
        appended = self.cli(*args, output, "--allowed-edits", edits, with_state=False)["result"]["first_mismatch"]
        self.assertEqual(appended["byte_offset"], len(expected))
        self.assertIsNone(appended["expected_byte"])
        self.assertEqual(appended["exported_byte"], 13)
        for approval, code in (
            ('[{"section":"THREADING","index":3,"value":true}]', "INVALID_ALLOWED_EDITS"),
            ('[{"section":"THREADING","index":3,"value":5}]', "INVALID_SHAFT"),
            ('[{"section":"TREADLING","index":5,"value":4}]', "INVALID_PICK"),
            ('[{"section":"THREADING","index":3,"value":1,"value":2}]', "INVALID_ALLOWED_EDITS"),
            (json.dumps(json.loads(edits) * 2), "DUPLICATE_EDIT"),
        ):
            with self.subTest(approval=approval):
                self.cli(*args, output, "--allowed-edits", approval, with_state=False, error=code)
        self.assertEqual(self.source_path.read_bytes(), original)
        self.assertEqual(output.read_bytes(), expected + b"\r\n")
        self.assertFalse(self.state.exists())

    def test_compare_edits_distinguishes_a_matching_pair_bound_to_a_different_source(self):
        source = self.source.replace(b"\r\n", b"\n")
        self.source_path.write_bytes(source)
        approved = source.replace(b"[TREADLING]\n1=1\n2=2", b"[TREADLING]\n1=1\n2=4")
        self.assertNotEqual(approved, source)
        title = b"Title=Repeat boundary synthetic draft"
        other_title = b"Title=Repeat boundary synthetic drafT"
        self.assertEqual(source.count(title), 1)
        files = {
            self.sandbox / "approved.wif": approved,
            self.sandbox / "other-source.wif": source.replace(title, other_title),
            self.sandbox / "other-export.wif": approved.replace(title, other_title),
        }
        for path, raw in files.items():
            path.write_bytes(raw)
        output, other, other_output = files
        edit = {"section": "TREADLING", "index": 2, "value": 4}
        allowed = json.dumps([edit])
        control = self.cli("compare-edits", "--original", self.source_path, "--exported", output,
                           "--allowed-edits", allowed)["result"]
        self.assertTrue(control["matches"])
        substituted = self.cli("compare-edits", "--original", other, "--exported", other_output,
                               "--allowed-edits", allowed)["result"]
        self.assertTrue(substituted["matches"])
        self.assertEqual(substituted["original_sha256"], hashlib.sha256(files[other]).hexdigest())
        self.assertEqual(substituted["exported_sha256"], hashlib.sha256(files[other_output]).hexdigest())
        for key in ("original_sha256", "exported_sha256"):
            self.assertNotEqual(substituted[key], control[key])

        conflicting = json.dumps([edit, {**edit, "value": 1}])
        rejected = self.cli("compare-edits", "--original", self.source_path, "--exported", output,
                            "--allowed-edits", conflicting, error="DUPLICATE_EDIT")
        self.assertEqual(rejected["error"]["details"],
                         {"kind": "invalid", "section": "TREADLING", "index": 2})
        self.assertEqual(self.cli("compare-edits", "--original", self.source_path, "--exported", output,
                                  "--allowed-edits", allowed)["result"], control)
        self.assertEqual(self.source_path.read_bytes(), source)
        for path, raw in files.items():
            self.assertEqual(path.read_bytes(), raw)
        self.assertFalse(self.state.exists())

    def test_noop_keeps_original_bytes_and_unsupported_input_is_rejected(self):
        original = self.import_source()
        candidate = self.operation("patch", "noop", "--ref", original["ref"], "--edits", '{"4":1}')["result"]
        self.assertEqual(candidate["sha256"], hashlib.sha256(self.source).hexdigest())
        evidence = self.verify("noop-check", candidate["ref"], "--max-float", "2")
        committed = self.operation("commit", "noop-commit", "--ref", candidate["ref"], "--evidence",
                                   evidence["artifact_id"])["result"]
        output = self.sandbox / "noop.wif"
        self.operation("export", "noop-export", "--ref", committed["ref"], "--out", output)
        self.assertEqual(output.read_bytes(), self.source)

        unsupported = self.sandbox / "liftplan.wif"
        payload = self.source.replace(b"LIFTPLAN=false", b"LIFTPLAN=true") + b"\n[LIFTPLAN]\n1=1\n"
        unsupported.write_bytes(payload)
        self.operation("import", "unsupported", "--input", unsupported, error="UNSUPPORTED_LIFTPLAN_OR_DUAL")
        status = self.cli("status", "--operation-id", "unsupported")["result"]
        self.assertEqual(status["state"], "failed")
        self.assertEqual(unsupported.read_bytes(), payload)
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_bounded_search_ranks_exhaustive_choices_and_commits_only_selected_edit(self):
        original = self.import_source()
        base = original["ref"]
        threaded = self.operation("rethread", "search-threading", "--ref", base, "--end", 3, "--shaft", 1)["result"]
        ref = threaded["ref"]
        policy = ("--periodic-ends", "--periodic-picks", "--max-float", "3")
        args = ("--ref", ref, "--choices", '{"4":[4,3,2,1],"2":[4,3,2,1],"3":[4,3,2,1]}', *policy)
        actual = self.operation("search", "all-choices", *args)
        result = actual["result"]
        self.assertEqual(result["input_ref"], ref)
        self.assertEqual(result["sha256"], threaded["sha256"])
        self.assertEqual(result["evaluated"], 64)
        self.assertEqual(self.operation("search", "all-choices", *args), {**actual, "replayed": True})
        self.operation("search", "all-choices", *args[:-1], "4", error="OPERATION_ID_CONFLICT")

        # Hand-derived rows after threading end 3 on shaft 1. A doubled lane
        # gives the circular longest run without using the production analyzer.
        rows = ((1, 0, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1), (1, 0, 1, 0))
        start = (2, 3, 1)
        passing, rejected = [], []
        for values in product(range(1, 5), repeat=3):
            edits = {str(pick): after for pick, (before, after) in enumerate(zip(start, values), 2) if before != after}
            longest = repeated_longest([rows[0], *(rows[treadle - 1] for treadle in values)])
            if longest <= 3:
                changed = sum(a != b for before, after in zip(start, values)
                              for a, b in zip(rows[before - 1], rows[after - 1]))
                passing.append(dict(edits=edits, changed_picks=len(edits), changed_cells=changed, longest_float=longest))
            else:
                rejected.append(edits)
        passing.sort(key=lambda choice: (choice["changed_picks"], choice["changed_cells"]))
        self.assertEqual(result["passing"], passing)
        self.assertEqual([item["edits"] for item in result["rejected"]], rejected)

        no_solution = self.operation("search", "only-failing-choice", "--ref", ref, "--choices", '{"2":[1]}', *policy)["result"]
        self.assertEqual(no_solution["passing"], [])
        self.assertEqual(no_solution["rejected"][0]["first_violation"], {
            "kind": "warp", "side": "face", "thread": 3, "start": 0, "length": None, "wraps": True, "unbound": True,
        })
        finite = self.operation("search", "finite-only", "--ref", ref, "--choices", '{"2":[1]}', "--max-float", 4)["result"]
        self.assertEqual(finite["passing"][0]["longest_float"], 4)
        for index, (bad, code) in enumerate((
            ('{"5":[1]}', "INVALID_PICK"), ('{"2":[5]}', "INVALID_TREADLE"),
            ('{"2":[1,1]}', "INVALID_TREADLE_CHOICES"), ('{"2":[1,2,3,4,5]}', "INVALID_TREADLE_CHOICES"),
            ('{"2":[true]}', "INVALID_SEARCH_CHOICES"), ('{"2":[1],"2":[4]}', "DUPLICATE_EDIT"),
            ('{"1":[1],"2":[1],"3":[1],"4":[1]}', "INVALID_SEARCH_SIZE"),
        )):
            with self.subTest(bad=bad):
                self.operation("search", f"bad-search-{index}", "--ref", ref, "--choices", bad, *policy, error=code)
        self.operation("search", "zero-limit", "--ref", ref, "--choices", '{"2":[1]}', "--max-float", 0,
                       error="INVALID_FLOAT_LIMIT")
        with closing(sqlite3.connect(self.state / "workspace.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0], 0)
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], base)

        reviewed = self.operation("search", "example-search", "--ref", ref, "--choices", '{"2":[1,4]}', *policy)["result"]
        self.assertEqual(reviewed["passing"], [{"edits": {"2": 4}, "changed_picks": 1, "changed_cells": 3, "longest_float": 3}])
        chosen = self.operation("patch", "choose", "--ref", reviewed["input_ref"], "--edits",
                                json.dumps(reviewed["passing"][0]["edits"]))["result"]
        proof = self.verify("choose-proof", chosen["ref"], *policy)
        self.assertTrue(proof["data"]["passed"])
        committed = self.operation("commit", "finish-search", "--ref", chosen["ref"], "--evidence", proof["artifact_id"])["result"]
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], committed["ref"])
        self.operation("search", "stale-search", "--ref", ref, "--choices", '{"2":[4]}', *policy, error="STALE_REVISION")
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_search_capability_matches_help_and_both_rejection_forms(self):
        card = self.cli("capabilities", with_state=False)["result"]["commands"]["search"]
        help_result = subprocess.run([self.entrypoint, "search", "--help"], cwd=self.sandbox,
                                     capture_output=True, encoding="utf-8", check=True, timeout=30)
        help_flags = set(re.findall(r"(?m)^[ \t]+(--[a-z-]+)\b", help_result.stdout))
        declared_flags = {flag.split()[0] for flag in card["required"] + card["optional"]}
        self.assertTrue(card["operation_id_required"])
        self.assertEqual(help_flags, declared_flags | {"--operation-id"})
        protection = card["protected_crossings"]
        self.assertIn(protection["option"], card["optional"])

        original = self.import_source()
        branch = self.operation("rethread", "card-thread", "--ref", original["ref"], "--end", 3,
                                "--shaft", 1)["result"]["ref"]
        request = ("--ref", branch, "--choices", '{"2":[1,4]}', "--max-float", "3",
                   "--periodic-ends", "--periodic-picks")
        ordinary = self.operation("search", "card-float", *request)["result"]
        guarded = self.operation("search", "card-protected", *request, "--protect", "[[2,4]]")["result"]
        self.assertEqual(set(ordinary), set(card["result_fields"]))
        self.assertEqual(set(guarded), set(card["result_fields"] + protection["result_fields_when_nonempty"]))
        self.assertEqual(ordinary["passing"], guarded["passing"])
        self.assertEqual(len(ordinary["passing"]), 1)
        self.assertEqual(set(ordinary["passing"][0]), set(card["passing_fields"]))

        variants = card["rejected_variants"]
        self.assertEqual(variants["float_limit"]["fields"], card["rejected_fields"])
        self.assertEqual(variants["protected_crossing_changed"]["fields"], protection["rejection"]["fields"])
        self.assertEqual(variants["protected_crossing_changed"]["match"]["equals"], protection["rejection"]["reason"])
        for name, report in (("float_limit", ordinary), ("protected_crossing_changed", guarded)):
            with self.subTest(variant=name):
                self.assertEqual(len(report["rejected"]), 1)
                row = report["rejected"][0]
                self.assertEqual(set(row), set(variants[name]["fields"]))
                matching = []
                for variant, description in variants.items():
                    match = description["match"]
                    value = row.get(match["pointer"].removeprefix("/"))
                    if "equals" in match:
                        matches = value == match["equals"]
                    else:
                        self.assertEqual(match["type"], "object")
                        matches = isinstance(value, dict)
                    if matches:
                        matching.append(variant)
                self.assertEqual(matching, [name])

    def test_search_protects_crossings_without_updating_draft(self):
        original = self.import_source()
        threaded = self.operation("rethread", "protected-threading", "--ref", original["ref"], "--end", 3,
                                  "--shaft", 1)["result"]
        finite = ("--ref", threaded["ref"], "--choices", '{"2":[4,2,1,3]}', "--max-float", "4")
        unprotected = self.operation("search", "ordinary-ranking", *finite)
        self.assertEqual([entry["edits"] for entry in unprotected["result"]["passing"]],
                         [{}, {"2": 3}, {"2": 4}, {"2": 1}])
        self.assertEqual(self.operation("search", "empty-protection", *finite, "--protect", "[]")["result"],
                         unprotected["result"])
        self.assertEqual(self.operation("search", "ordinary-ranking", *finite, "--protect", "[]"),
                         {**unprotected, "replayed": True})

        periodic = ("--ref", threaded["ref"], "--choices", '{"2":[1,4]}', "--max-float", "3",
                    "--periodic-ends", "--periodic-picks")
        locked = self.operation("search", "protected", *periodic, "--protect", "[[2,3],[2,1],[2,2]]")
        changed = [
            {"pick": 2, "end": 1, "before": 0, "after": 1},
            {"pick": 2, "end": 2, "before": 1, "after": 0},
            {"pick": 2, "end": 3, "before": 0, "after": 1},
        ]
        self.assertEqual(locked["result"]["evaluated"], 2)
        self.assertEqual(locked["result"]["passing"], [])
        self.assertEqual(locked["result"]["protected_crossings"], [[2, 1], [2, 2], [2, 3]])
        self.assertEqual(locked["result"]["protected_index_base"], 1)
        self.assertEqual(locked["result"]["input_ref"], threaded["ref"])
        self.assertEqual(locked["result"]["sha256"], threaded["sha256"])
        self.assertEqual(locked["result"]["rejected"], [
            {"edits": {"2": treadle}, "reason": "protected_crossing_changed", "crossings": changed}
            for treadle in (1, 4)
        ])
        self.assertEqual(self.operation("search", "protected", *periodic, "--protect", "[[2,1],[2,2],[2,3]]"),
                         {**locked, "replayed": True})
        self.operation("search", "protected", *periodic, "--protect", "[[2,4]]", error="OPERATION_ID_CONFLICT")
        partial = self.operation("search", "protected-allow-four", *periodic, "--protect", "[[2,4]]")["result"]
        self.assertEqual(partial["passing"], [{"edits": {"2": 4}, "changed_picks": 1, "changed_cells": 3,
                                              "longest_float": 3}])
        self.assertEqual(partial["rejected"], [{"edits": {"2": 1}, "reason": "protected_crossing_changed",
                                               "crossings": [{"pick": 2, "end": 4, "before": 0, "after": 1}]}])
        for index, (bad, code) in enumerate((
            ("[[2,true]]", "INVALID_PROTECTED_CROSSINGS"),
            ("[[2,5]]", "INVALID_PROTECTED_CROSSING"),
            ("[[0,3]]", "INVALID_PROTECTED_CROSSING"),
            ("[[2,3],[2,3]]", "DUPLICATE_PROTECTED_CROSSING"),
        )):
            with self.subTest(bad=bad):
                self.operation("search", f"bad-protection-{index}", *periodic, "--protect", bad, error=code)
        self.assertEqual(self.cli("status", "--operation-id", "protected")["result"]["receipt"], locked)
        with closing(sqlite3.connect(self.state / "workspace.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0], 0)
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], original["ref"])
        self.assertEqual(self.source_path.read_bytes(), self.source)

    def test_eight_shafts_preserve_colors_metadata_and_untouched_bytes(self):
        self.source = EIGHT_SHAFT.read_bytes()
        self.source_path.write_bytes(self.source)
        original = self.import_source()
        profile = "preserving-8shaft-v0.1"
        self.assertEqual(original["profile"], profile)
        self.operation("rethread", "shaft-outside-profile", "--ref", original["ref"], "--end", 8, "--shaft", 9,
                       error="INVALID_SHAFT")
        untouched = self.sandbox / "unmodified8.wif"
        self.operation("export", "eight-noop", "--ref", original["ref"], "--out", untouched)
        self.assertEqual(untouched.read_bytes(), self.source)
        threaded = self.operation("rethread", "eight-rethread", "--ref", original["ref"], "--end", 8, "--shaft", 7)["result"]
        patched = self.operation("patch", "eight-pick", "--ref", threaded["ref"], "--edits", '{"2":3}')["result"]
        self.assertEqual(patched["profile"], profile)
        drawdown = self.operation("derive", "eight-drawdown", "--ref", patched["ref"])["result"]
        rows = ("11110000", "00111100", "00111100", "00011111", "00001111", "10000111", "11000011", "11100000")
        matrix = [list(map(int, row)) for row in rows]
        self.assertEqual(drawdown["data"]["matrix"], matrix)
        self.assertEqual(repeated_longest(matrix), 5)
        evidence = self.verify("eight-proof", patched["ref"], "--drawdown", drawdown["artifact_id"],
                               "--periodic-ends", "--periodic-picks", "--max-float", 5)
        self.assertTrue(evidence["data"]["passed"])
        self.assertEqual(max(run["length"] for run in evidence["data"]["runs"]), 5)
        commit = self.operation("commit", "eight-commit", "--ref", patched["ref"], "--evidence", evidence["artifact_id"])["result"]
        self.assertEqual(commit["profile"], profile)
        exported = self.sandbox / "edited8.wif"
        self.operation("export", "eight-export", "--ref", commit["ref"], "--out", exported)
        expected = self.source.replace(b"8 = 8  ; warp assignment", b"8 = 7  ; warp assignment")
        expected = expected.replace(b"2 = 2  ; pick assignment", b"2 = 3  ; pick assignment")
        self.assertEqual(exported.read_bytes(), expected)
        self.assertEqual(sum(a != b for a, b in zip(self.source, expected)), 2)
        self.assertEqual(self.source_path.read_bytes(), self.source)
        domain = self.cli("inspect", "--input", exported)["result"]["domain"]
        self.assertEqual(domain["warp_colors"], [1, 1, 1, 3, 1, 1, 1, 3])
        self.assertEqual(domain["weft_colors"], [2, 3, 2, 2, 2, 2, 2, 2])

        database = self.state / "workspace.sqlite3"
        state_before = database.read_bytes()
        comparison = self.cli(
            "compare-edits", "--original", self.source_path, "--exported", exported,
            "--allowed-edits", '[{"section":"THREADING","index":8,"value":7},{"section":"TREADLING","index":2,"value":3}]',
        )["result"]
        self.assertTrue(comparison["matches"])
        self.assertEqual(comparison["profile"], profile)
        self.assertEqual(comparison["original_sha256"], original["sha256"])
        self.assertEqual(comparison["exported_sha256"], commit["sha256"])
        self.assertEqual(database.read_bytes(), state_before)

        for index, (previous, invalid, code) in enumerate((
            (b"Shafts=8", b"Shafts=6", "UNSUPPORTED_SHAFT_COUNT"),
            (b"Treadles=8", b"Treadles=9", "VALUE_OUT_OF_RANGE"),
            (b"Developers=Agent Domain Platforms contributors", b"; omitted header", "MISSING_FIELD"),
        )):
            payload = self.source.replace(previous, invalid)
            self.assertNotEqual(payload, self.source)
            invalid_path = self.sandbox / f"invalid8-{index}.wif"
            invalid_path.write_bytes(payload)
            self.operation("import", f"reject8-{index}", "--input", invalid_path, error=code)
            self.assertEqual(invalid_path.read_bytes(), payload)
        self.assertEqual(self.cli("inspect", "--draft", original["draft_id"])["result"]["ref"], commit["ref"])

    def test_retry_recovers_when_process_exits_after_publishing(self):
        original = self.import_source()
        revision = original["ref"]
        for index, internal_name in enumerate(("workspace.sqlite3", "WORKSPACE.SQLITE3-JOURNAL")):
            self.operation("export", f"private-file-{index}", "--ref", revision, "--out",
                           self.state / internal_name, error="RESERVED_OUTPUT_PATH")

        output = self.sandbox / "response-lost.wif"
        export_args = ("--ref", revision, "--out", output)
        # Inject only in the child process. Production exposes no failure switch.
        after_link_exit = """
import os
import sys
from agent_domain_weaving.cli import main
from agent_domain_weaving.state import Workspace

publish = Workspace._publish

def publish_then_exit(stage, destination, payload):
    publish(stage, destination, payload)
    os._exit(85)

Workspace._publish = staticmethod(publish_then_exit)
raise SystemExit(main(sys.argv[1:]))
"""
        child = subprocess.run(
            [sys.executable, "-B", "-c", after_link_exit, "--state", str(self.state),
             "export", "--operation-id", "lost-response", *map(str, export_args)],
            cwd=self.sandbox,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        self.assertEqual(child.returncode, 85, f"{child.stdout!r} {child.stderr!r}")
        pending = self.cli("status", "--operation-id", "lost-response")["result"]
        self.assertEqual(pending["state"], "pending")
        self.assertIsNone(pending["receipt"])
        self.assertEqual(output.read_bytes(), self.source)
        before_retry = output.stat()
        staged = list(self.sandbox.glob(".adp-weaving-*.stage"))
        self.assertEqual(len(staged), 1)
        self.assertTrue(staged[0].samefile(output))

        retried = self.operation("export", "lost-response", *export_args)
        self.assertTrue(retried["replayed"])
        completed = self.cli("status", "--operation-id", "lost-response")["result"]
        self.assertEqual(completed["state"], "succeeded")
        self.assertEqual(completed["receipt"]["result"], retried["result"])
        self.assertFalse(staged[0].exists())
        self.assertEqual(output.stat().st_ino, before_retry.st_ino)
        self.assertEqual(output.stat().st_mtime_ns, before_retry.st_mtime_ns)
        self.assertEqual(output.read_bytes(), self.source)


if __name__ == "__main__":
    unittest.main()
