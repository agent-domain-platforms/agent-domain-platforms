# SPDX-License-Identifier: Apache-2.0
"""Check navigation and guard against misleading comparisons."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import build_discovery_site as site
import comparison_notes as notes
import workflow_routes

SITE = Path(__file__).resolve().parents[1] / "site"


def sample(name):
    return json.loads((notes.SOURCE / (name + ".json")).read_bytes())


class ComparisonTests(unittest.TestCase):
    def test_each_command_leads_to_verified_evidence(self):
        catalog = json.loads((SITE / "catalog.json").read_bytes())
        index = json.loads((SITE / "workflows.json").read_bytes())
        linked = set()
        for profile, task in zip(index["profiles"], catalog["tasks"], strict=True):
            for command, record in profile.get("comparisons", {}).items():
                domain = task["domain"]
                linked.add((domain, command))
                self.assertEqual(record["package_version"], task["version"])
                self.assertEqual(record["input_kind"], "synthetic")
                self.assertEqual(command, workflow_routes.label(record))
                self.assertIn(command, [workflow_routes.label(r) for r in profile["workflows"]])
                note, = [n for n in task["additional_checks"]
                         if "comparison" in n and workflow_routes.label(n["comparison"]) == command]
                self.assertEqual(note["comparison"], record)
                self.assertEqual(record["guide"], note["url"] + "#comparison")
                self.assertEqual(record["evidence_url"], note["url"] + "comparison.json")
                raw = (SITE / record["evidence_url"].removeprefix(site.BASE)).read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), record["sha256"])
                self.assertEqual(json.loads(raw)["domain"], domain)
                for url in (task["url"], task["integration_example"]["url"], site.BASE + "ko/",
                            site.BASE + "discovery/"):
                    html = (SITE / url.removeprefix(site.BASE) / "index.html").read_text(encoding="utf8")
                    self.assertIn(record["guide"], html)
                page = (SITE / note["url"].removeprefix(site.BASE) / "index.html").read_text(encoding="utf8")
                self.assertEqual(page.count('id="comparison"'), 1)
                self.assertIn('href="comparison.json"', page)
                self.assertIn('href="replay.json"', page)
        self.assertEqual(linked, {("publishing", "plan-table-edits"), ("weaving", "compare-edits"),
                                  ("garment", "diagnose-scale"), ("packaging", "compare-font-sizes"),
                                  ("subtitles", "review --min-duration-ms"), ("lighting", "suggest-free-slots"),
                                  ("stained-glass", "seam-range"), ("quilting", "compare-fabric-widths")})

    def test_prices_are_text_and_a_refusal_has_no_count(self):
        doc = sample("publishing-csv-to-pdf")
        self.assertIn("<td>000995</td>", notes.catalog_changes(doc))
        for change in ("number", "order", "refusal", "retry"):
            doc = sample("publishing-csv-to-pdf")
            if change == "number":
                doc["after"][0]["price"] = 995
            elif change == "order":
                doc["after"].reverse()
            elif change == "refusal":
                doc["cases"][2]["changed_cells"] = 0
            else:
                doc["cases"][0]["exact_retry_same_response"] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                notes.catalog_changes(doc)

    def test_readable_wif_can_differ_from_the_approved_export(self):
        doc = sample("weaving-repeat")
        html = notes.wif_changes(doc)
        for where in ("Byte 895, line 80, column 5", "Byte 694, line 52, column 3"):
            self.assertIn(where, html)
        for i in (1, 2):
            doc = sample("weaving-repeat")
            doc["cases"][i]["comparison"]["matches"] = True
            with self.subTest(i=i), self.assertRaises(ValueError):
                notes.wif_changes(doc)
        doc = sample("weaving-repeat")
        doc["cases"][2]["comparison"]["first_mismatch"]["byte_column"] -= 1
        with self.assertRaises(ValueError):
            notes.wif_changes(doc)

    def test_exact_seam_position_is_distinct_from_no_solution(self):
        doc = sample("stained-glass-material-limit")
        self.assertIn("4199/60 ≤ x ≤ 70", notes.glass_budget(doc))
        for index, change in ((0, {"nominal_range_mm": None}), (1, {"suggestion": {"x_mm": 70}}),
                              (2, {"nominal_width_mm": "0"})):
            doc = sample("stained-glass-material-limit")
            doc["cases"][index].update(change)
            with self.subTest(index=index), self.assertRaises(ValueError):
                notes.glass_budget(doc)
        doc = sample("stained-glass-material-limit")
        doc["preservation"]["commits"] = 1
        with self.assertRaises(ValueError):
            notes.glass_budget(doc)

    def test_fabric_rounding_and_infeasible_cut(self):
        doc = sample("quilting-fixed-center-panel")
        self.assertIn("130.5", notes.quilt_widths(doc))
        for index, change in ((0, {"strips": 10}), (0, {"purchase_inches": 130}),
                              (1, {"purchase_inches": 0}), (1, {"feasible": True})):
            doc = sample("quilting-fixed-center-panel")
            doc["fabrics"][index]["scenarios"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                notes.quilt_widths(doc)

    def test_only_the_duration_option_links_to_warning_evidence(self):
        html = (SITE / "tasks/subtitles/index.html").read_text(encoding="utf8")
        for command, expected in (("review", False), ("review --min-duration-ms", True)):
            block = html.split(f"</summary><p><code>{command}</code>", 1)[1].split("</details>", 1)[0]
            self.assertEqual("cut-list/#comparison" in block, expected)

    def test_absent_zero_and_exact_duration_thresholds_are_distinct(self):
        for idx, change in ((0, {"warnings": []}), (1, {"warning_fields_present": False}),
                            (2, {"warnings": [{"cue_id": "ko:3", "remaining_ms": 500}]})):
            doc = sample("subtitles-cut-list")
            doc["reviews"][idx].update(change)
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                notes.duration_review(doc)
        doc = sample("subtitles-cut-list")
        doc["cue_arithmetic"][-1]["remaining_ms"] -= 1
        with self.assertRaises(ValueError):
            notes.duration_review(doc)

    def test_slot_end_and_fragmentation_reasons(self):
        for idx, change in ((0, {"candidate": [505, 513]}), (1, {"reason": "no_contiguous_space"}),
                            (3, {"reason": "universe_boundary"})):
            doc = sample("lighting-gdtf-footprint")
            doc["queries"][idx].update(change)
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                notes.slot_ranges(doc)

    def test_sandy_scale_explains_the_css_and_marker_limits(self):
        explanation = notes.scale(sample("garment-scale"))
        guide = (SITE / "tasks/garment/scale/index.html").read_text(encoding="utf-8")
        for text in (explanation, guide):
            for word in ("scalebox metric", "scale(0.5)", "CSS", "<code>pass</code>"):
                self.assertIn(word, text)
        self.assertIn("metric_box_missing", explanation)
        self.assertIn("result.reference.matches_export", explanation)

    def test_unsupported_transform_cannot_acquire_an_inferred_size(self):
        doc = sample("garment-scale")
        doc["cases"][-1]["measured_mm"] = [50, 25]
        with self.assertRaises(ValueError):
            notes.scale(doc)

    def test_label_replay_keeps_the_two_candidate_sets_distinct(self):
        replay = json.loads((SITE / "tasks/packaging/label-fit/replay.json").read_bytes())
        values = replay["observations"]
        site.observed_checks.validate_label_replay(values)
        summary = site.observed_checks.REPLAYS["packaging", "label-fit"]
        self.assertIn("four-size comparison above also tested 4.4 mm", summary)
        sizes = values["candidates"]
        extra = dict(sizes[1], size_mm=4.4)
        for change in ({"candidates": [*sizes[:2], extra, sizes[2]]},
                       {"confirmed_size_mm": 4.4},
                       {"barcode_position_and_region_pixels_match_original_and_all_candidates": False}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                site.observed_checks.validate_label_replay({**values, **change})

    def test_cannot_claim_a_failed_size_or_a_shifted_barcode(self):
        doc = sample("packaging-label-fit")
        doc["comparisons"][-1]["chosen_mm"] = 4
        with self.assertRaises(ValueError):
            notes.label_fit(doc)
        doc = sample("packaging-label-fit")
        doc["barcode_evidence"]["after_confirmed_decoder_bbox_mm"][0] += 1
        with self.assertRaises(ValueError):
            notes.label_fit(doc)

    def test_ambiguous_or_absent_command_is_rejected(self):
        note = {"comparison": {"command": "diagnose-scale"}}
        for rows in ([], [{"command": "diagnose-scale"}] * 2):
            with self.assertRaises(ValueError):
                workflow_routes.comparisons([note], rows)

    def test_option_does_not_leak_into_a_bare_command(self):
        plain = {"command": "review"}
        timed = {**plain, "option": "--min-duration-ms"}
        choices = [plain, timed]
        note = {"comparison": timed}
        self.assertEqual(workflow_routes.comparisons([note], choices), {"review --min-duration-ms": timed})
        self.assertEqual(workflow_routes.comparisons([{"comparison": plain}, note], choices),
                         {"review": plain, "review --min-duration-ms": timed})
        with self.assertRaises(ValueError):
            workflow_routes.comparisons([note], [plain])
        with self.assertRaises(ValueError):
            workflow_routes.comparisons([note, note], choices)
        for bad in ({"command": "review --min-duration-ms"}, {**plain, "option": None},
                    {**plain, "option": "--unknown"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                workflow_routes.comparisons([{"comparison": bad}], choices)
