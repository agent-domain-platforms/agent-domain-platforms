import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
with patch.object(sys, "path", [str(EXAMPLES), *sys.path]):
    EXAMPLE = runpy.run_path(str(EXAMPLES / "capture_premerge_baselines.py"))

CLI = [sys.executable, "-B", "-m", "adp_genealogy.cli"]


def input_bytes(folder):
    return {file.relative_to(folder): file.read_bytes()
            for file in folder.rglob("*") if file.is_file()}


class PremergeExampleTests(unittest.TestCase):
    def test_same_slot_and_path_keep_per_source_digests_and_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "inputs"
            sources = EXAMPLE["make_sources"](folder)
            original = input_bytes(folder)
            report = EXAMPLE["capture_baselines"](CLI, sources)
            self.assertEqual(report["status"], "complete")
            first, second = report["sources"]
            self.assertEqual([first["source"], second["source"]], ["source-1", "source-2"])
            self.assertNotEqual(first["baseline"]["id"], second["baseline"]["id"])
            left, right = [row["baseline"]["references"]["@M@/FILE[1]"] for row in (first, second)]
            self.assertEqual(left["payload"], right["payload"])
            self.assertNotEqual(left["sha256"], right["sha256"])
            self.assertEqual(left["attachments"][0]["record"], right["attachments"][0]["record"])
            self.assertEqual(left["attachments"][0]["path"], ["INDI", "OBJE"])
            self.assertEqual(right["attachments"][0]["path"], ["INDI", "EVEN", "OBJE"])
            self.assertEqual(input_bytes(folder), original)

    def test_middle_failure_is_incomplete_and_preserves_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "inputs"
            sources = EXAMPLE["make_sources"](folder)
            bad_ged = sources[1][1]
            bad_ged.write_bytes(bad_ged.read_bytes().replace(b"7.0", b"5.5.1"))
            sources.append(("source-3", *sources[0][1:]))
            original = input_bytes(folder)
            report = EXAMPLE["capture_baselines"](CLI, sources)
            self.assertEqual(report["status"], "incomplete")
            first, bad, last = report["sources"]
            self.assertEqual(first["status"], "captured")
            self.assertEqual(bad, {"source": "source-2", "status": "failed",
                                   "reason": "baseline_command_failed", "exit_code": 2})
            self.assertEqual(last, {"source": "source-3", "status": "not_attempted"})
            self.assertEqual(input_bytes(folder), original)
