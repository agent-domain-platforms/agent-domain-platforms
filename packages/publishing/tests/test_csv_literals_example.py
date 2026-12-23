"""Boundaries of the read-only CSV snapshot example."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


PACKAGE = Path(__file__).resolve().parents[1]
EXAMPLE = PACKAGE / "examples" / "check-csv-literals.py"
REFERENCE = 'id,name,price,spec\n007,"Cup ""Fern""",000790,250 ml\nA-01,Tray,123456789012,clay\n'


class CsvLiteralsExample(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory(prefix="csv-literals-test-", dir=PACKAGE)))
        (self.work / "source.csv").write_bytes(REFERENCE.encode())

    def probe(self, text, reference=True):
        path = self.work / "intermediate.csv"
        path.write_bytes(text.encode())
        before = {file.name: file.read_bytes() for file in self.work.iterdir()}
        argv = [sys.executable, "-I", "-S", "-B", str(EXAMPLE), "intermediate.csv"]
        if reference:
            argv += ["--reference", "source.csv"]
        process = subprocess.run(argv, cwd=self.work, encoding="utf-8", capture_output=True, check=False, timeout=15)
        self.assertEqual(process.stderr, "")
        self.assertEqual({file.name: file.read_bytes() for file in self.work.iterdir()}, before)
        return process.returncode, json.loads(process.stdout)

    def test_quoting_and_row_order_are_distinct_from_literal_content(self):
        quoted = REFERENCE.replace("007,", '"007",').replace("250 ml", '"250 ml"')
        header, cup, tray = quoted.splitlines()
        reordered = "\n".join((header, tray, cup)) + "\n"
        status, same = self.probe(reordered)
        self.assertEqual((status, same["decision"], same["differences"]), (0, "matches_reference", []))
        status, changed = self.probe(reordered.replace('"Cup ""Fern"""', "Cup Fern"))
        self.assertEqual((status, changed["differences"]), (1, [{"code": "LITERAL_CHANGED", "field": "name",
                                                               "reference_record": 2, "record": 3}]))

    def test_shortened_id_is_not_paired_or_recovered(self):
        status, result = self.probe(REFERENCE.replace("007,", "7,"))
        self.assertEqual(status, 1)
        self.assertEqual(result["differences"], [
            {"code": "REFERENCE_ID_MISSING", "reference_record": 2, "field": "id"},
            {"code": "UNMATCHED_INTERMEDIATE_ID", "record": 2, "field": "id"},
        ])
        self.assertNotIn("007", json.dumps(result))
        status, standalone = self.probe(REFERENCE.replace("007,", "7,"), reference=False)
        self.assertEqual((status, standalone["decision"], standalone["differences"]), (1, "reference_required", []))

    def test_in_format_digit_loss_requires_reference_but_exponent_is_visible(self):
        shortened = REFERENCE.replace("000790", "790").replace("123456789012", "123456789000")
        status, result = self.probe(shortened)
        self.assertEqual((status, result["issues"]), (1, []))
        self.assertEqual([(x["record"], x["field"]) for x in result["differences"]], [(2, "price"), (3, "price")])
        status, standalone = self.probe(shortened, reference=False)
        self.assertEqual((status, standalone["decision"], standalone["differences"]), (1, "reference_required", []))

        exponent = REFERENCE.replace("000790", "7.90E2")
        status, invalid = self.probe(exponent, reference=False)
        self.assertEqual((status, invalid["decision"], invalid["differences"]), (1, "review_required", []))
        self.assertEqual(invalid["issues"], [{"code": "INVALID_PRICE_FORMAT", "input": "intermediate",
                                              "record": 2, "field": "price"}])
        self.assertEqual(self.probe(exponent, reference=False), (status, invalid))

    def test_malformed_quote_and_duplicate_identity_stop_at_parse(self):
        bad_quotes = REFERENCE.replace('"Cup ""Fern"""', '"Cup')
        status, result = self.probe(bad_quotes, reference=False)
        self.assertEqual((status, result["error"]), (1, {"code": "MALFORMED_CSV", "input": "intermediate"}))
        status, result = self.probe(REFERENCE.replace("A-01,", "007,"))
        self.assertEqual((status, result["error"]), (1, {"code": "DUPLICATE_ROW_ID", "input": "intermediate",
                                                        "record": 3, "field": "id"}))
