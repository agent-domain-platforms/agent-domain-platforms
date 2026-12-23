"""Check how a consumer locates a repository-only example."""
import json
import unittest

import build_discovery_site as site
import repository_examples


class RepositoryExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = json.loads((site.SITE / "libraries.json").read_bytes())["repository_examples"]

    def test_manifest_is_separate_from_installed_commands(self):
        catalog = json.loads((site.SITE / "catalog.json").read_bytes())
        self.assertEqual(catalog["repository_examples"], self.examples)
        self.assertEqual(set(self.examples), {"genealogy", "quilting"})
        self.assertEqual(self.examples, repository_examples.build(site.OWNER_REPO))
        self.assertEqual(self.examples["quilting"]["expected_by_pointer"]["/per_side/top"], 68)
        self.assertEqual(self.examples["genealogy"]["argv"][-2:], ["--cli", "{cli_path}"])
        self.assertIn("cli_path", self.examples["genealogy"]["bindings"])

    def test_pins_and_local_filenames(self):
        for domain, row in self.examples.items():
            with self.subTest(domain=domain):
                self.assertTrue(row["source_only"])
                self.assertRegex(row["commit"], r"^[0-9a-f]{40}$")
                self.assertIn(f"/blob/{row['commit']}/packages/{domain}/README.md#", row["guide_url"])
                self.assertEqual(len(row["files"]), 2)
                for item in row["files"]:
                    self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
                    self.assertRegex(item["name"], r"^[a-z0-9_-]+[.](py|json)$")
                    self.assertEqual(item["url"], (
                        f"https://raw.githubusercontent.com/{site.OWNER_REPO}/{row['commit']}/"
                        f"packages/{domain}/examples/{item['name']}"
                    ))
                    self.assertTrue(item["name"] in row["argv"] or item["name"] in row["requires"])

    def test_task_links(self):
        for domain, row in self.examples.items():
            routes = ["index.html", "ko/index.html", "llms.txt", f"source/{domain}/index.html"]
            if domain == "quilting":
                routes.append("tasks/quilting/index.html")
            for path in routes:
                with self.subTest(route=path, domain=domain):
                    text = (site.SITE / path).read_text(encoding="utf-8")
                    self.assertIn(row["guide_url"], text)
                    self.assertIn("libraries.json", text)
                    self.assertIn("repository_examples", text)
        self.assertEqual(repository_examples.related("unknown", self.examples, ""), "")
