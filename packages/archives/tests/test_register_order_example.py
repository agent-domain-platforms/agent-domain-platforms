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
OCR = "register-order-ocr.csv"
OCR_HEADER = "page_id,image_sha256,file\n"
HASH = "a" * 64


class RegisterOrderExampleTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in (SCRIPT, REGISTER, INTAKE):
            shutil.copyfile(EXAMPLES / name, self.root / name)

    def run_example(self, exit_code=0, *, ocr=False, register=REGISTER, intake=INTAKE):
        before = {path.name: path.read_bytes() for path in self.root.iterdir()}
        extra = ["--ocr", OCR] if ocr else []
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", SCRIPT, register, intake, *extra],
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

    def test_ocr_is_opt_in_and_preserves_existing_findings(self):
        shutil.copyfile(EXAMPLES / OCR, self.root / OCR)
        original = self.run_example()
        self.assertNotIn("ocr", original)
        result = self.run_example(ocr=True)
        self.assertEqual(result, self.run_example(ocr=True))
        review = result.pop("ocr")
        self.assertEqual(result, original)
        self.assertEqual(review["required_page_ids"], ["p1"])
        self.assertEqual(review["submitted_page_ids"], ["p1"])
        self.assertEqual(review["missing_page_ids"], [])
        self.assertTrue(result["review_required"])

    def test_missing_ocr_after_blank_is_separate_from_missing_blank_scan(self):
        register = "register-ocr-expected.csv"
        intake = "register-ocr-intake.csv"
        for name in (register, intake, OCR):
            shutil.copyfile(EXAMPLES / name, self.root / name)
        result = self.run_example(ocr=True, register=register, intake=intake)
        self.assertTrue(result["review_required"])
        self.assertFalse(result["order"]["differs"])
        self.assertEqual(result["missing_page_ids"], [])
        self.assertEqual(result["ocr"]["missing_page_ids"], ["p10"])
        self.assertEqual(result, self.run_example(ocr=True, register=register, intake=intake))
        shutil.copyfile(self.root / register, self.root / REGISTER)
        shutil.copyfile(self.root / intake, self.root / INTAKE)
        first = "s1,p1,page,p1.png\n"
        blank = "s2,p2,blank,p2.png\n"
        last = "s10,p10,page,p10.png\n"
        self.set_csv(OCR, OCR_HEADER + f"p10,{HASH},ten.txt\np1,{HASH},one.txt\n", bom=True)
        complete = self.run_example(ocr=True)
        self.assertFalse(complete["review_required"])
        self.assertEqual(complete["ocr"]["submitted_page_ids"], ["p1", "p10"])
        self.set_csv(INTAKE, INTAKE_HEADER + first + last)
        absent = self.run_example(ocr=True)
        self.assertTrue(absent["review_required"])
        self.assertEqual(absent["missing_page_ids"], ["p2"])
        self.assertEqual(absent["ocr"]["missing_page_ids"], [])
        self.set_csv(INTAKE, INTAKE_HEADER + first + blank + "s10,p10,blank,p10.png\n")
        self.set_csv(OCR, OCR_HEADER)
        mismatch = self.run_example(ocr=True)
        self.assertEqual(mismatch["kind_mismatches"][0]["page_id"], "p10")
        self.assertEqual(mismatch["ocr"]["missing_page_ids"], ["p1", "p10"])

    def test_register_controls_coverage_and_optional_submissions(self):
        self.set_csv(INTAKE, INTAKE_HEADER + "s1,p1,page,p1.png\ns2,p2,blank,p2.png\n"
                     "s10,p10,foldout,p10.png\n")
        self.set_csv(OCR, OCR_HEADER + f"p10,{HASH},ten.txt\np2,{HASH},two.txt\np1,{HASH},one.txt\n")
        result = self.run_example(ocr=True)
        self.assertFalse(result["review_required"])
        self.assertEqual(result["ocr"]["required_page_ids"], ["p1"])
        self.assertEqual(result["ocr"]["optional_submitted_page_ids"], ["p2", "p10"])
        self.set_csv(OCR, OCR_HEADER)
        empty = self.run_example(ocr=True)
        self.assertTrue(empty["review_required"])
        self.assertEqual(empty["ocr"]["missing_page_ids"], ["p1"])
        self.set_csv(OCR, OCR_HEADER + f"p1,{HASH},one.txt\nx1,{HASH},extra.txt\n")
        extra = self.run_example(ocr=True)
        self.assertTrue(extra["review_required"])
        self.assertEqual(extra["ocr"]["unregistered_page_ids"], ["x1"])
        self.set_csv(OCR, OCR_HEADER + f"p1,{HASH},one.txt\np2,{HASH},one.txt\n")
        conflict = self.run_example(ocr=True)
        self.assertTrue(conflict["review_required"])
        self.assertEqual(conflict["ocr"]["file_conflicts"], ["one.txt"])

    def test_ocr_input_errors_have_json_and_leave_originals_intact(self):
        self.assertFalse(self.run_example(2, ocr=True)["ok"])
        row = f"p1,{HASH},one.txt\n"
        for text in ("page_id,file\n", OCR_HEADER + row + row, OCR_HEADER + 'p1,"broken',
                     OCR_HEADER + "p1,bad,one.txt\n", OCR_HEADER + f"p1,{HASH},../one.txt\n",
                     OCR_HEADER + f"p1,{HASH},one.pdf\n", OCR_HEADER + f"p1,{HASH},con.txt\n"):
            with self.subTest(text=text):
                self.set_csv(OCR, text)
                bad = self.run_example(2, ocr=True)
                self.assertFalse(bad["ok"])
                self.assertIn(OCR, bad["error"])
                self.assertNotIn("ocr", self.run_example())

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
