# SPDX-License-Identifier: Apache-2.0
"""Keep the bundled example distinct from the full command contract."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import build_discovery_site as site
import try_workflow


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_bytes())


class ExampleScopeTests(unittest.TestCase):
    def test_undeclared_and_outside_are_different(self):
        argv = [sys.executable, "-I", "-S", "-B", "tools/check_commands.py", "weaving-wif",
                "--require", "search", "--require", "compare-edits", "--require", "search"]
        for extra in ([], ["--require", "invented"]):
            proc = subprocess.run(argv + extra, cwd=ROOT, capture_output=True)
            self.assertEqual(proc.returncode, int(bool(extra)), proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["status"], "not_declared" if extra else "reference")
            self.assertEqual(result["missing"], ["invented"] if extra else [])
            example = result["bundled_example"]
            self.assertEqual(example["requested_in_example"], ["search"])
            self.assertEqual(example["requested_outside_example"], ["compare-edits"])
            self.assertFalse(example["runtime_verified"])

    def test_plans_agree_with_reviewed_files(self):
        index = read("site/commands.json")
        tasks = read("site/catalog.json")["tasks"]
        expected = site.bundled_examples(tasks, index, read("docs/example-commands.json"))
        self.assertEqual(index["bundled_examples"], expected)
        for domain, item in try_workflow.platforms().items():
            self.assertEqual(try_workflow.plan(item)["bundled_example"], expected[domain])

    def test_stale_review_cannot_generate_evidence(self):
        index = read("site/commands.json")
        tasks = read("site/catalog.json")["tasks"]
        reviews = read("docs/example-commands.json")
        for field, value in (("driver_sha256", "0" * 64), ("sample_sha256", "0" * 64),
                             ("commands", ["search", "search"]), ("commands", ["invented"])):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                bad = copy.deepcopy(reviews)
                bad["weaving"][field] = value
                site.bundled_examples(tasks, index, bad)

    def test_plan_rejects_changed_driver_or_receipt(self):
        item = try_workflow.platforms()["weaving"]
        original = try_workflow.sha256
        for name in ("run.py", "workflow-result.json"):
            def digest(path):
                return "0" * 64 if path.name == name else original(path)

            with patch.object(try_workflow, "sha256", digest), self.assertRaises(try_workflow.ExampleError):
                try_workflow.plan(item)
