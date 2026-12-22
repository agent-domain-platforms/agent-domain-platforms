"""Exercise the discovery path from static indexes to a specific pinned check."""
import copy
from html import escape
import json
import unittest

import build_discovery_site as site
import preview_guides


class InputGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = json.loads((site.ROOT / "docs/insight-workflows.json").read_bytes())
        cls.catalog = json.loads((site.SITE / "catalog.json").read_bytes())
        cls.preview = cls.catalog["source_preview"]
        cls.guides = preview_guides.guides(cls.preview, cls.routes, site.BASE)

    def test_each_source_route_is_discoverable_with_a_separate_contract(self):
        libraries = json.loads((site.SITE / "libraries.json").read_bytes())
        self.assertEqual(self.preview, libraries["source_preview"])
        self.assertEqual(len(self.guides), 11)
        self.assertEqual(len({v["json_url"] for v in self.guides}), 11)
        bundle = json.loads((site.SITE / "commands.json").read_bytes())
        self.assertEqual(8, len(bundle["platforms"]))
        for entry in self.guides:
            domain = entry["domain"]
            folder = site.SITE / "source" / domain
            self.assertEqual(entry, json.loads((folder / "check.json").read_bytes()))
            self.assertEqual(entry["json_url"], self.preview["guide_urls"][domain])
            self.assertEqual(entry["source_directory"], f"adp-source/packages/{domain}")
            self.assertTrue(entry["source_only"])
            self.assertNotIn("install_argv", entry)
            for page in ["llms.txt", "index.html", "ko/index.html", "sitemap.xml"]:
                self.assertIn(entry["url"], (site.SITE / page).read_text(encoding="utf-8"))
            body = (folder / "index.html").read_text(encoding="utf-8")
            for field in ["task", "requires", "not_for", "prepare", "synthetic_observation",
                          "limits", "archive_sha256", "readme"]:
                self.assertIn(escape(entry[field]), body)
            self.assertIn('href="check.json"', body)
            if domain in site.SKILLS:
                original = (site.SITE / "tasks" / domain / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'href="../../source/{domain}/"', original)

    def test_new_packages_check_operations_instead_of_trusting_equal_versions(self):
        subset = {g["domain"]: g for g in self.guides if "capability_check" in g}
        self.assertEqual(set(subset), {"archives", "genealogy", "photo"})
        for domain, item in subset.items():
            check = item["capability_check"]
            self.assertEqual(check["required_command"], item["operation"])
            self.assertEqual(check["argv"], [f"adp-{domain}", "capabilities"])
            self.assertTrue(check["stop_if_missing"])
        self.assertIn("valid=false", subset["archives"]["prepare"])
        self.assertIn("structure_mismatch", subset["genealogy"]["prepare"])
        self.assertIn("match=null", subset["photo"]["synthetic_observation"])

    def test_unrelated_archive_or_wrong_executable_cannot_inherit_sample_results(self):
        with self.assertRaises(ValueError):
            preview_guides.guides({**self.preview, "archive_sha256": "a" * 64}, self.routes, site.BASE)
        for wrong in (["adp-photo", "preflight-table"], ["adp-publishing", None],
                      "adp-publishing preflight-table"):
            routes = copy.deepcopy(self.routes)
            routes["workflows"][0]["argv"] = wrong
            with self.assertRaises(ValueError):
                preview_guides.guides(self.preview, routes, site.BASE)
