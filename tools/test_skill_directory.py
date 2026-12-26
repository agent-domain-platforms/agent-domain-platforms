"""Check the paths agents can take from GitHub's Skills folder."""
import hashlib
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import build_organization_site as organization


ROOT = Path(__file__).resolve().parents[1]


class SkillDirectory(unittest.TestCase):
    def test_campaign_tasks_are_reachable_without_changing_library_selection(self):
        base = organization.TABLEBRANCH
        for name in ("README.md", "site/index.html", "site/ko/index.html", "site/llms.txt"):
            with self.subTest(name=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                if name.endswith(".html"):
                    links = re.findall(r'href="([^"]+)"', text)
                else:
                    links = re.findall(r"\]\((https://[^)]+)\)", text)
                prefix = base + ("ko/" if name == "site/ko/index.html" else "")
                for target in (prefix + "#prepare-session", prefix + "#journal-pages", base + "agent.json"):
                    self.assertEqual(links.count(target), 1, target)
        for name in ("catalog.json", "libraries.json", "workflows.json", "selection.json", "feed.json"):
            self.assertNotIn("tablebranch", (ROOT / "site" / name).read_text(encoding="utf-8").lower())

    def test_campaign_guide_is_discoverable_outside_the_library_catalog(self):
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        guides = organization.independent_guides(catalog["independent_releases"])
        profile = organization.profile({t["domain"]: t for t in catalog["tasks"]}, guides)
        files = organization.build_files()
        base = b"https://agent-domain-platforms.github.io/tablebranch/"
        for page in (profile, files["index.html"], files["llms.txt"]):
            for target in (b"#prepare-session", b"#rehearse-branch", b"#exchange-data", b"#journal-pages",
                           b"agent.json", b"ko/", b"ja/"):
                self.assertEqual(page.count(base + target), 1, target)
        self.assertEqual(files["robots.txt"].splitlines().count(b"Sitemap: " + base + b"sitemap.xml"), 1)
        index = json.loads(files[".well-known/agent-skills/index.json"])["skills"]
        library_names = [row["optional_agent_skill"]["name"] for row in catalog["tasks"] + guides]
        self.assertEqual(len(library_names), 11)
        name = "trpg-session-prep"
        self.assertNotIn(name, library_names)
        self.assertEqual([row["name"] for row in index], library_names + [name])
        path = f"{organization.DISCOVERY}/{name}/SKILL.md"
        guide = files[path]
        self.assertEqual(guide, (ROOT / "skills" / name / "SKILL.md").read_bytes().replace(b"\r\n", b"\n"))
        self.assertIn(b"\nlicense: MIT\n", guide)
        self.assertIn(b"Copyright (c) 2026 Tablebranch contributors", guide)
        self.assertIn(b"/tablebranch/releases/download/v0.2.0a1/", guide)
        self.assertIn(b"journal-import.json", guide)
        self.assertEqual(index[-1]["url"], organization.ROOT + path)
        self.assertEqual(index[-1]["digest"], "sha256:" + hashlib.sha256(guide).hexdigest())
        self.assertEqual(index[-1]["type"], "skill-md")
        for page in (profile, files["index.html"], files["llms.txt"]):
            self.assertEqual(page.count(index[-1]["url"].encode()), 1)

    def test_campaign_guide_rejects_unreviewed_edits(self):
        with patch.object(organization, "CAMPAIGN_DIGEST", "0" * 64):
            with self.assertRaisesRegex(ValueError, "campaign guide"):
                organization.build_files()

    def test_each_selection_has_one_matching_skill_and_task(self):
        index = (ROOT / "skills/README.md").read_text(encoding="utf-8")
        profiles = json.loads((ROOT / "site/selection.json").read_bytes())["profiles"]
        _, bundle = index.split("## Alpha 10\n")
        rows = [line for line in bundle.splitlines() if "/SKILL.md)" in line]
        self.assertEqual(len(rows), len(profiles))
        for profile in profiles:
            name = profile["skill_name"]
            with self.subTest(skill=name):
                link = f"[{name}]({name}/SKILL.md)"
                matches = [row for row in rows if link in row]
                self.assertEqual(len(matches), 1)
                row = matches[0]
                self.assertIn(f"](../docs/tasks/{profile['domain']}.md)", row)
                self.assertIn(f"`{profile['version']}`", row)
                self.assertEqual(re.findall(r"`([^`]+)`", row)[1:], profile["workflow_commands"])
                guide = (ROOT / "skills" / name / "SKILL.md").read_bytes()
                self.assertEqual(hashlib.sha256(guide.replace(b"\r\n", b"\n")).hexdigest(),
                                 profile["skill_sha256"])

    def test_independent_skill_links_match_their_release_repositories(self):
        index = (ROOT / "skills/README.md").read_text(encoding="utf-8")
        independent = index.split("## Independent releases\n")[1].split("## Alpha 10\n")[0]
        rows = [line for line in independent.splitlines() if "/SKILL.md)" in line]
        releases = json.loads((ROOT / "site/catalog.json").read_bytes())["independent_releases"]
        self.assertEqual(len(rows), len(releases))
        for release in releases:
            repo = release["repository"]
            with self.subTest(repo=repo):
                pattern = (r"\[([a-z0-9-]+)\]\(" + re.escape(repo)
                           + r"/blob/[0-9a-f]{40}/skills/\1/SKILL\.md\) `"
                           + re.escape(release["version"]) + r"`")
                self.assertEqual(sum(bool(re.search(pattern, line)) for line in rows), 1)

    def test_organization_discovery_matches_both_release_channels(self):
        files = organization.build_files()
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        extra = organization.independent_guides(catalog["independent_releases"])
        tasks = catalog["tasks"]
        index = json.loads(files[organization.DISCOVERY + "/index.json"])["skills"]
        names = {s["name"]: s for s in index}
        self.assertEqual(len(index), len(tasks) + len(extra) + 1)
        self.assertEqual(len(index), len(names))
        profile = organization.profile({t["domain"]: t for t in tasks}, extra)
        for item in tasks + extra:
            name = item["optional_agent_skill"]["name"]
            path = organization.DISCOVERY + "/" + name + "/SKILL.md"
            with self.subTest(skill=name):
                skill = names[name]
                self.assertEqual(skill["url"], organization.ROOT + path)
                self.assertEqual(skill["digest"], "sha256:" + hashlib.sha256(files[path]).hexdigest())
                self.assertIn(path.encode(), files["index.html"])
                if item in extra:
                    for body in (profile, files["llms.txt"]):
                        self.assertIn(item["release_url"].encode(), body)
                        self.assertIn(skill["url"].encode(), body)
                    self.assertIn(item["wheel"]["sha256"].encode(), files[path])
                    self.assertIn(item["released_capability_url"].encode(), files[path])

    def test_independent_guide_disallows_missing_domains_and_wrong_wheels(self):
        releases = json.loads((ROOT / "site/catalog.json").read_bytes())["independent_releases"]
        for broken in (releases[:-1], releases + releases[:1]):
            with self.assertRaises(ValueError):
                organization.independent_guides(broken)
        guides = organization.independent_guides(releases)
        for key, value in (("guide_digest", "a" * 64), ("wheel", guides[1]["wheel"]),
                           ("released_capability_url", guides[1]["released_capability_url"])):
            with self.subTest(field=key), self.assertRaises(ValueError):
                organization.skill_files([{**guides[0], key: value}])

    def test_entry_links_resolve_in_a_checkout(self):
        for file in ("skills/README.md", "docs/verification-alpha4.md",
                     "docs/verification-alpha6.md", "docs/verification-skills-v011.md"):
            page = ROOT / file
            links = re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8"))
            for link in links:
                if "://" in link or link.startswith("#"):
                    continue
                with self.subTest(page=file, link=link):
                    self.assertTrue((page.parent / link.split("#")[0]).is_file())

    def test_install_paragraph_matches_release_and_asset(self):
        tasks = json.loads((ROOT / "site/catalog.json").read_bytes())["tasks"]
        for task in tasks:
            name = task["optional_agent_skill"]["name"]
            guide = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            install = task["first_check"]["release_install"]
            with self.subTest(skill=name):
                self.assertIn(install["url"], guide)
                self.assertIn(install["sha256"], guide)
                tag = install["url"].split("/releases/download/")[1].split("/")[0]
                alpha = tag.rsplit(".")[-1]
                for paragraph in guide.split("\n\n"):
                    if "/releases/download/" not in paragraph:
                        continue
                    links = re.findall(r"/releases/download/([^/]+)/", paragraph)
                    self.assertEqual(set(links), {tag})
                    numbers = re.findall(r"(?<![\w-])alpha[. -](\d+)\b", paragraph, re.I)
                    self.assertTrue(all(n == alpha for n in numbers))
