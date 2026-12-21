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

    def test_version_evidence_is_traceable_in_the_catalog_and_at_the_link(self):
        for task in self.tasks:
            guide = Page(task["integration_example"]["url"])
            for example in [task["worked_example"], *task["additional_checks"]]:
                with self.subTest(url=example["evidence_url"]):
                    relative = example["evidence_url"].removeprefix(site.BASE)
                    data = json.loads((SITE / relative).read_bytes())
                    info = example["evidence_version"]
                    if info["pointer"] is None:
                        self.assertIsNone(info["recorded"])
                        self.assertIsNone(info["matches_current"])
                        self.assertTrue({"package_version", "version", "cli_version"}.isdisjoint(data))
                        self.assertIn("Package version absent from this result", "".join(guide.text))
                        continue
                    value = data
                    for part in info["pointer"].removeprefix("/").split("/"):
                        value = value[part]
                    self.assertEqual(info["recorded"], value)
                    self.assertIs(info["matches_current"], value == task["version"])
                    if example is task["worked_example"]:
                        self.assertTrue(info["matches_current"])
                    self.assertIn("Recorded with " + value, "".join(guide.text))

    def test_selection_links_replays_without_relabeling_the_original(self):
        index = json.loads((SITE / "selection.json").read_bytes())
        home = Page(site.BASE)
        plain = (SITE / "llms.txt").read_text(encoding="utf-8")
        seen = set()
        by_domain = {item["domain"]: item for item in index["profiles"]}
        for task in self.tasks:
            domain = task["domain"]
            profile = by_domain[domain]
            case = profile["example"]
            original, = [n for n in task["additional_checks"] if n["evidence_url"] == case["evidence"]]
            self.assertEqual(case["recorded_version"], original["evidence_version"]["recorded"])
            linked = {n["replay"]["evidence_url"]: n for n in task["additional_checks"] if "replay" in n}
            self.assertEqual(len(linked), len(profile["replays"]))
            for row in profile["replays"]:
                with self.subTest(url=row["url"]):
                    note = linked.pop(row["url"])
                    data = (SITE / row["url"].removeprefix(site.BASE)).read_bytes()
                    self.assertEqual(row["sha256"], sha256(data).hexdigest())
                    self.assertEqual(row["version"], json.loads(data)["package_version"])
                    self.assertIn(row["url"], home.links)
                    self.assertIn(note["url"], home.links)
                    self.assertIn(row["url"], plain)
                    self.assertIn(note["url"], plain)
                    seen.add(domain)
            self.assertFalse(linked)
        self.assertEqual(seen, set(by_domain))
        self.assertIsNone(by_domain["subtitles"]["example"]["recorded_version"])
        self.assertNotEqual(by_domain["publishing"]["example"]["guide"] + "replay.json",
                            by_domain["publishing"]["replays"][0]["url"])

    def test_replay_files_preserve_the_original_and_name_the_package(self):
        expected = {"garment": "scale", "lighting": "gdtf-footprint",
                    "packaging": "label-fit", "subtitles": "cut-list",
                    "publishing": "csv-to-pdf", "weaving": "repeat",
                    "stained-glass": "material-limit", "quilting": "fixed-center-panel"}
        found = {}
        for task in self.tasks:
            domain = task["domain"]
            for case in task["additional_checks"]:
                if "replay" not in case:
                    continue
                with self.subTest(url=case["url"]):
                    replay = case["replay"]
                    folder = case["url"].removeprefix(site.BASE)
                    self.assertNotIn(domain, found)
                    found[domain] = folder.rstrip("/").split("/")[-1]
                    self.assertEqual(case["evidence_url"], case["url"] + "verification.json")
                    self.assertEqual(replay["evidence_url"], case["url"] + "replay.json")
                    on_disk = (SITE / folder / "replay.json").read_bytes()
                    doc = json.loads(on_disk)
                    self.assertEqual(doc["domain"], domain)
                    self.assertEqual(doc["package_version"], replay["evidence_version"]["recorded"])
                    self.assertIs(replay["evidence_version"]["matches_current"],
                                  doc["package_version"] == task["version"])
                    self.assertEqual(sha256(on_disk).hexdigest(), replay["sha256"])
                    self.assertEqual(self.catalog["data_copies"][replay["evidence_url"]]["sha256"],
                                     replay["sha256"])
                    self.assertEqual(sha256((SITE / folder / "verification.json").read_bytes()).hexdigest(),
                                     doc["original_sha256"])
                    for url in (case["url"], task["integration_example"]["url"]):
                        page = Page(url)
                        self.assertIn(replay["evidence_url"], page.links)
                        self.assertIn(case["evidence_url"], page.links)
                    self.assertIn(doc["package_version"], "".join(Page(case["url"]).text))
                    self.assertIn(task["cli"], "".join(Page(case["url"]).text))
        self.assertEqual(expected, found)

    def test_replay_outcomes_and_stopping_points(self):
        def observations(domain, slug):
            return json.loads((SITE / "tasks" / domain / slug / "replay.json").read_bytes())["observations"]

        scale = observations("garment", "scale")
        self.assertEqual(scale["doubled_viewBox"]["document_mm"], [50, 25])
        self.assertEqual(scale["missing_reference"]["cli_status"], "indeterminate")
        label = observations("packaging", "label-fit")
        self.assertEqual([c["size_mm"] for c in label["candidates"] if c["validation"] == "pass"], [4.25])
        self.assertTrue(label["barcode_position_and_region_pixels_match_original_and_all_candidates"])
        subs = observations("subtitles", "cut-list")
        self.assertEqual(subs["boundary_cue_count"], 6)
        self.assertEqual(subs["output_cue_counts"], {"ko": 4, "en": 3})
        self.assertFalse(subs["unresolved_validation_valid"])
        self.assertTrue(subs["export_verified"])
        patch = observations("lighting", "gdtf-footprint")
        self.assertEqual(patch["gdtf_checked"]["collision"]["slots"], [7, 8])
        self.assertEqual(patch["correction"]["second_fixture_new_start_slot"], 9)
        self.assertTrue(patch["correction"]["repaired_valid"])
        self.assertFalse(patch["correction"]["repaired_committed"])
        prices = observations("publishing", "csv-to-pdf")
        self.assertEqual(prices["single_csv_direct_edit"]["row_id"], "007")
        self.assertEqual(prices["two_csv_plan_then_apply"]["changed_cells"], 1)
        self.assertTrue(prices["two_csv_plan_then_apply"]["matched_single_csv_pdf_bytes"])
        self.assertEqual(prices["expected_refusals"]["reordered_rows_at_planning"], "ROW_ORDER_CHANGED")
        weave = observations("weaving", "repeat")
        self.assertEqual(weave["input"]["shafts"], 8)
        for row in weave["cases"]:
            expected = 4 if row["policy"]["periodic_picks"] else 3
            for engine in ("cli", "independent"):
                self.assertEqual(row[engine]["longest_crossings"], expected)
                self.assertIs(row[engine]["passed"], expected <= weave["float_limit_crossings"])
        glass = observations("stained-glass", "material-limit")
        self.assertTrue(glass["fixed_seam_with_initial_materials"]["commit_refused"])
        for key, seam in (("keep_materials_if_seam_can_move", 70), ("keep_seam_if_material_can_change", 80)):
            self.assertEqual(glass[key]["seam_x_mm"], seam)
            self.assertEqual(set(glass[key]["independently_verified_formats"]), {"svg", "dxf"})
        cuts = observations("quilting", "fixed-center-panel")["cases"]
        self.assertEqual([(r["width_ticks"], r["pieces_per_strip"], r["purchase_ticks"])
                          for r in cuts], [(204, 3, 396), (203, 2, 540)])

    def test_replay_validation_rejects_wrong_source_and_domain(self):
        check = {"domain": "lighting", "package_version": "0.1.0a3",
                 "original_sha256": sha256(b"input").hexdigest(),
                 "observations": {"passed": False}, "basis": "Synthetic test",
                 "limitations": ["One fixture."]}
        for override in ({"domain": "garment"}, {"original_sha256": "0" * 64},
                         {"package_version": ""}, {"limitations": []}, {"observations": {}}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                site.observed_checks.validate_replay({**check, **override}, "lighting", b"input")

    def test_result_version_does_not_guess_from_release_or_setup(self):
        self.assertEqual(site.evidence_version({"release": "v1.2"}, "1.2"),
                         dict(recorded=None, pointer=None, matches_current=None))
        for field in ("version", "cli_version"):
            self.assertEqual(site.evidence_version({field: {"version": "0.1.0a2"}}, "0.1.0a3"),
                             dict(recorded="0.1.0a2", pointer=f"/{field}/version",
                                  matches_current=False))
        for bad in ({"version": ""}, {"version": 1}, {"version": {}},
                    {"package_version": "1", "version": "2"}):
            with self.assertRaises(ValueError):
                site.evidence_version(bad, "2")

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

    def test_subtitle_readback_and_historical_summary_have_distinct_scopes(self):
        task = next(t for t in self.tasks if t["domain"] == "subtitles")
        description = task["source_distribution"]["description"]
        self.assertIn("checks exported cue timing and text", description)
        self.assertIn("diagnose-timing separately", description)
        summary = next(c for c in task["additional_checks"] if c["url"].endswith("/cut-list/"))
        self.assertIn("original run used adp-subtitles 0.1.0a3", "".join(Page(summary["url"]).text))
        self.assertIsNone(summary["evidence_version"]["recorded"])

    def test_wif_exchange_distinguishes_lost_notes_from_comments(self):
        task = next(t for t in self.tasks if t["domain"] == "weaving")
        result = task["related_workflow_result"]
        record = json.loads((SITE / result["evidence_url"].removeprefix(site.BASE)).read_bytes())
        self.assertEqual(record["recipe"]["sha256"], task["integration_example"]["script_sha256"])
        fixture = (ROOT / "packages/weaving/examples/repeat-boundary.wif").read_bytes()
        self.assertEqual(record["input"]["sha256"], sha256(fixture).hexdigest())
        staged = fixture.replace(b"Opaque free-form payload", b"; Opaque free-form payload")
        staged = staged.replace(b"4 = 1  ; keep the spacing and this comment",
                                b"; keep the spacing and this comment\n4 = 1")
        files = record["files"]
        self.assertEqual(sha256(staged).hexdigest(), files["reader-compatible-input.wif"]["sha256"])
        lines = staged.splitlines()
        self.assertTrue(any(line.startswith(b"Notes=") and b";" in line for line in lines))
        staged_comments = sum(line.lstrip().startswith(b";") for line in lines)
        exchange = record["round_trip"]
        self.assertEqual(exchange["comments_dropped"], staged_comments)
        self.assertIn("TEXT", exchange["removed_sections"])
        self.assertTrue(exchange["geometry_equal"])
        edited = bytearray(staged)
        warp, pick = record["native_byte_offsets_zero_based"]
        self.assertEqual((edited[warp], edited[pick]), (ord("3"), ord("2")))
        edited[warp], edited[pick] = ord("1"), ord("4")
        self.assertEqual(sha256(edited).hexdigest(), files["accepted.wif"]["sha256"])
        self.assertEqual(record["repeat_policy"]["accepted_option"]["longest_crossings"], 3)

    def test_separate_workflow_results_match_their_sources(self):
        found = {}
        for task in self.tasks:
            if "related_workflow_result" not in task:
                continue
            item = task["related_workflow_result"]
            path = SITE / item["evidence_url"].removeprefix(site.BASE)
            page = Page(task["integration_example"]["url"])
            self.assertIn(item["evidence_url"], page.links)
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), item["sha256"])
            doc = found[task["domain"]] = json.loads(path.read_bytes())
            self.assertEqual(doc, json.loads((ROOT / "docs/integrations" / path.name).read_bytes()))
            self.assertEqual(doc["package_version"], item["evidence_version"]["recorded"])
            self.assertEqual(doc["package_version"] == task["version"], item["evidence_version"]["matches_current"])
        self.assertEqual([case["total_mm"] for case in found["garment"]["cases"]], [580, 580])
        labels = found["packaging"]["commands"]
        self.assertEqual([v["status"] for v in labels["compare-font-sizes"]["candidates"]],
                         ["fail", "fail", "pass"])
        self.assertEqual(labels["audit-sku-ean13"]["status"], "review")
        recut = found["subtitles"]["observations"]
        self.assertTrue(recut["verified"])
        self.assertEqual(recut["output_cue_counts"], {"ko": 4, "en": 4})
        for lang, number, end in [("ko", 6, 6650), ("en", 7, 6350)]:
            final = recut["tracks"][lang]["emitted_cues"][-1]
            self.assertEqual((final["source_number"], final["output_number"]), (number, 4))
            self.assertEqual(final["output_ms"], [5800, end])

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
