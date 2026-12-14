"""Check the public first-use instructions without invoking user commands."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest

import first_checks
import observed_checks


ROOT = first_checks.ROOT
PLATFORMS = json.loads((ROOT / "capabilities.json").read_text(encoding="utf-8"))["platforms"]
BASE = "https://example.org/"


class FirstChecks(unittest.TestCase):
    def test_quilt_decision_is_reproducible_from_catalog(self):
        site = ROOT / "site"
        catalog = json.loads((site / "catalog.json").read_bytes())
        task = next(t for t in catalog["tasks"] if t["domain"] == "quilting")
        note = next(n for n in task["additional_checks"] if n["url"].endswith("/fixed-center-panel/"))
        recipe = note["reproduce"]
        script = "examples/decisions/quilting/reproduce.py"
        self.assertEqual(recipe["argv"], ["python", "-I", "-S", "-B", script])
        self.assertEqual(recipe["expected_json"], note["url"] + "verification.json")
        self.assertIn(recipe["expected_json"], catalog["data_copies"])
        result = subprocess.check_output([sys.executable, "-I", "-S", "-B", script], cwd=ROOT, timeout=90)
        expected = json.loads((site / "tasks/quilting/fixed-center-panel/verification.json").read_bytes())
        self.assertEqual(json.loads(result), expected)
        self.assertIn(note["url"], (site / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn(note["url"], (site / "llms.txt").read_text(encoding="utf-8"))

    def test_grid_illustration_rejects_inconsistent_measurements(self):
        evidence = json.loads((ROOT / "examples/decisions/quilting/public-result.json").read_bytes())
        self.assertEqual(observed_checks.quilt_comparison(evidence).count("<svg "), 3)
        for path, value in [(("accepted", "after", "block_count"), 21),
                            (("rejected", "head_preserved"), False),
                            (("preserved", "center_panel_inches"), [8, 6])]:
            changed = copy.deepcopy(evidence)
            node = changed
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                observed_checks.quilt_comparison(changed)

    def test_catalog_alternates_cover_all_published_inputs_and_results(self):
        site = ROOT / "site"
        owner = "agent-domain-platforms/agent-domain-platforms"
        base = "https://agent-domain-platforms.github.io/agent-domain-platforms/"
        raw = f"https://raw.githubusercontent.com/{owner}/main/site/"
        source = f"https://github.com/{owner}/blob/main/"
        catalog = json.loads((site / "catalog.json").read_bytes())
        index = (site / "llms.txt").read_text(encoding="utf-8")
        self.assertEqual(catalog["repository_catalog"], raw + "catalog.json")
        self.assertIn(catalog["repository_catalog"], index)
        for row in catalog["tasks"] + catalog["integration_examples"]:
            path = (f"docs/integrations/{row['slug']}.md" if "slug" in row
                    else f"docs/tasks/{row['domain']}.md")
            self.assertTrue((ROOT / path).is_file())
            self.assertEqual(row["repository_guide"], source + path)
            self.assertIn(row["repository_guide"], index)
        copies = catalog["data_copies"]
        inputs = [p for p in (site / "tasks").rglob("*") if p.suffix in {".json", ".wif"}]
        self.assertEqual(len(inputs), len(copies))
        for file in inputs:
            relative = file.relative_to(site).as_posix()
            with self.subTest(file=relative):
                self.assertGreater(file.stat().st_size, 0)
                if file.suffix == ".json":
                    self.assertNotIn(b"\r", file.read_bytes())
                self.assertEqual(copies[base + relative], {
                    "url": raw + relative,
                    "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                })

    def test_version_and_fixtures(self):
        for item in PLATFORMS:
            with self.subTest(domain=item["domain"]):
                result = first_checks.first_check(item, BASE.rstrip("/"), BASE)
                self.assertEqual(result["version_check"]["argv"], item["capability_argv"])
                self.assertTrue(result["version_check"]["stop_on_mismatch"])
                self.assertEqual(result["version_check"]["expected"], item["version"])
                self.assertIn("/blob/" + result["release_tag"] + "/", result["fixture_url"])
                rendered = first_checks.render(result)
                for step in result["steps"]:
                    self.assertIn(" ".join(step["argv_template"]), rendered)
                    if "condition" in step:
                        self.assertIn(step["condition"], rendered)
                self.assertIn(result["version_check"]["json_pointer"], rendered)

    def test_step_conditions(self):
        for domain, token in (("weaving", "IMPORT_REF"), ("quilting", "review-pdf"),
                              ("stained-glass", "--outline")):
            item = next(x for x in PLATFORMS if x["domain"] == domain)
            card = first_checks.first_check(item, BASE.rstrip("/"), BASE)
            step, = [s for s in card["steps"] if token in s["argv_template"]]
            self.assertTrue(step["condition"])
            self.assertNotIn("condition", card["steps"][0])

    def test_offline_routes_match_local_examples(self):
        import try_workflow
        platforms = try_workflow.platforms()
        entries = json.loads((ROOT / "site/catalog.json").read_text(encoding="utf-8"))["tasks"]
        for entry in entries:
            domain = entry["domain"]
            example = entry["worked_example"]["local_source"]
            local = entry["first_check"].get("local_alternative")
            if domain not in try_workflow.CHECKOUT_DOMAINS:
                self.assertIsNone(local)
                self.assertIsNone(example)
                continue
            self.assertEqual(try_workflow.plan(platforms[domain])["checkout_argv"], example["run_argv"])
            self.assertEqual(local["expected"], entry["version"])
            self.assertEqual(local["source"], example["source"])
            self.assertEqual(local["version_argv"][-2:], [domain, "--version"])
            path = ROOT / local["cwd"] / local["version_argv"][4]
            self.assertEqual(path.resolve(), ROOT / "tools/source_cli.py")

    def test_reject_wrong_versions_paths_and_shell_fragments(self):
        item = next(x for x in PLATFORMS if x["domain"] == "subtitles")
        sample = json.loads((ROOT / "docs/first-checks/subtitles.json").read_text(encoding="utf-8"))
        for field, value in (("fixture", "../README.md"), ("domain", "lighting"),
                             ("commands", ["adp-subtitles status && echo test"]),
                             ("commands", ["adp-lighting capabilities"])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                first_checks.prepare(item, {**sample, field: value}, BASE, BASE)
        wrong = copy.deepcopy(item)
        wrong["version"] = "0.0"
        with self.assertRaises(ValueError):
            first_checks.prepare(wrong, sample, BASE, BASE)
