"""Check published workflow paths against the tagged command index and examples."""
import copy
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import unittest

import workflow_routes as routes


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class WorkflowRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((SITE / "catalog.json").read_bytes())
        cls.commands = json.loads((SITE / "commands.json").read_bytes())
        cls.source = json.loads((ROOT / "docs/workflow-routes.json").read_bytes())

    def test_exact_file_sets_reach_current_profiles(self):
        doc = json.loads((SITE / "workflows.json").read_bytes())
        index = doc["by_file_set"]
        first_checks = set()
        for key, matches in index.items():
            self.assertEqual(key.split("+"), sorted(key.split("+")))
            for match in matches:
                _, group, n, field, *rest = match["pointer"].split("/")
                profile = doc[group][int(n)]
                self.assertEqual(match["domain"], profile["domain"])
                if match["kind"] == "first_check":
                    self.assertEqual((field, rest), ("first_check", []))
                    self.assertTrue(profile[field].endswith("/" + profile["domain"] + "/first-check.json"))
                    first_checks.add(match["domain"])
                else:
                    self.assertEqual(field, "workflows")
                    row = profile[field][int(rest[0])]
                    self.assertEqual(routes.label(row), match["workflow"])
                    self.assertTrue(row["requires"] and row["stop_if"])
        self.assertEqual(first_checks, {task["domain"] for task in self.catalog["tasks"]})
        self.assertEqual(len(index["json"]), 4)
        self.assertEqual(index["json+pdf"][0]["domain"], "quilting")
        self.assertEqual(index["json+srt+srt"][0]["domain"], "subtitles")
        self.assertNotIn("json+srt", index)
        self.assertNotIn("wif+wif", index)

    def test_exact_lookup_separates_conversion_from_direct_commands(self):
        index = routes.file_index(self.catalog["tasks"])
        cases = {"csv+csv": ("publishing", "plan-table-edits", "convert_and_prepare_revision"),
                 "svg": ("garment", "diagnose-scale", "direct"),
                 "json+json": ("packaging", "audit-sku-ean13", "direct"),
                 "json+wif+wif": ("weaving", "compare-edits", "direct")}
        for key, expected in cases.items():
            with self.subTest(key=key):
                match, = index[key]
                self.assertEqual((match["domain"], match["workflow"], match["kind"]), expected)
        tasks = copy.deepcopy(self.catalog["tasks"])
        garment = next(t for t in tasks if t["domain"] == "garment")
        next(w for w in garment["workflows"] if w["command"] == "diagnose-scale")["option"] = "--another"
        with self.assertRaisesRegex(ValueError, "Missing workflow"):
            routes.file_index(tasks)

    def test_caller_checks_have_direct_links(self):
        profiles = json.loads((SITE / "workflows.json").read_bytes())["profiles"]
        for domain, command, terms in [
            ("publishing", "plan-table-edits", ("edits[i].changes", "price strings", "approvals")),
            ("weaving", "compare-edits", ("result.matches", "result.original_sha256", "result.exported_sha256")),
            ("garment", "diagnose-scale", ("result.reason", "indeterminate", "both axes")),
            ("packaging", "compare-font-sizes", ("printable ASCII", "decoded EAN-13")),
            ("packaging", "audit-sku-ean13", ("scanning artwork", "result.entries[]")),
            ("stained-glass", "seam-range", ("result.suggestion", "null", "x_mm", "validate")),
            ("quilting", "compare-fabric-widths", ("scenarios[].feasible", "purchase_ticks")),
        ]:
            profile = next(p for p in profiles if p["domain"] == domain)
            case = next(c for c in profile["workflows"] if c["command"] == command)
            for term in terms:
                self.assertIn(term, case["stop_if"] + " " + case["inspect"])
            page, anchor = profile["review_guides"][command].split("#")
            self.assertEqual(page, profile["guide"].split("#")[0])
            html = (SITE / "tasks" / domain / "index.html").read_text(encoding="utf-8")
            self.assertEqual(html.count(f'id="{anchor}"'), 1)
            self.assertIn(f'href="#{anchor}"', html)

    def test_routes_from_catalog_selection_feed_and_guides(self):
        raw = (SITE / "workflows.json").read_bytes()
        index = json.loads(raw)
        selection = json.loads((SITE / "selection.json").read_bytes())
        feed = json.loads((SITE / "feed.json").read_bytes())
        link = self.catalog["workflow_index"]
        self.assertEqual(selection["workflow_index"], link)
        self.assertEqual(link["sha256"], sha256(raw).hexdigest())
        self.assertEqual(link["url"], feed["home_page_url"] + "workflows.json")
        self.assertTrue(link["repository_copy"].endswith("/main/site/workflows.json"))
        self.assertLess(len(raw), len((SITE / "catalog.json").read_bytes()) // 5)
        self.assertEqual(index, routes.build(self.catalog["tasks"], self.commands))
        checked = routes.validate(self.source, self.commands, self.catalog["tasks"])
        for task, profile, compact, item in zip(self.catalog["tasks"], index["profiles"],
                                                selection["profiles"], feed["items"], strict=True):
            domain = task["domain"]
            with self.subTest(domain=domain):
                cases = checked[domain]["workflows"]
                self.assertEqual(cases, profile["workflows"])
                self.assertEqual(cases, task["workflows"])
                self.assertEqual(profile["installer_sha256"], checked[domain]["installer_sha256"])
                self.assertEqual(profile["version_check"]["expected"], compact["version"])
                self.assertEqual(profile["guide"], item["_adp"]["workflow_guide"])
                self.assertEqual(profile["setup_url"], task["readme_url"])
                self.assertEqual([routes.label(w) for w in cases], compact["workflow_commands"])
                guide = unescape((SITE / "tasks" / domain / "index.html").read_text(encoding="utf-8"))
                self.assertIn('id="workflows"', guide)
                self.assertIn('id="your-files"', guide)
                self.assertIn("workflows.json", guide)
                for case in cases:
                    self.assertIn(case["intent"], item["content_text"])
                    self.assertIn(routes.label(case), guide)
                    for key in routes.FIELDS:
                        self.assertIn(case[key], guide)
                    if "option" in case:
                        self.assertIn(case["option"], (ROOT / "packages" / domain / "README.md")
                                      .read_text(encoding="utf-8"))
        for name in ("index.html", "llms.txt", "discovery/index.html"):
            self.assertIn("workflows.json", (SITE / name).read_text(encoding="utf-8"))

    def test_reject_wrong_versions_commands_and_missing_limits(self):
        for key, value in [("command", "unavailable"), ("option", "--opt 1"), ("stop_if", " "),
                           ("experimental", 1), ("shell", "unexpected")]:
            candidate = copy.deepcopy(self.source)
            next(iter(candidate["domains"].values()))["workflows"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                routes.validate(candidate, self.commands, self.catalog["tasks"])
        for key, value in [("version", "0.0.0"), ("installer_sha256", "0" * 64), ("workflows", [])]:
            candidate = copy.deepcopy(self.source)
            next(iter(candidate["domains"].values()))[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                routes.validate(candidate, self.commands, self.catalog["tasks"])

    def test_reject_missing_coverage_and_duplicate_routes(self):
        for change in ["release", "coverage", "duplicate"]:
            candidate = copy.deepcopy(self.source)
            key = next(iter(candidate["domains"]))
            if change == "release":
                candidate["release"] = "0.0.0"
            elif change == "coverage":
                del candidate["domains"][key]
            else:
                rows = candidate["domains"][key]["workflows"]
                rows.append(rows[0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                routes.validate(candidate, self.commands, self.catalog["tasks"])

    def test_render_escapes_text(self):
        case = copy.deepcopy(next(iter(self.source["domains"].values()))["workflows"][0])
        case["intent"] = "<untrusted>"
        self.assertIn("&lt;untrusted&gt;", routes.render([case]))
