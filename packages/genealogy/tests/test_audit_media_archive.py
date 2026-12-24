import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
with patch.object(sys, "path", [str(EXAMPLES), *sys.path]):
    EXAMPLE = runpy.run_path(str(EXAMPLES / "audit_media_archive.py"))

CLI = [sys.executable, "-B", "-m", "adp_genealogy.cli"]


class ArchiveExampleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "demo"
        with patch.object(sys, "path", [str(EXAMPLES), *sys.path]):
            EXAMPLE["make_fixture"](self.root)
        self.ged = self.root / "tree.ged"
        self.source = self.root / "source"
        self.archive = self.root / "archive"

    def compare(self, archive=None):
        return EXAMPLE["compare"](CLI, self.ged, self.source, archive or self.archive)

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_copy_counts_distinguish_reference_contexts_from_archive_matches(self):
        self.ged.write_bytes(self.ged.read_bytes().replace(
            b"0 TRLR", b"0 @E@ OBJE\n1 FILE media/shared.png\n2 FORM image/png\n0 TRLR",
        ))
        before = self.snapshot()
        result = self.compare()
        self.assertEqual(self.compare(), result)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result["status"], "findings")
        self.assertEqual(result["counts"], {
            "multiple_copies": 2, "one_copy": 1, "not_found_in_scanned_files": 1, "no_source_digest": 1,
        })
        rows = {row["slot"]: row for row in result["slots"]}
        shared = rows["@A@/FILE[1]"]
        self.assertEqual(shared["slots_sharing_source_path"], ["@A@/FILE[1]", "@E@/FILE[1]"])
        self.assertEqual([link["path"] for link in shared["attachments"]],
                         [["INDI", "OBJE"], ["INDI", "EVEN", "OBJE"]])
        self.assertEqual(shared["archive_copies"], ["copies/shared-one.png", "other/shared-two.png"])
        self.assertEqual(shared["same_filename_different_digest"], ["other/shared.png"])
        self.assertEqual(rows["@D@/FILE[1]"]["archive_copies"], [])
        self.assertEqual(rows["@D@/FILE[1]"]["same_filename_different_digest"], [])

    def test_empty_source_evidence_and_unsafe_relative_payload_do_not_match(self):
        self.ged.write_bytes(self.ged.read_bytes().replace(
            b"media/shared.png", b"../archive/copies/shared-one.png",
        ))
        empty = self.root / "empty-media"
        empty.mkdir()
        result = EXAMPLE["compare"](CLI, self.ged, empty, self.archive)
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["counts"], {"no_source_digest": 4})
        self.assertIsNone(result["slots"][0]["source_path"])
        self.assertTrue(all(row["archive_copies"] == [] for row in result["slots"]))
        with self.assertRaisesRegex(ValueError, "separate"):
            self.compare(archive=self.source)

    def test_archive_link_to_outside_root_is_excluded_and_root_link_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "candidate.png").write_bytes((self.source / "media/absent.png").read_bytes())
        link = self.archive / "link"
        if os.name == "nt":
            result = subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True,
            )
            if result.returncode:
                self.skipTest("The host could not create a junction")
        else:
            link.symlink_to(outside, target_is_directory=True)
        result = self.compare()
        self.assertIn("link", result["archive_excluded_entries"])
        absent = next(row for row in result["slots"] if row["slot"] == "@C@/FILE[1]")
        self.assertEqual(absent["status"], "not_found_in_scanned_files")
        with self.assertRaisesRegex(ValueError, "link or reparse point"):
            self.compare(archive=link)
