"""Check the handoff from a saved example or integration to the current workflow."""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import unittest
from urllib.parse import urljoin

import build_discovery_site as site


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class Page(HTMLParser):
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.links = []
        self.text = []
        self.ids = []
        path = url.removeprefix(site.BASE).split("#", 1)[0]
        self.feed((SITE / path / "index.html").read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "href" in a:
            self.links.append(urljoin(self.url, a["href"]))
        if "id" in a:
            self.ids.append(a["id"])

    def handle_data(self, text):
        self.text.append(text)


class IntegrationHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((SITE / "catalog.json").read_bytes())
        cls.tasks = cls.catalog["tasks"]

    def test_public_guides_resolve_aliases_and_offline_evidence(self):
        for task in self.tasks:
            with self.subTest(domain=task["domain"]):
                source = task["source_distribution"]["url"]
                alias = source.rsplit("/", 1)[-1]
                guide = Page(task["integration_example"]["url"])
                self.assertIn(source, guide.links)
                self.assertIn(alias, "".join(guide.text))
                self.assertIn(alias, "".join(Page(task["url"]).text))
                self.assertIn(task["cli"], "".join(guide.text))
                self.assertIn(task["url"], guide.links)
                self.assertIn(task["worked_example"]["evidence_url"], guide.links)
                for note in task["additional_checks"]:
                    self.assertIn(note["url"], guide.links)
                    self.assertIn(note["evidence_url"], guide.links)
                    path = note["evidence_url"].removeprefix(site.BASE)
                    self.assertTrue(json.loads((SITE / path).read_bytes()))
                for other in self.tasks:
                    if other["domain"] != task["domain"]:
                        self.assertNotIn(other["worked_example"]["evidence_url"], guide.links)

    def test_integration_and_example_pages_link_to_their_own_workflows(self):
        for task in self.tasks:
            intake = task["first_check"]
            guide = task["url"] + "#workflows"
            self.assertEqual(Page(task["url"]).ids.count("workflows"), 1)
            for case in [task["integration_example"], *task["additional_checks"]]:
                with self.subTest(url=case["url"]):
                    page = Page(case["url"])
                    for destination in (guide, site.BASE + "workflows.json", intake["json_url"],
                                        intake["setup_url"], task["url"] + "#your-files"):
                        self.assertIn(destination, page.links)
                    self.assertIn(task["version"], "".join(page.text))

    def test_saved_results_and_installation_versions_are_distinct(self):
        for domain, slug in [("weaving", "preserve-wif"), ("quilting", "fixed-center-panel")]:
            record = json.loads((SITE / "tasks" / domain / slug / "verification.json").read_bytes())
            guide = Page(f"{site.BASE}tasks/{domain}/{slug}/")
            self.assertIn("Recorded package " + record["version"], "".join(guide.text))
        glass = Page(site.BASE + "tasks/stained-glass/")
        self.assertNotIn("retains its alpha.3 installation", "".join(glass.text))
        table = Page(site.BASE + "tasks/publishing/csv-to-pdf/")
        self.assertTrue(any(link.endswith("packages/publishing/README.md#plan-edits-from-two-csv-snapshots")
                            for link in table.links))

    def test_script_scope_matches_live_recipes(self):
        index = json.loads((SITE / "workflows.json").read_bytes())
        summaries = {item["domain"]: item for item in self.catalog["integration_examples"]}
        for task, profile in zip(self.tasks, index["profiles"], strict=True):
            domain = task["domain"]
            with self.subTest(domain=domain):
                recipe = task["integration_example"]
                self.assertEqual(recipe, profile["integration"])
                self.assertEqual(profile["guide"], summaries[domain]["workflow_guide"])
                self.assertEqual(profile["first_check"], summaries[domain]["first_check"])
                self.assertEqual(summaries[domain]["mode"], recipe["mode"])
                self.assertEqual(summaries[domain]["url"], recipe["url"])
                html = Page(recipe["url"])
                script = recipe["script_url"].split("/blob/main/", 1)[1]
                self.assertEqual(sha256((ROOT / script).read_bytes()).hexdigest(), recipe["script_sha256"])
                self.assertIn(recipe["script_url"], html.links)
                for k in ("checks", "limit"):
                    self.assertIn(recipe[k], "".join(html.text))
                    self.assertIn(recipe[k], "".join(Page(task["url"]).text))
                if recipe["mode"] == "sample_readback":
                    self.assertIsNone(recipe["cli_version"])
                    self.assertIsNone(recipe["cli_version_role"])
                    self.assertIn("without running the CLI", "".join(html.text))
                    self.assertEqual(recipe["fresh_export_check"]["cli_version"], task["version"])
                else:
                    self.assertEqual(recipe["mode"], "package_workflow")
                    self.assertEqual(recipe["cli_version"], task["version"])
                    self.assertEqual(recipe["cli_version_role"], "setup_target")
                    self.assertIn("Current setup uses package CLI " + task["version"], "".join(html.text))

    def test_scope_review_rejects_stale_hash_mode_and_unexpected_fields(self):
        recipe = self.tasks[0]["integration_example"]
        record = {key: recipe[key] for key in ("mode", "script_sha256", "checks", "limit")}
        self.assertEqual(site.checked_scope(record, recipe), {k: record[k] for k in ("checks", "limit")})
        for patch in ({"script_sha256": "0" * 64}, {"mode": "unknown"}, {"limit": "  "},
                      {"checks": None}, {"script": "unexpected"}, {"checks": "a\nb"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                site.checked_scope({**record, **patch}, recipe)
