import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from adp_photo.reconcile import MAPPING, capture


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "review-renamed-exports.py"
HEADER = "session_id,filename,selection_id,asset_id,jpeg,raw\n"
CAM_A = "A,Portrait-07.jpg,proof7,asset42,A/proofs/DSC_0042.jpg,A/raw/DSC_0042.nef\n"
CAM_B = "B,Portrait-07.jpg,proof8,asset42,B/proofs/DSC_0042.jpg,B/raw/DSC_0042.nef\n"


class RenamedExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.names = self.root / "names.csv"
        self.ledger = self.root / "ledger.csv"
        self.names.write_text("session_id,filename\nA,Portrait-07.jpg\n", encoding="utf-8")
        self.ledger.write_text(HEADER + CAM_A + CAM_B, encoding="utf-8")

    def run_example(self, expected, *arguments):
        before = {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        command = arguments or ("--selections", "names.csv", "--ledger", "ledger.csv")
        process = subprocess.run([sys.executable, "-I", "-S", "-B", str(EXAMPLE), *command],
                                 cwd=self.root, capture_output=True, text=True, timeout=15)
        self.assertEqual(process.returncode, expected, (process.stdout, process.stderr))
        self.assertEqual(process.stderr, "")
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()})
        return json.loads(process.stdout)

    def test_two_sessions_and_composable_review_input(self):
        self.names.write_bytes(b"\xef\xbb\xbfsession_id,filename\r\nA,Portrait-07.jpg\r\nB,Portrait-07.jpg\r\n")
        result = self.run_example(0)
        self.assertEqual(self.run_example(0), result)
        self.assertEqual(result["counts"], {"unique": 2})
        reviewed = result["review_mapping"]
        self.assertEqual([row["raw"] for row in reviewed], ["A/raw/DSC_0042.nef", "B/raw/DSC_0042.nef"])

        # Simulate a reviewer confirming the supplied proof and RAW paths.
        for row in reviewed:
            for key in ("jpeg", "raw"):
                path = self.root / row[key]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"Synthetic " + row["session_id"].encode())
        with (self.root / "mapping.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=MAPPING)
            writer.writeheader()
            writer.writerows(reviewed)
        (self.root / "before.csv").write_text("session_id,selection_id\n")
        (self.root / "after.csv").write_text("session_id,selection_id\nA,proof7\nB,proof8\n")
        (self.root / "xmp.csv").write_text("session_id,asset_id,xmp\n")
        state = capture(self.root, {name: f"{name}.csv" for name in ("before", "after", "mapping", "xmp")})
        self.assertEqual(len(state["delta"]["added"]), 2)
        self.assertEqual(state["delta"]["unresolved"], [])

    def test_demo_and_matching_stem_without_evidence(self):
        report = self.run_example(1, "--demo")
        self.assertEqual(report["counts"], {"unique": 2, "ambiguous": 1, "no_evidence": 1})
        self.assertIsNone(report["review_mapping"])
        self.assertEqual(len(report["rows"][2]["candidates"]), 2)
        self.names.write_text("session_id,filename\nB,DSC_0042.jpg\nC,Portrait-07.jpg\n")
        self.assertEqual(self.run_example(1)["counts"], {"no_evidence": 2})

    def test_multiple_claims_stop_the_entire_list(self):
        self.names.write_text("session_id,filename\nA,Portrait-07.jpg\nA,New-alias.jpg\n")
        self.ledger.write_text(HEADER + CAM_A + CAM_A.replace("Portrait-07.jpg,proof7", "New-alias.jpg,alias"))
        report = self.run_example(1)
        self.assertEqual(report["counts"], {"conflict": 2})
        self.assertIsNone(report["review_mapping"])

    def test_contradictory_and_unsafe_evidence_is_rejected(self):
        for other, reason in (
            (CAM_A, "invalid_or_duplicate_row"),
            (CAM_A.replace("0042.nef", "0099.nef"), "conflicting_asset"),
            (CAM_A.replace("asset42", "asset43"), "conflicting_owner"),
            (CAM_A.replace("asset42", "asset43").replace("0042", "0099"), "conflicting_alias"),
            (CAM_A.replace("A/raw/", "../"), "unsafe_reference"),
            (CAM_A.replace("A/raw/", "C:/"), "unsafe_reference"),
            (CAM_A.replace("A/raw/", "A/proofs/DSC_0042.jpg/").replace("asset42", "asset98")
             .replace("A/proofs/DSC_0042.jpg,", "A/proofs/DSC_0098.jpg,"), "media_directory_conflict"),
            (CAM_A.replace("A/raw/", "A/RAW/").replace("0042", "0098").replace("asset42", "asset98"),
             "path_case_conflict"),
            (CAM_A.replace("0042.nef", "0042.txt"), "unsupported_extension"),
        ):
            with self.subTest(reason=reason):
                self.ledger.write_text(HEADER + CAM_A + other)
                self.assertEqual(self.run_example(2)["error"], reason)

    def test_malformed_or_unsafe_list_has_no_usable_result(self):
        for name in ("../outside.jpg", "A/export.jpg", "CON.jpg", "export.png", ""):
            with self.subTest(name=name):
                self.names.write_text(f"session_id,filename\nA,{name}\n")
                result = self.run_example(2)
                self.assertFalse(result["ok"])
                self.assertNotIn("review_mapping", result)
        self.assertEqual(self.run_example(2, "--demo", "--ledger", "ledger.csv")["error"], "invalid_arguments")
        self.assertEqual(self.run_example(2, "--ledger", "ledger.csv", "--selections", "../other.csv")["error"],
                         "unsafe_csv_path")


if __name__ == "__main__":
    unittest.main()
