# SPDX-License-Identifier: Apache-2.0
"""Verify the source check index against the actual package guides."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ValidationChecks(unittest.TestCase):
    def test_check_destinations(self):
        path = "docs/validation-checks.json"
        self.assertIn(f"]({path})", (ROOT / "README.md").read_text(encoding="utf-8"))
        index = json.loads((ROOT / path).read_text(encoding="utf-8"))
        self.assertEqual(index["channel"], "repository-source")
        rows = index["checks"]
        keys = [(row["domain"], row["look_for"]) for row in rows]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertIn(("quilting", "check-trim --exact"), keys)
        self.assertCountEqual(
            {row["domain"] for row in rows},
            ["publishing", "weaving", "garment", "packaging", "stained-glass",
             "quilting", "subtitles", "lighting"],
        )
        for row in rows:
            with self.subTest(domain=row["domain"]):
                for field in ("task", "inputs", "decision", "look_for"):
                    self.assertTrue(row[field].strip())
                path, anchor = row["guide"].split("#")
                package = ROOT / "packages" / row["domain"]
                self.assertEqual(ROOT / path, package / "README.md")
                text = (ROOT / path).read_text(encoding="utf-8")
                headings = [
                    line.lstrip("#").strip().lower().replace(" ", "-")
                    for line in text.splitlines() if line.startswith("#")
                ]
                self.assertEqual(headings.count(anchor), 1)
                self.assertIn(row["look_for"], text)
                if "example" in row:
                    example = (ROOT / row["example"]).resolve()
                    self.assertTrue(example.is_relative_to((package / "examples").resolve()))
                    self.assertTrue(example.is_file())
