# SPDX-License-Identifier: Apache-2.0
"""Verify the source check index against the actual package guides."""

import hashlib
from html import escape
import json
from pathlib import Path
import unittest

if __package__:
    from . import validation_index
else:
    import validation_index


ROOT = Path(__file__).resolve().parents[1]


class ValidationChecks(unittest.TestCase):
    def test_published_source_checks(self):
        site = ROOT / "site"
        name = validation_index.FILENAME
        source = (ROOT / "docs" / name).read_bytes()
        with self.assertRaises(ValueError):
            validation_index.build(source + b" ", "https://example.org")
        rendered = (site / name).read_bytes()
        index = json.loads(rendered)
        self.assertTrue(index["source_only"])
        self.assertEqual(index["index_sha256"], hashlib.sha256(source).hexdigest())
        self.assertEqual(len(index["checks"]), 9)
        for dest in ("catalog.json", "libraries.json"):
            catalog = json.loads((site / dest).read_bytes())
            ref = catalog["validation_checks"]
            self.assertEqual(ref["sha256"], hashlib.sha256(rendered).hexdigest())
            self.assertEqual(ref["tag"], index["tag"])
            self.assertNotEqual(ref["tag"], catalog["source_preview"]["tag"])
            self.assertIn(ref["url"], (site / "llms.txt").read_text(encoding="utf-8"))
        for row in index["checks"]:
            task = site / "tasks" / row["domain"] / "index.html"
            self.assertIn(escape(row["guide_url"]), task.read_text(encoding="utf-8"))
            self.assertTrue(row["guide_url"].endswith("/" + index["commit"] + "/" + row["guide"]))
        examples = {r["domain"]: r["source_example"] for r in index["checks"] if "source_example" in r}
        self.assertEqual(set(examples), {"quilting", "lighting"})
        self.assertIn("--exact", examples["quilting"]["argv"])
        steps = examples["lighting"]["steps"]
        self.assertIn("--with-gdtf", steps[0]["argv"])
        self.assertEqual(steps[-1]["argv"][-3:], ["explain-overlaps", "--validation", "{check.validation}"])
        self.assertFalse(examples["lighting"]["expected"]["valid"])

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
