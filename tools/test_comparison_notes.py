# SPDX-License-Identifier: Apache-2.0
"""Check navigation and guard against misleading comparisons."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import build_discovery_site as site
import comparison_notes as notes
import workflow_routes

SITE = Path(__file__).resolve().parents[1] / "site"


def sample(name):
    return json.loads((notes.SOURCE / (name + ".json")).read_bytes())


class ComparisonTests(unittest.TestCase):
    def test_each_command_leads_to_verified_evidence(self):
        catalog = json.loads((SITE / "catalog.json").read_bytes())
        index = json.loads((SITE / "workflows.json").read_bytes())
        linked = set()
        for profile, task in zip(index["profiles"], catalog["tasks"], strict=True):
            for command, record in profile.get("comparisons", {}).items():
                domain = task["domain"]
                linked.add((domain, command))
                self.assertEqual(record["package_version"], task["version"])
                self.assertEqual(record["input_kind"], "synthetic")
                self.assertIn(command, [r["command"] for r in profile["workflows"]])
                note, = [n for n in task["additional_checks"] if "comparison" in n]
                self.assertEqual(note["comparison"], record)
                self.assertEqual(record["guide"], note["url"] + "#comparison")
                self.assertEqual(record["evidence_url"], note["url"] + "comparison.json")
                raw = (SITE / record["evidence_url"].removeprefix(site.BASE)).read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), record["sha256"])
                self.assertEqual(json.loads(raw)["domain"], domain)
                for url in (task["url"], task["integration_example"]["url"]):
                    html = (SITE / url.removeprefix(site.BASE) / "index.html").read_text(encoding="utf8")
                    self.assertIn(record["guide"], html)
                page = (SITE / note["url"].removeprefix(site.BASE) / "index.html").read_text(encoding="utf8")
                self.assertEqual(page.count('id="comparison"'), 1)
                self.assertIn('href="comparison.json"', page)
                self.assertIn('href="replay.json"', page)
        self.assertEqual(linked, {("garment", "diagnose-scale"), ("packaging", "compare-font-sizes")})

    def test_unsupported_transform_cannot_acquire_an_inferred_size(self):
        doc = sample("garment-scale")
        doc["cases"][-1]["measured_mm"] = [50, 25]
        with self.assertRaises(ValueError):
            notes.scale(doc)

    def test_cannot_claim_a_failed_size_or_a_shifted_barcode(self):
        doc = sample("packaging-label-fit")
        doc["comparisons"][-1]["chosen_mm"] = 4
        with self.assertRaises(ValueError):
            notes.label_fit(doc)
        doc = sample("packaging-label-fit")
        doc["barcode_evidence"]["after_confirmed_decoder_bbox_mm"][0] += 1
        with self.assertRaises(ValueError):
            notes.label_fit(doc)

    def test_ambiguous_or_absent_command_is_rejected(self):
        note = {"comparison": {"command": "diagnose-scale"}}
        for rows in ([], [{"command": "diagnose-scale"}] * 2):
            with self.assertRaises(ValueError):
                workflow_routes.comparisons([note], rows)
