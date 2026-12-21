# SPDX-License-Identifier: Apache-2.0
"""An agent can start at any task, worked example or integration URL."""
import copy
from html import unescape
import json
from pathlib import Path
import unittest

import build_discovery_site as site


ROOT = Path(__file__).resolve().parents[1]
TASKS = json.loads((ROOT / "site/catalog.json").read_bytes())["tasks"]


class ReleasePanelTests(unittest.TestCase):
    def test_search_previews_identify_the_release_without_opening_the_page(self):
        for task in TASKS:
            with self.subTest(domain=task["domain"]):
                path = task["url"].removeprefix(site.BASE)
                html = (ROOT / "site" / path / "index.html").read_text("utf-8")
                title = unescape(html.split("<title>", 1)[1].split("</title>", 1)[0])
                summary = unescape(html.split('<meta name="description" content="', 1)[1].split('"', 1)[0])
                app = json.loads(html.split('type="application/ld+json">', 1)[1].split("</script>", 1)[0])
                alias = task["source_distribution"]["url"].rsplit("/", 1)[1]
                identity = f"{alias} {task['first_check']['version']}"
                self.assertTrue(title.startswith(identity + " | "))
                self.assertIn(task["title"], title)
                self.assertTrue(summary.startswith(identity + " "))
                self.assertIn(task["cli"], summary.split(". ", 1)[0])
                self.assertEqual(summary, app["description"])
                self.assertEqual(app["softwareVersion"], task["version"])
                self.assertEqual(app["name"], task["name"])

    def test_topic_descriptions_point_to_the_right_executable_and_task(self):
        distributions = json.loads((ROOT / "domain-distributions.json").read_bytes())["repositories"]
        by_domain = {d["domain"]: d for d in distributions}
        for domain in ("publishing", "weaving", "lighting", "subtitles"):
            with self.subTest(domain=domain):
                task, = [t for t in TASKS if t["domain"] == domain]
                summary = by_domain[domain]["description"]
                self.assertEqual(task["source_distribution"]["description"], summary)
                self.assertEqual([s for s in summary.split() if s.startswith("https://")], [task["url"]])
                self.assertIn(task["url"], summary[:160])
                self.assertIn(task["cli"], summary.split(task["url"])[0].rstrip(". ").split())
                html = (ROOT / "site" / task["url"].removeprefix(site.BASE) / "index.html").read_text("utf-8")
                self.assertIn(task["cli"], html)
                self.assertIn(task["first_check"]["release_install"]["url"], html)

    def test_all_starting_pages_link_source_to_one_current_archive(self):
        for task in TASKS:
            card = task["first_check"]
            archive = task["release_assets"][0]
            source = task["source_distribution"]["url"]
            pages = [task, task["integration_example"], *task["additional_checks"]]
            for page in pages:
                with self.subTest(url=page["url"]):
                    path = page["url"].removeprefix(site.BASE)
                    html = (ROOT / "site" / path / "index.html").read_text(encoding="utf-8")
                    self.assertEqual(html.count('id="release"'), 1)
                    main = html.split("</h1>", 1)[1]
                    panel = main.split('<div class="release">', 1)[1].split("</div>", 1)[0]
                    self.assertNotIn("<h2", main.split('<div class="release">', 1)[0])
                    visible, download = unescape(panel).split("<details", 1)
                    self.assertIn(f'href="{source}">{site.distribution_name(task)}</a>', visible)
                    self.assertIn(f'{task["name"]} {task["version"]}', visible)
                    self.assertIn(task["cli"], visible)
                    self.assertIn(f'href="{archive["url"]}">{archive["filename"]}</a>', download)
                    self.assertIn(f'{archive["size_bytes"]:,} bytes', download)
                    self.assertIn(archive["sha256"], download)
                    verify = card["version_check"]
                    for value in (" ".join(verify["argv"]), verify["json_pointer"], verify["expected"]):
                        self.assertIn(value, download)
                    self.assertIn("./" + archive["filename"], download)
                    self.assertLess(download.index(archive["sha256"]), download.index("./" + archive["filename"]))

    def test_no_cross_domain_or_altered_release_card(self):
        task = TASKS[0]
        card = task["first_check"]
        for key, value in (("sha256", "0" * 64), ("url", "https://example.org/package"),
                           ("local_argv", ["pip", "install", site.distribution_name(task)])):
            bad = copy.deepcopy(card)
            bad["release_install"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                site.release_panel(task, bad)
        with self.assertRaises(ValueError):
            site.release_panel(task, TASKS[1]["first_check"])
