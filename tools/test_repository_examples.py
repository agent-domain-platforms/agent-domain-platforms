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
        self.assertEqual(set(self.examples), {"archives", "genealogy", "photo", "publishing", "quilting"})
        self.assertEqual(self.examples, repository_examples.build(site.OWNER_REPO))
        self.assertEqual(self.examples["quilting"]["expected_by_pointer"]["/per_side/top"], 68)
        self.assertEqual(self.examples["genealogy"]["argv"][-2:], ["--cli", "{cli_path}"])
        self.assertIn("cli_path", self.examples["genealogy"]["bindings"])

    def test_archive_audit_has_independent_setup_and_a_review_exit(self):
        audit = self.examples["genealogy"]["archive_audit"]
        self.assertTrue(audit["source_only"])
        self.assertEqual({f["name"] for f in audit["files"]}, {"audit_media_archive.py", "make_demo.py"})
        for item in audit["files"]:
            self.assertIn(f'/{audit["commit"]}/packages/genealogy/examples/{item["name"]}', item["url"])
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(audit["setup_argv"][-2:], ["demo", "demo"])
        self.assertEqual(audit["argv"][-2:], ["--cli", "{cli_path}"])
        self.assertEqual(audit["expected_exit"], 1)
        self.assertEqual(audit["expected_by_pointer"]["/status"], "findings")
        for page in ["index.html", "ko/index.html", "llms.txt"]:
            self.assertIn(audit["guide_url"], (site.SITE / page).read_text(encoding="utf-8"))

    def test_remote_links_compare_two_distinct_baselines_before_import(self):
        row = self.examples["genealogy"]["remote_references"]
        self.assertTrue(row["source_only"])
        script, = row["files"]
        self.assertTrue(script["url"].endswith(
            f'/{row["commit"]}/packages/genealogy/examples/{script["name"]}'))
        self.assertRegex(script["sha256"], r"^[0-9a-f]{64}$")
        first, second = row["setup_steps"]
        self.assertNotEqual(first["stdout_file"], second["stdout_file"])
        self.assertEqual(row["argv"][-4:], [script["name"], first["stdout_file"],
                                            second["stdout_file"], "received.ged"])
        before, after = (row["sample_inputs"][s["argv"][3]] for s in row["setup_steps"])
        self.assertNotEqual(before, after)
        self.assertEqual(before.replace("?page=1", "?page=2"), after)
        self.assertEqual(row["expected_exit"], 1)
        self.assertEqual(row["expected_by_pointer"]["/counts/changed"], 1)
        for page in ("index.html", "ko/index.html", "llms.txt", "source/genealogy/index.html"):
            self.assertIn(row["guide_url"], (site.SITE / page).read_text(encoding="utf-8"))

    def test_ocr_coverage_has_its_own_verified_inputs(self):
        order = self.examples["archives"]
        coverage = order["ocr_coverage"]
        self.assertTrue(coverage["source_only"])
        self.assertNotEqual(coverage["commit"], order["commit"])
        self.assertNotIn("--ocr", order["argv"])
        self.assertEqual(coverage["argv"], [
            "python", "-I", "-S", "-B", "check-register-order.py",
            "register-ocr-expected.csv", "register-ocr-intake.csv",
            "--ocr", "register-order-ocr.csv",
        ])
        self.assertEqual([f["name"] for f in coverage["files"]],
                         [a for a in coverage["argv"][4:] if a != "--ocr"])
        for item in coverage["files"]:
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(item["url"].endswith(
                f'/{coverage["commit"]}/packages/archives/examples/{item["name"]}'))
        self.assertEqual(coverage["expected_exit"], 0)
        checks = coverage["expected_by_pointer"]
        self.assertIs(checks["/review_required"], True)
        self.assertIs(checks["/order/differs"], False)
        self.assertEqual(checks["/missing_page_ids"], [])
        self.assertEqual(checks["/ocr/missing_page_ids"], ["p10"])
        for page in ("index.html", "ko/index.html", "llms.txt", "source/archives/index.html"):
            self.assertIn(coverage["guide_url"], (site.SITE / page).read_text(encoding="utf-8"))

    def test_expected_exit_does_not_clear_review(self):
        publishing = self.examples["publishing"]
        self.assertEqual(publishing["expected_exit"], 1)
        self.assertEqual(publishing["expected_by_pointer"]["/error/code"], "MIXED_PAGE_GROUPS")
        self.assertEqual(publishing["expected_by_pointer"]["/pages/0/mislabeled_row_ids"], ["011"])
        archives = self.examples["archives"]
        self.assertEqual(archives["expected_exit"], 0)
        self.assertIs(archives["expected_by_pointer"]["/review_required"], True)
        self.assertIs(archives["expected_by_pointer"]["/order/differs"], True)
        for domain in ("genealogy", "quilting"):
            self.assertEqual(self.examples[domain]["expected_exit"], 0)

    def test_photo_equality_alone_cannot_clear_delivery(self):
        row = self.examples["photo"]
        self.assertEqual(row["expected_exit"], 1)
        self.assertIs(row["expected_by_pointer"]["/ok"], False)
        self.assertIs(row["expected_by_pointer"]["/equal_to_each_other"], True)
        self.assertEqual(row["expected_by_pointer"]["/status"], "both_same_wrong")
        self.assertEqual(row["argv"][-1], "--demo")
        self.assertEqual(row["input_argv"], row["argv"][:-1] + [
            "--approved-sha256", "{approved_sha256}", "--first", "{first}", "--second", "{second}",
        ])
        self.assertEqual(set(row["input_bindings"]), {"approved_sha256", "first", "second"})
        self.assertIn("(1 file)", repository_examples.links({"photo": row}))

    def test_pins_and_local_filenames(self):
        for domain, row in self.examples.items():
            with self.subTest(domain=domain):
                self.assertTrue(row["source_only"])
                self.assertRegex(row["commit"], r"^[0-9a-f]{40}$")
                self.assertIn(f"/blob/{row['commit']}/packages/{domain}/README.md#", row["guide_url"])
                self.assertEqual(len(row["files"]), {"archives": 3, "photo": 1}.get(domain, 2))
                self.assertEqual(len(row["files"]), len({item["name"] for item in row["files"]}))
                for item in row["files"]:
                    self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
                    self.assertRegex(item["name"], r"^[a-z0-9_-]+[.](py|json|csv)$")
                    self.assertEqual(item["url"], (
                        f"https://raw.githubusercontent.com/{site.OWNER_REPO}/{row['commit']}/"
                        f"packages/{domain}/examples/{item['name']}"
                    ))
                    self.assertTrue(item["name"] in row["argv"] or item["name"] in row["requires"])

    def test_standalone_examples_keep_different_review_outcomes(self):
        for domain, key, name, code, pointer, value in (
            ("photo", "renamed_exports", "review-renamed-exports.py", 1, "/review_mapping", None),
            ("quilting", "qst_template", "check-qst-template.py", 0, "/fits_as_measured", True),
        ):
            with self.subTest(domain=domain):
                row = dict(repository_examples.extra_checks(self.examples[domain]))[key]
                self.assertTrue(row["source_only"])
                self.assertEqual(row["argv"], ["python", "-I", "-S", "-B", name, "--demo"])
                item, = row["files"]
                self.assertEqual(item["name"], name)
                self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(item["url"].endswith(f'/{row["commit"]}/packages/{domain}/examples/{name}'))
                self.assertEqual(row["expected_exit"], code)
                self.assertIs(row["expected_by_pointer"][pointer], value)
                for page in ("index.html", "ko/index.html", "llms.txt", f"source/{domain}/index.html"):
                    self.assertIn(row["guide_url"], (site.SITE / page).read_text(encoding="utf-8"))

    def test_task_links(self):
        for domain, row in self.examples.items():
            routes = ["index.html", "ko/index.html", "llms.txt", f"source/{domain}/index.html"]
            if domain in ("publishing", "quilting"):
                routes.append(f"tasks/{domain}/index.html")
            for path in routes:
                with self.subTest(route=path, domain=domain):
                    text = (site.SITE / path).read_text(encoding="utf-8")
                    self.assertIn(row["guide_url"], text)
                    self.assertIn("libraries.json", text)
                    self.assertIn("repository_examples", text)
        self.assertEqual(repository_examples.related("unknown", self.examples, ""), "")
