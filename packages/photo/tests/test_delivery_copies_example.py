import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


EXAMPLE = Path(__file__).resolve().parents[1] / "examples/check-delivery-copies.py"


class DeliveryCopiesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.first = self.root / "private-first" / "delivery.jpg"
        self.second = self.root / "private-second" / "delivery.jpg"
        self.approved = b"approved synthetic bytes"
        self.expected = hashlib.sha256(self.approved).hexdigest()
        for file in (self.first, self.second):
            file.parent.mkdir()
            file.write_bytes(self.approved)

    def cli(self, *args, expected):
        env = dict(os.environ, TMP=str(self.root), TEMP=str(self.root), TMPDIR=str(self.root))
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", str(EXAMPLE), *map(str, args)],
                              env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, expected, (proc.stdout, proc.stderr))
        self.assertEqual(proc.stderr, "")
        for private in ("private-first", "private-second", "delivery.jpg", "approved synthetic bytes"):
            self.assertNotIn(private, proc.stdout)
        return json.loads(proc.stdout)

    def check(self, expected, *, second=None, approval=None):
        return self.cli("--approved-sha256", approval or self.expected, "--first", self.first,
                        "--second", second or self.second, expected=expected)

    def test_same_name_distinct_files_match_and_retry_preserves_inputs(self):
        before = {file: (file.read_bytes(), file.stat().st_mtime_ns) for file in (self.first, self.second)}
        result = self.check(0, approval=self.expected.upper())
        self.assertEqual(result, {"ok": True, "status": "both_match", "equal_to_each_other": True,
                                  "copies": {"first": "match", "second": "match"}})
        self.assertEqual(self.check(0), result)
        self.assertEqual({file: (file.read_bytes(), file.stat().st_mtime_ns) for file in before}, before)

    def test_missing_and_changed_second_copy_preserve_first(self):
        self.second.unlink()
        missing = self.check(1)
        self.assertEqual(missing["copies"], {"first": "match", "second": "missing"})
        self.assertIsNone(missing["equal_to_each_other"])
        self.second.write_bytes(b"different bytes")
        changed = self.check(1)
        self.assertEqual(changed["copies"], {"first": "match", "second": "hash_mismatch"})
        self.assertFalse(changed["equal_to_each_other"])
        self.assertEqual(self.first.read_bytes(), self.approved)

    def test_same_file_and_bad_inputs_do_not_pass(self):
        self.assertEqual(self.check(2, second=self.first)["status"], "same_file")
        self.assertEqual(self.check(2, approval="Z" * 64)["status"], "invalid_hash")
        self.assertEqual(self.check(1, second=self.second.parent)["copies"]["second"], "not_regular_file")
        self.assertEqual(self.cli("--demo", "--first", self.first, expected=2)["status"], "invalid_arguments")
        self.assertEqual(self.cli(str(self.first), expected=2)["status"], "invalid_arguments")

    def test_hard_link_is_detected_as_one_file(self):
        alias = self.second.parent / "alias"
        try:
            alias.hardlink_to(self.first)
        except OSError as exc:
            self.skipTest(f"Hard links unavailable ({exc.errno})")
        self.assertEqual(self.check(2, second=alias)["status"], "same_file")

    def test_read_failure_cannot_pass(self):
        spec = importlib.util.spec_from_file_location("check_delivery_copies", EXAMPLE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module.hashlib, "file_digest", side_effect=PermissionError("private source")):
            exit_code, result = module.compare(self.expected, self.first, self.second)
        self.assertEqual(exit_code, 1)
        self.assertEqual(result["copies"], {"first": "unreadable", "second": "unreadable"})
        self.assertIsNone(result["equal_to_each_other"])

    def test_demo_distinguishes_identical_wrong_copies_and_cleans_tmp(self):
        before = set(self.root.iterdir())
        result = self.cli("--demo", expected=1)
        self.assertEqual(result, {"ok": False, "status": "both_same_wrong", "equal_to_each_other": True,
                                  "copies": {"first": "hash_mismatch", "second": "hash_mismatch"}})
        self.assertEqual(set(self.root.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
