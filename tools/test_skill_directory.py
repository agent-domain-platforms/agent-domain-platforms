"""Check the paths agents can take from GitHub's Skills folder."""
import hashlib
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SkillDirectory(unittest.TestCase):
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
        independent, _ = index.split("## Alpha 10\n")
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
