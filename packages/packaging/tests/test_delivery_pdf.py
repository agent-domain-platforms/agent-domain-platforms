# SPDX-License-Identifier: Apache-2.0
"""Exercise the standalone byte checker without installing the label package."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "check_delivery_pdf.py"


class DeliveryPdfChecks(unittest.TestCase):
    def invoke(self, *args):
        process = subprocess.run([sys.executable, "-I", "-S", "-B", str(EXAMPLE), *map(str, args)],
                                 capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(process.stderr, "")
        return process.returncode, json.loads(process.stdout)

    def test_same_name_swap_restore_and_retry_leave_files_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("approved-a", "approved-b", "received"):
                (root / name).mkdir()
            approved_a, approved_b, delivery = (root / p / "print.pdf" for p in ("approved-a", "approved-b", "received"))
            # The command hashes bytes without parsing file contents.
            approved_a.write_bytes(b"SKU A example bytes")
            approved_b.write_bytes(b"SKU B example bytes")
            digest_a = sha256(approved_a.read_bytes()).hexdigest()
            digest_b = sha256(approved_b.read_bytes()).hexdigest()
            approval_snapshot = {p: p.read_bytes() for p in (approved_a, approved_b)}
            args = ("--approved-sha256", digest_a.upper(), "--delivery", delivery)
            filenames = sorted(root.rglob("*"))
            for approved, expected_exit, expected_status, actual in (
                (approved_a, 0, "match", digest_a), (approved_b, 1, "mismatch", digest_b),
                (approved_a, 0, "match", digest_a),
            ):
                with self.subTest(status=expected_status, sku=approved.parent.name):
                    delivery.write_bytes(approved.read_bytes())
                    before = (delivery.read_bytes(), delivery.stat().st_mtime_ns)
                    expected = {"status": expected_status, "expected_sha256": digest_a, "actual_sha256": actual}
                    self.assertEqual(self.invoke(*args), (expected_exit, expected))
                    self.assertEqual(self.invoke(*args), (expected_exit, expected))
                    self.assertEqual((delivery.read_bytes(), delivery.stat().st_mtime_ns), before)
            self.assertEqual({p: p.read_bytes() for p in approval_snapshot}, approval_snapshot)
            self.assertEqual(sorted(root.rglob("*")), sorted([*filenames, delivery]))

    def test_invalid_digest_missing_path_and_non_file_have_separate_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for expected, path, code, status in (
                ("a" * 63, root / "missing.pdf", 2, "invalid_hash"),
                ("g" * 64, root / "missing.pdf", 2, "invalid_hash"),
                ("a" * 64, root / "missing.pdf", 3, "missing"),
                ("a" * 64, root, 4, "read_error"),
            ):
                with self.subTest(status=status):
                    result, body = self.invoke("--approved-sha256", expected, "--delivery", path)
                    self.assertEqual((result, body["status"]), (code, status))
                    self.assertIsNone(body["actual_sha256"])
            code, body = self.invoke("--delivery", root / "missing.pdf")
            self.assertEqual((code, body["status"]), (2, "invalid_arguments"))
            self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
