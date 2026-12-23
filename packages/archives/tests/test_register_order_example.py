import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SCRIPT = "check-register-order.py"
REGISTER = "register-order-expected.csv"
INTAKE = "register-order-intake.csv"
INTAKE_HEADER = "scan_id,page_id,kind,file\n"


class RegisterOrderExampleTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in (SCRIPT, REGISTER, INTAKE):
            shutil.copyfile(EXAMPLES / name, self.root / name)

    def run_example(self, exit_code=0):
        before = {path.name: path.read_bytes() for path in self.root.iterdir()}
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", SCRIPT, REGISTER, INTAKE],
            cwd=self.root, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(process.returncode, exit_code, process.stdout)
        self.assertEqual(process.stderr, "")
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.root.iterdir()})
        return json.loads(process.stdout)

    def set_csv(self, name, text, *, bom=False):
        (self.root / name).write_bytes(text.encode("utf-8-sig" if bom else "utf-8"))

    def test_lexical_sort_differs_from_register_and_retry_is_identical(self):
        result = self.run_example()
        self.assertTrue(result["review_required"])
        self.assertEqual(result["order"], {
            "differs": True, "expected_page_ids": ["p1", "p2", "p10"],
            "intake_page_ids": ["p1", "p10", "p2"],
        })
        self.assertEqual(result["duplicate_claims"], [])
        self.assertEqual(result["file_conflicts"], [])
        self.assertEqual(self.run_example(), result)

    def test_matching_order_with_bom(self):
        self.set_csv(REGISTER, "page_id,kind\np1,page\np2,blank\np10,foldout\n", bom=True)
        self.set_csv(INTAKE, INTAKE_HEADER + "s1,p1,page,p1.png\ns2,p2,blank,p2.png\n"
                     "s10,p10,foldout,p10.png\n", bom=True)
        result = self.run_example()
        self.assertTrue(result["ok"])
        self.assertFalse(result["order"]["differs"])
        self.assertFalse(result["review_required"])
        self.assertEqual(result["file_conflicts"], [])

    def test_exact_file_reference_conflict_even_when_order_matches(self):
        self.set_csv(INTAKE, INTAKE_HEADER + "s1,p1,page,p1.png\ns2,p2,blank,p1.png\n"
                     "s10,p10,foldout,p10.png\n")
        result = self.run_example()
        self.assertTrue(result["review_required"])
        self.assertFalse(result["order"]["differs"])
        self.assertEqual(result["duplicate_claims"], [])
        self.assertEqual(result["file_conflicts"], ["p1.png"])

    def test_claim_and_kind_findings_are_separate_from_order(self):
        self.set_csv(INTAKE, INTAKE_HEADER + "s1,p1,page,p1.png\ns11,p1,page,p11.png\n"
                     "s10,p10,page,p10.png\ns20,p20,foldout,p20.png\n")
        result = self.run_example()
        self.assertTrue(result["review_required"])
        self.assertFalse(result["order"]["differs"])
        self.assertEqual(result["order"]["expected_page_ids"], ["p10"])
        self.assertEqual(result["missing_page_ids"], ["p2"])
        self.assertEqual(result["duplicate_claims"], [{"page_id": "p1", "scan_ids": ["s1", "s11"]}])
        self.assertEqual(result["unregistered_claims"], [{"page_id": "p20", "scan_id": "s20"}])
        self.assertEqual(result["kind_mismatches"], [
            {"page_id": "p10", "scan_id": "s10", "expected_kind": "foldout", "intake_kind": "page"}
        ])

    def test_invalid_input_fails_with_json(self):
        scenarios = [
            (REGISTER, b"id,kind\np1,page\n", "expected header"),
            (REGISTER, b"page_id,kind\n", "at least one page"),
            (REGISTER, b"page_id,kind\np1,page\np1,blank\n", "duplicate page_id"),
            (INTAKE, (INTAKE_HEADER + 's1,p1,page,"p1.png\n').encode(), "invalid CSV"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,page\n").encode(), "invalid field count"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,page,p1.png\ns1,p2,blank,p2.png\n").encode(), "duplicate scan_id"),
            (INTAKE, (INTAKE_HEADER + "s1,P1,page,p1.png\n").encode(), "invalid identifier"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,unknown,p1.png\n").encode(), "unsupported page kind"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,page,../p1.png\n").encode(), "invalid identifier"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,page,nul.png\n").encode(), "reserved identifier"),
            (INTAKE, (INTAKE_HEADER + "s1,p1,page,p1.pdf\n").encode(), "unsupported scan filename"),
            (INTAKE, INTAKE_HEADER.encode() + b"\xff", "utf-8"),
        ]
        for name, original, expected_error in scenarios:
            with self.subTest(expected_error=expected_error):
                shutil.copyfile(EXAMPLES / REGISTER, self.root / REGISTER)
                shutil.copyfile(EXAMPLES / INTAKE, self.root / INTAKE)
                (self.root / name).write_bytes(original)
                result = self.run_example(2)
                self.assertFalse(result["ok"])
                self.assertIn(expected_error, result["error"])


if __name__ == "__main__":
    unittest.main()
