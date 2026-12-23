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
        self.assertEqual(len(index["checks"]), 13)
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
        examples = {(r["domain"], r["look_for"]): r["source_example"] for r in index["checks"]}
        self.assertEqual(len(examples), len(index["checks"]))
        csv_check = examples["publishing", "matches_reference"]
        self.assertEqual(set(csv_check["input_files"]), {"original.csv", "intermediate.csv"})
        barcode = examples["packaging", "BARCODE_MISMATCH"]["expected_by_pointer"]
        self.assertEqual(barcode["/cases/wrong_value/status"], "fail")
        self.assertEqual(barcode["/cases/unreadable/status"], "unknown")
        glass = examples["stained-glass", "fits"]["expected_by_pointer"]
        self.assertTrue(glass["/projected_area/valid"])
        self.assertFalse(glass["/amber_56x30/2/fits"])
        width = examples["quilting", "shortfall"]
        self.assertEqual(int(width["argv"][-1]), width["expected_by_pointer"]["/minimum_finished_width"])
        self.assertEqual(index["execution"]["cwd"], index["source_directory"])
        self.assertIn("--exact", examples["quilting", "check-trim --exact"]["argv"])
        self.assertEqual(examples["quilting", "compare-fabric-widths"]["argv"][-2:], ["408", "407"])
        steps = examples["lighting", "explain-overlaps"]["steps"]
        self.assertIn("--with-gdtf", steps[0]["argv"])
        self.assertEqual(steps[-1]["argv"][-3:], ["explain-overlaps", "--validation", "{check.validation}"])
        self.assertFalse(examples["lighting", "explain-overlaps"]["expected"]["valid"])

    def test_input_dependencies_and_argument_references(self):
        index = json.loads((ROOT / "site" / validation_index.FILENAME).read_bytes())
        supplied, extra = set(), set()
        for row in index["checks"]:
            example = row["source_example"]
            domain = row["domain"]
            with self.subTest(domain=domain, task=row["look_for"]):
                self.assertTrue(example["runtime"])
                if example["input_files"]:
                    supplied.add(domain)
                if example["dependencies"]:
                    extra.add(domain)
                self.assertNotEqual("argv" in example, "steps" in example)
                self.assertEqual("capability_argv" in example, "requires_pointer" in example)
                seen, args = set(), []
                groups = example.get("steps", [{"id": "single", "argv": example.get("argv")}])
                for item in groups:
                    self.assertNotIn(item["id"], seen)
                    self.assertIn(item["argv"][0], {"python", "node"})
                    for token in item["argv"]:
                        if token.startswith("{"):
                            self.assertTrue(token.endswith("}"))
                            self.assertIn(token[1:-1].split(".")[0], seen)
                        if token.startswith(("tools/", "packages/")):
                            self.assertTrue((ROOT / token).is_file(), token)
                    args.extend(item["argv"])
                    seen.add(item["id"])
                self.assertTrue(set(example["input_files"]).issubset(args))
                self.assertTrue(example["limit"])
        self.assertEqual(supplied, {"publishing", "weaving", "garment"})
        self.assertEqual(extra, {"packaging", "stained-glass", "garment", "quilting"})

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
