"""Checks for the standalone page grouping example and its bundled sample."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SPEC = importlib.util.spec_from_file_location("check_page_groups", EXAMPLES / "check-page-groups.py")
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)


def sample():
    return json.loads((EXAMPLES / "page-groups.json").read_bytes())


class PageGroupsExample(unittest.TestCase):
    def test_shipped_mixed_page_report_and_aligned_boundary(self):
        args = [sys.executable, "-I", "-S", "-B", "check-page-groups.py", "page-groups.json"]
        fixture = EXAMPLES / "page-groups.json"
        before = fixture.read_bytes()
        run = subprocess.run(args, cwd=EXAMPLES, encoding="utf-8", capture_output=True, check=False, timeout=15)
        self.assertEqual((run.returncode, run.stderr), (1, ""))
        decision = json.loads(run.stdout)
        self.assertEqual(decision["error"]["code"], "MIXED_PAGE_GROUPS")
        self.assertEqual(decision["pages"][0]["page"], 1)
        self.assertEqual(decision["pages"][0]["mislabeled_row_ids"], ["011"])
        self.assertEqual(GUARD.check(sample()), decision)
        self.assertEqual(fixture.read_bytes(), before)

        aligned = sample()
        assignment = next(r for r in aligned["assignments"] if r["row_id"] == "011")
        assignment["group_id"] = "tools"
        accepted = GUARD.check(aligned)
        self.assertTrue(accepted["ok"])
        self.assertEqual(accepted["decision"], "uniform_page_candidates")
        self.assertEqual([p["first_row_title_guess"] for p in accepted["pages"]], ["Tools", "Paper"])
        aligned["assignments"].reverse()
        self.assertEqual(GUARD.check(aligned), accepted)

    def test_group_mapping_must_be_complete_and_unambiguous(self):
        original = sample()
        cases = (
            ("MISSING_GROUP_ASSIGNMENT", original["assignments"][1:]),
            ("DUPLICATE_GROUP_ASSIGNMENT", [*original["assignments"], original["assignments"][0]]),
            ("UNKNOWN_GROUP", [{**original["assignments"][0], "group_id": "undefined"}, *original["assignments"][1:]]),
            ("UNKNOWN_ASSIGNED_ROW", [{**original["assignments"][0], "row_id": "999"}, *original["assignments"][1:]]),
            ("INVALID_GROUP_MAPPING", [{**original["assignments"][0], "row_id": 12}, *original["assignments"][1:]]),
        )
        for code, assignments in cases:
            with self.subTest(code=code), self.assertRaises(GUARD.Refusal) as caught:
                GUARD.check({**original, "assignments": assignments})
            self.assertEqual(caught.exception.error["code"], code)

    def test_tampered_prediction_or_failed_response_is_rejected(self):
        original = sample()
        good = original["preflight"]
        p = good["prediction"]
        first, second = p["pages"]
        # Every valid-looking response must independently match the full approved order
        # and the actual 11-row page boundary, not just the total row count.
        cases = (
            ("PREFLIGHT_FAILED", {"ok": False, "error": {"code": "TABLE_PREFLIGHT_BLOCKED"}}),
            ("INVALID_PREFLIGHT", {**good, "ok": 1}),
            ("INVALID_PREFLIGHT", {**good, "prediction": {**p, "page_count": True}}),
            ("PREDICTION_COUNT_MISMATCH", {**good, "prediction": {**p, "expected_record_count": 11}}),
            ("PREDICTION_COUNT_MISMATCH", {**good, "prediction": {**p, "pages": [first]}}),
            ("PREDICTION_ORDER_MISMATCH", {**good, "prediction": {**p, "pages": [second, first]}}),
            ("PREDICTION_ORDER_MISMATCH", {**good, "prediction": {**p, "pages": [first, {**second, "page": 1}]}}),
            ("PREDICTION_ORDER_MISMATCH", {**good, "prediction": {**p, "pages": [first, {**second, "row_ids": ["001"]}]}}),
            ("PREDICTION_ORDER_MISMATCH", {**good, "prediction": {**p, "pages": [
                {**first, "row_ids": first["row_ids"][:-1]},
                {**second, "row_ids": [first["row_ids"][-1], *second["row_ids"]]},
            ]}}),
            ("INVALID_PREFLIGHT", {**good, "prediction": {**p, "pages": [first, {**second, "row_ids": [12]}]}}),
        )
        for code, preview in cases:
            with self.subTest(code=code), self.assertRaises(GUARD.Refusal) as caught:
                GUARD.check({**original, "preflight": preview})
            self.assertEqual(caught.exception.error["code"], code)
        for bad_ids in ([*original["expected_row_ids"][:-1], "001"], [*original["expected_row_ids"][:-1], 12]):
            with self.assertRaises(GUARD.Refusal) as caught:
                GUARD.check({**original, "expected_row_ids": bad_ids})
            self.assertEqual(caught.exception.error["code"], "INVALID_APPROVED_IDS")

    def test_duplicate_keys_and_nonfinite_numbers_fail_at_json_boundary(self):
        for source, expected in (('{"group_titles":{"a":"A","a":"B"}}', "DUPLICATE_JSON_KEY"),
                                 ('{"page_count":NaN}', "INVALID_JSON_INPUT")):
            with self.subTest(source=source), self.assertRaises(GUARD.Refusal) as caught:
                json.loads(source, object_pairs_hook=GUARD.unique_keys, parse_constant=GUARD.invalid_constant)
            self.assertEqual(caught.exception.error["code"], expected)
