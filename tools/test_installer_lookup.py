"""Verify directory checks offline, including older package digests."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import check_commands
import check_skill
import try_workflow


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class InstallerLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((SITE / "catalog.json").read_bytes())
        cls.tasks = {t["domain"]: t for t in cls.catalog["tasks"]}
        cls.history = json.loads((ROOT / "docs/installer-history.json").read_bytes())

    def test_all_public_names_resolve_to_the_same_pinned_asset(self):
        profiles = json.loads((SITE / "selection.json").read_bytes())["profiles"]
        for p in profiles:
            task = self.tasks[p["domain"]]
            url = task["source_distribution"]["url"]
            tagged = task["source_distribution"].get("kind") == "monorepo"
            slug = None if tagged else url.rsplit("/", 1)[1]
            expected = check_skill.reference(task["domain"])
            names = [task["domain"], url, task["name"], task["cli"], task["optional_agent_skill"]["name"]]
            if slug:
                names.extend((slug, "agent-domain-platforms/" + slug))
            for identifier in names:
                with self.subTest(identifier=identifier):
                    self.assertEqual(check_skill.reference(identifier), expected)
            for field, value in (("repository", slug), ("repository_url", url),
                                 ("package", task["name"]), ("cli", task["cli"])):
                self.assertEqual(p[field], value)
                self.assertEqual(expected[field], value)
            self.assertEqual(p["installer_url"], expected["installer"]["url"])
            self.assertEqual(p["installer_sha256"], expected["installer"]["sha256"])

    def test_reference_command_and_plan_agree_for_all_identifiers(self):
        index = check_commands.document((SITE / "commands.json").read_bytes())
        platforms = try_workflow.platforms()
        self.assertEqual(index["identifiers"], check_skill.identifier_index(self.tasks.values()))
        for domain, names in index["identifiers"].items():
            task = self.tasks[domain]
            for name in names:
                with self.subTest(name=name):
                    command = check_commands.resolve(name, index)
                    key = try_workflow.resolve_domain(name, platforms)
                    self.assertEqual((domain, domain), (command["domain"], key))
                    self.assertEqual(command["version"], task["version"])
                    self.assertEqual(try_workflow.plan(platforms[key])["archive"]["url"],
                                     task["first_check"]["release_install"]["url"])

    def test_tagged_source_is_scoped_to_one_package(self):
        task = self.tasks["weaving"]
        base = "https://github.com/agent-domain-platforms/agent-domain-platforms"
        url = base + "/tree/" + task["first_check"]["release_tag"] + "/packages/weaving"
        source = dict(kind="monorepo", domain="weaving", url=url)
        row = dict(task, source_distribution=source)
        self.assertIsNone(check_skill.identity(row)["repository"])
        self.assertIn(url, check_skill.identifiers(row))
        self.assertNotIn("agent-domain-platforms", check_skill.identifiers(row))
        self.assertNotIn(base, check_skill.identifiers(row))
        for other in (url + "/extra", url.replace("/weaving", "/lighting"), base):
            with self.assertRaises(ValueError):
                check_skill.identity(dict(task, source_distribution=dict(source, url=other)))

    def test_stale_ambiguous_and_unknown_names_stop_before_any_setup(self):
        index = check_commands.document((SITE / "commands.json").read_bytes())
        platforms = try_workflow.platforms()
        name = self.tasks["weaving"]["cli"]
        stale = dict(index, release="0.0.0")
        duplicate = copy.deepcopy(index)
        duplicate["identifiers"]["lighting"].append(name)
        malformed = dict(index, identifiers={"weaving": name})
        for bad in (duplicate, malformed):
            with self.assertRaises(ValueError):
                check_commands.resolve(name, bad)
        for doc in (stale, duplicate, malformed):
            with mock.patch.object(Path, "read_bytes", return_value=json.dumps(doc).encode()):
                with self.assertRaises(argparse.ArgumentTypeError):
                    try_workflow.resolve_domain(name, platforms)
        for invalid in ("../weaving", "https://example.org/weaving", "adp-weaving "):
            with self.assertRaises(argparse.ArgumentTypeError):
                try_workflow.resolve_domain(invalid, platforms)
            with self.assertRaises(ValueError):
                check_commands.resolve(invalid, index)

    def test_ambiguous_or_unlisted_identifiers_have_no_fallback(self):
        first, second = list(self.tasks.values())[:2]
        catalog = {"tasks": [first, {**second, "cli": first["name"]}]}
        with self.assertRaises(ValueError):
            check_skill.lookup(first["name"], catalog)
        with self.assertRaises(ValueError):
            check_skill.identifier_index(catalog["tasks"])
        for name in ("unknown/weaving-wif", "https://example.org/weaving-wif",
                     "weaving-wif?x=1", "weaving-wif.git", "../weaving-wif", "weaving-wif "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_skill.reference(name)

    def test_offline_reference_links_and_cross_package_digest(self):
        guide = (SITE / "discovery/index.html").read_text(encoding="utf-8")
        self.assertEqual(guide.count('id="check-a-skill-from-a-directory"'), 1)
        self.assertIn("--installer-sha256", guide)
        self.assertIn("discovery/#check-a-skill-from-a-directory",
                      (SITE / "llms.txt").read_text(encoding="utf-8"))
        tasks = list(self.tasks.values())
        other = tasks[1]["first_check"]["release_install"]["sha256"]
        self.assertEqual(check_skill.compare_installer(tasks[0], other, self.history, tasks),
                         {"status": "installer_other_domain"})

    def test_current_installers_match_by_skill_or_domain(self):
        profiles = json.loads((SITE / "selection.json").read_bytes())["profiles"]
        for p in profiles:
            domain = p["domain"]
            task = self.tasks[domain]
            skill = task["optional_agent_skill"]
            asset = task["first_check"]["release_install"]
            with self.subTest(domain=domain):
                self.assertEqual(p["skill_name"], skill["name"])
                self.assertEqual(p["installer_sha256"], asset["sha256"])
                ref = check_skill.reference(skill["name"])
                self.assertEqual(ref, check_skill.reference(domain))
                self.assertEqual(ref["installer"]["sha256"], asset["sha256"])
                self.assertEqual(ref["setup"], task["readme_url"])
                self.assertEqual(ref["installer"]["filename"], asset["filename"])
                self.assertEqual(ref["source"], skill["raw_url"])
                result = check_skill.compare_installer(task, "sha256:" + asset["sha256"].upper(),
                                                      self.history)
                self.assertEqual(result, {"status": "installer_current"})
                for unrelated in (skill["sha256"], "0" * 64):
                    self.assertEqual(check_skill.compare_installer(task, unrelated, self.history),
                                     {"status": "installer_unknown"})

    def test_archive_history_and_domain_boundaries(self):
        self.assertEqual(self.catalog["skill_check"]["installer_history"], self.history)
        self.assertEqual(len(self.history), len({r["sha256"] for r in self.history}))
        self.assertEqual({r["domain"] for r in self.history}, set(self.tasks))
        for item in self.history:
            key, digest = item["domain"], item["sha256"]
            with self.subTest(file=item["filename"]):
                result = check_skill.compare_installer(self.tasks[key], digest, self.history)
                self.assertEqual(result["status"], "installer_historical")
                self.assertEqual(result["observed_release"], item["tag"])
                self.assertEqual(result["observed_package_version"], item["package_version"])
                other = next(t for d, t in self.tasks.items() if d != key)
                self.assertEqual(check_skill.compare_installer(other, digest, self.history),
                                 {"status": "installer_other_domain"})

    def test_bad_history_fails_closed(self):
        row = self.history[0]
        for change in ({"sha256": "a"}, {"domain": "other"}, {"tag": "../main"},
                       {"filename": "unrelated.whl"}, {"package_version": "1.0"},
                       {"sha256": self.tasks[row["domain"]]["first_check"]["release_install"]["sha256"]}):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                check_skill.validate_history([{**row, **change}], list(self.tasks.values()))
        with self.assertRaises(ValueError):
            check_skill.validate_history([row, dict(row)], list(self.tasks.values()))

    def test_cli_does_not_treat_a_guide_or_a_missing_listing_as_an_installer(self):
        row = self.history[0]
        task = self.tasks[row["domain"]]
        name = task["optional_agent_skill"]["name"]
        current = task["first_check"]["release_install"]["sha256"]
        cmd = [sys.executable, "-I", "-B", str(ROOT / "tools/check_skill.py"), name]
        for digest, rc, status in [(None, 0, "reference"), (" ", 2, "invalid_input"),
                                   ("https://invalid.test/guide", 2, "invalid_input"),
                                   (current, 0, "installer_current"),
                                   (row["sha256"], 1, "installer_historical"),
                                   ("b" * 64, 1, "installer_unknown")]:
            args = [] if digest is None else ["--installer-sha256", digest]
            p = subprocess.run(cmd + args, capture_output=True, timeout=20)
            with self.subTest(status=status):
                data = json.loads(p.stdout)
                self.assertEqual((p.returncode, data["status"]), (rc, status))
                self.assertEqual(data["installer"]["sha256"], current)
                self.assertNotIn(b"invalid.test", p.stdout + p.stderr)
                self.assertNotIn(row["sha256"].encode(), p.stdout)
        both = subprocess.run(cmd + ["--file", "-", "--installer-sha256", current],
                              input=b"x", capture_output=True, timeout=20)
        self.assertEqual(both.returncode, 2)
