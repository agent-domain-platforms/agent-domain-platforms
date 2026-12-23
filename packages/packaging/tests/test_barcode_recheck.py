# SPDX-License-Identifier: Apache-2.0
"""Check otherwise difficult secondary decoder outcomes on a real rendered label."""

import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

from agent_domain_packaging import inspect_pdf, profile


class SecondaryBarcodeOutcomes(unittest.TestCase):
    def test_unreadable_and_value_conflict_have_distinct_verdicts(self):
        fixture = Path(__file__).resolve().parents[1] / "examples" / "consumer"
        spec = json.loads((fixture / "approval.json").read_bytes())
        spec["render_dpi"] = 96
        source = runpy.run_path(str(fixture / "regenerate_input.py"))["svg"]()
        approved = spec["copy"][0]["expected"]
        pdf = profile.render_svg(source.replace('font-size="5"', 'font-size="4.4"')
                                 .replace(">HAND SOAP<", f">{approved}<").encode("utf-8"))
        actual_decode = inspect_pdf.decode_barcodes
        different = {"text": "2345678901241", "valid": True, "format": "EAN-13",
                     "bbox_mm": [36.25, 55, 83.75, 77]}
        for records, status, code in (
            ([], "unknown", "BARCODE_RECHECK_UNREADABLE"),
            ([different], "fail", "BARCODE_RECHECK_MISMATCH"),
        ):
            with self.subTest(code=code):
                def decoder(page, barcode, dpi):
                    return actual_decode(page, barcode, dpi) if dpi == 96 else ([], records)

                with patch.object(inspect_pdf, "decode_barcodes", side_effect=decoder) as call:
                    report = inspect_pdf.inspect_pdf(pdf, spec)
                self.assertEqual([args.args[2] for args in call.call_args_list], [96, 600])
                self.assertEqual(report["status"], status)
                self.assertEqual([issue["code"] for issue in report["issues"]], [code])
                self.assertEqual(report["observations"]["barcode_decoding"]["recheck"]["decoded"], records)
                if records:
                    issue = report["issues"][0]
                    self.assertEqual(issue["expected"], spec["barcode"]["expected"])
                    self.assertEqual(issue["observed"], different["text"])
                    self.assertEqual(issue["bbox_mm"], different["bbox_mm"])
