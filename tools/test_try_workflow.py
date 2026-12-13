# SPDX-License-Identifier: Apache-2.0
"""Tests of the common example runner. These use no network or package install."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import try_workflow as runner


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
