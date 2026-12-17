# SPDX-License-Identifier: Apache-2.0
"""Tests of the common example runner. These use no network or package install."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import try_workflow as runner
import workflow_report as report


class LocalReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "do-not-print-path.json"

    def run_tool(self, *args, ok=True):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = report.main(list(args))
        self.assertEqual(status, 0 if ok else 1)
        self.assertNotIn("do-not-print", out.getvalue() + err.getvalue())
        return json.loads(out.getvalue() if ok else err.getvalue())

    def test_report_only_emits_fixed_fields(self):
        sample = {"ok": True, "version": report.RULES["lighting"]["version"], "schema_version": 1,
                  "revision": "revision:" + "a" * 64, "rows": 3, "sha256": "b" * 64,
                  "note": "do-not-print-body", "user": {"file": str(self.file)}}
        self.file.write_text(json.dumps(sample), encoding="utf-8")
        outcome = self.run_tool("lighting", "--response", str(self.file), "--origin", "community",
                                "--channel", "reddit", "--input-kind", "own")
        self.assertEqual(outcome["evidence"], "self_report")
        self.assertIn("channel=reddit", outcome["summary"])
        self.assertNotIn(sample["sha256"], json.dumps(outcome))
        self.assertNotIn(sample["revision"], json.dumps(outcome))
        self.assertEqual(outcome["status"], "response_match")
        for key, value in (("ok", 1), ("rows", False), ("rows", 0), ("version", "old"),
                           ("revision", "revision:abc"), ("error", "do-not-print-error")):
            self.file.write_text(json.dumps({**sample, key: value}), encoding="utf-8")
            self.run_tool("lighting", "--response", str(self.file), ok=False)

    def test_failed_reads_never_echo_input(self):
        self.run_tool("quilting", "--response", str(self.file), ok=False)
        for text in ('{"valid":false,"valid":true}', "NaN", "1e9999", "[]", "0",
                     "do-not-print-body", " " * (report.LIMIT + 1)):
            self.file.write_text(text, encoding="utf-8")
            self.run_tool("quilting", "--response", str(self.file), ok=False)
        with self.assertRaises(ValueError):
            report.unique_fields([("ok", False), ("ok", True)])
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            report.main(["lighting", "--blocker", "do-not-print-secret"])
        self.assertNotIn("do-not-print", err.getvalue())

    def test_supported_steps_are_versioned_and_non_executing(self):
        items = runner.platforms()
        self.assertEqual(set(items), set(report.RULES))
        for name, item in items.items():
            step = self.run_tool(name, "--describe")
            self.assertEqual(step["reference_version"], item["version"])
            self.assertIn(step["operation"], {"verify", "verify-csv", "export", "validate", "verify-export"})
            blocked = self.run_tool(name, "--blocker", "install")
            self.assertEqual(blocked["status"], "reported_blocker")
            self.assertNotIn("operation", blocked)
            self.assertEqual(blocked["origin"], "unknown")
            self.assertEqual(blocked["input_kind"], "unknown")

    def test_no_domain_accepts_generic_status_or_failed_validation(self):
        for name in report.RULES:
            with self.assertRaises(ValueError):
                report.check_response(name, {"ok": True, "valid": True})
        value = {"artifact": "artifact_" + "f" * 64, "revision": "revision_" + "a" * 64,
                 "valid": True}
        report.check_response("quilting", value)
        for flag in (False, 1, "true", None):
            with self.assertRaises(ValueError):
                report.check_response("quilting", {**value, "valid": flag})
        with self.assertRaises(ValueError):
            report.check_response("quilting", {**value, "error": {"code": "invalid"}})


class SummaryTests(unittest.TestCase):
    def test_bundled_results_stay_local_and_domain_specific(self):
        with mock.patch.object(runner, "urlopen", side_effect=AssertionError("unexpected HTTP")), \
                mock.patch.object(runner, "install", side_effect=AssertionError("unexpected install")):
            for name, item in runner.platforms().items():
                with self.subTest(domain=name):
                    folder = runner.EXAMPLES / name / "sample"
                    result = runner.safe_summary(item, folder)
                    self.assertEqual(result["input_kind"], "synthetic")
                    self.assertEqual(result["files_matched"], len(json.loads(
                        (folder / runner.RECEIPT).read_text(encoding="utf-8"))["artifacts"]))
                    self.assertNotIn(str(folder), json.dumps(result))

    def test_receipt_free_text_and_local_names_are_never_forwarded(self):
        item = runner.platforms()["subtitles"]
        with tempfile.TemporaryDirectory() as tmp:
            marker = "private-detail-911"
            folder = Path(tmp) / marker
            shutil.copytree(runner.EXAMPLES / "subtitles" / "sample", folder)
            path = folder / runner.RECEIPT
            receipt = json.loads(path.read_text(encoding="utf-8"))
            receipt["after"]["ko_6_text"] = marker
            receipt["untrusted"] = {"url": "https://example.org/" + marker}
            path.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertNotIn(marker, json.dumps(runner.safe_summary(item, folder)))
            for field, value in (("checks", {marker: True}), ("input_kind", "production"),
                                 ("artifacts", ["../" + marker]), ("package_source", marker)):
                path.write_text(json.dumps({**receipt, field: value}), encoding="utf-8")
                with self.assertRaises(runner.ExampleError):
                    runner.safe_summary(item, folder)
            path.write_text(json.dumps(receipt), encoding="utf-8")
            (folder / receipt["artifacts"][0]).write_bytes(b"modified")
            with self.assertRaises(runner.ExampleError):
                runner.safe_summary(item, folder)

    def test_missing_report_cannot_echo_a_private_folder(self):
        error = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(error):
            folder = str(Path(tmp) / "do-not-share")
            with mock.patch.object(sys, "argv", ["try_workflow.py", "weaving", "--summary", folder]):
                self.assertEqual(runner.main(), 1)
        self.assertNotIn("do-not-share", error.getvalue())
        self.assertFalse(json.loads(error.getvalue())["ok"])


class TrialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.item = runner.platforms()["subtitles"]
        self.receipt = {
            "domain": "subtitles", "version": self.item["version"], "ok": True,
            "before": {"boundary_count": 6}, "after": {"boundary_count": 0},
            "checks": {"readback": True}, "artifacts": ["report.txt"],
        }
        (self.root / "report.txt").write_bytes(b"original\n")

    def test_plan_covers_every_published_driver_and_calls_no_installer(self):
        with mock.patch.object(runner, "provision") as provision:
            for key, item in runner.platforms().items():
                with self.subTest(domain=key):
                    with mock.patch.object(sys, "argv", ["try_workflow.py", key, "--plan"]):
                        stream = io.StringIO()
                        with contextlib.redirect_stdout(stream):
                            self.assertEqual(runner.main(), 0)
                        plan = json.loads(stream.getvalue())
                    self.assertEqual(plan["version"], item["version"])
                    self.assertEqual(plan["domain"], key)
                    self.assertFalse(plan["uploads"])
                    self.assertTrue((runner.ROOT / plan["example"]).is_file())
                    self.assertTrue((runner.EXAMPLES / key / "run.py").is_file())
            provision.assert_not_called()

    def test_committed_samples_match_their_archive_and_file_digests(self):
        for domain, item in runner.platforms().items():
            with self.subTest(domain=domain):
                sample = runner.EXAMPLES / domain / "sample"
                saved = json.loads((sample / runner.RECEIPT).read_text(encoding="utf-8"))
                self.assertEqual(saved["input_kind"], "synthetic")
                self.assertEqual(saved["package_source"], item["release_assets"][0]["sha256"])
                self.assertTrue(runner.verify(item, sample)["verified"])
                paths = {p.relative_to(sample).as_posix() for p in sample.rglob("*") if p.is_file()}
                self.assertEqual(paths, {runner.RECEIPT, *saved["artifacts"]})

    def test_invalid_archive_is_rejected_before_install(self):
        with mock.patch.object(runner, "install") as install:
            entry = self.item["release_assets"][0]
            (self.root / entry["filename"]).write_bytes(b"0" * entry["size_bytes"])
            with self.assertRaisesRegex(runner.ExampleError, "SHA-256"):
                with runner.provision(self.item, None, self.root):
                    self.fail("A corrupt archive was accepted")
            install.assert_not_called()

    def test_existing_output_is_refused_before_setup(self):
        with mock.patch.object(runner, "provision") as provision:
            with self.assertRaisesRegex(runner.ExampleError, "already exists"):
                runner.execute(self.item, self.root)
            provision.assert_not_called()
        self.assertEqual((self.root / "report.txt").read_bytes(), b"original\n")

    def test_invalid_reports_do_not_create_evidence(self):
        for override in (
            {"ok": False}, {"domain": "lighting"}, {"version": "previous"},
            {"checks": {}}, {"checks": {"success": 1}}, {"before": {}},
            {"artifacts": []}, {"artifacts": ["report.txt", "report.txt"]},
            {"artifacts": ["../report.txt"]}, {"artifacts": ["C:\\work\\report.txt"]},
            {"artifacts": [runner.RECEIPT]}, {"artifacts": ["missing.txt"]},
        ):
            with self.subTest(override=override), self.assertRaises(runner.ExampleError):
                runner.checked_files(self.root, self.receipt | override, self.item)

    def test_verify_needs_no_installer_and_rejects_changed_bytes(self):
        self.receipt["sha256"] = runner.checked_files(self.root, self.receipt, self.item)
        (self.root / runner.RECEIPT).write_text(json.dumps(self.receipt), encoding="utf-8")
        with mock.patch.object(runner, "provision") as provision:
            self.assertTrue(runner.verify(self.item, self.root)["verified"])
            (self.root / "report.txt").write_bytes(b"changed\n")
            with self.assertRaisesRegex(runner.ExampleError, "differ"):
                runner.verify(self.item, self.root)
            provision.assert_not_called()

    def test_symlink_to_an_external_artifact_is_not_read(self):
        sub = self.root / "output"
        sub.mkdir()
        try:
            (sub / "report.txt").symlink_to(self.root / "report.txt")
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaises(runner.ExampleError):
            runner.checked_files(sub, self.receipt, self.item)


if __name__ == "__main__":
    unittest.main()
