"""Ensure discovery keeps preview commands separate from tagged installers."""
import copy
import json
from pathlib import Path
import unittest

import build_discovery_site as site


class SourcePreviewTests(unittest.TestCase):
    def setUp(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        self.release = json.loads((docs / "source-preview.json").read_bytes())
        self.routes = json.loads((docs / "insight-workflows.json").read_bytes())
        index = json.loads((site.ROOT / "capabilities.json").read_bytes())
        self.records = site.library_index(index)["libraries"]

    def check(self):
        return site.source_preview(self.release, self.routes, self.records)

    def test_all_domains_bound_without_replacing_an_installer(self):
        original = copy.deepcopy(self.records)
        entry = self.check()
        self.assertEqual(self.records, original)
        self.assertEqual({r["domain"] for r in original}, set(entry["profiles"]))
        self.assertTrue(entry["source_only"])
        self.assertNotIn("install_argv", entry)
        self.assertTrue(entry["archive_url"].endswith("/" + self.release["asset"]))
        self.assertEqual(entry["archive_sha256"], self.release["sha256"])
        self.assertEqual(entry["url"], site.BASE + "insight-workflows.json")

    def test_wrong_or_duplicate_workflow_is_rejected(self):
        for key, value in [("operation", "unrelated"), ("argv", ["wrong-command"]),
                           ("cwd", "other"), ("readme", "wrong-version"), ("domain", "weaving")]:
            with self.subTest(key=key):
                current = self.routes["workflows"][0]
                previous = current[key]
                current[key] = value
                with self.assertRaises(ValueError):
                    self.check()
                current[key] = previous

    def test_release_provenance_and_applicability_are_required(self):
        for key, value in [("asset", "other.zip"), ("tag", "v1"), ("commit", "HEAD"),
                           ("sha256", "bad"), ("profiles", {})]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    site.source_preview({**self.release, key: value}, self.routes, self.records)
        self.release["profiles"]["garment"]["not_for"] = "  "
        with self.assertRaises(ValueError):
            self.check()
