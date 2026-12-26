"""Check the public first-use instructions without invoking user commands."""
import copy
import hashlib
import io
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import build_organization_site as organization
import check_commands
import check_skill
import first_checks
import observed_checks
import selection_guide


ROOT = first_checks.ROOT
PLATFORMS = json.loads((ROOT / "capabilities.json").read_text(encoding="utf-8"))["platforms"]
BASE = "https://example.org/"


class FirstChecks(unittest.TestCase):
    def test_current_check_guidance_does_not_request_a_different_package_version(self):
        site = ROOT / "site"
        profiles = json.loads((site / "selection.json").read_bytes())["profiles"]
        by_domain = {p["domain"]: p for p in profiles}
        for package in PLATFORMS:
            domain, version = package["domain"], package["version"]
            intake = json.loads((site / "tasks" / domain / "first-check.json").read_bytes())
            selection = by_domain[domain]
            self.assertEqual(selection["version"], version)
            self.assertEqual(intake["version_check"]["expected"], version)
            # Historical results may name older releases. Current directions must agree.
            for field, text in (("inspect", intake["inspect"]),
                                ("check_before_accepting", selection["check_before_accepting"])):
                with self.subTest(domain=domain, field=field):
                    versions = re.findall(r"\b\d+\.\d+\.\d+(?:a\d+|-alpha\.\d+)\b", text)
                    self.assertFalse(set(versions) - {version})

    def test_organization_accepts_both_reviewed_source_routes(self):
        tag = "v0.1.0-alpha.123"
        base = organization.SOURCE + organization.ORG
        url = f"{base}/tree/{tag}/packages/weaving"
        manifest = f"{base}/releases/download/{tag}/release-manifest.json"
        source = dict(domain="weaving", kind="monorepo", url=url, manifest_url=manifest)
        item = {"source_distribution": source, "first_check": {"release_tag": tag}}
        self.assertEqual(organization.package_source(item, "weaving", "weaving-wif"), url)
        for key, value in (("url", url + "-other"), ("domain", "other"),
                           ("manifest_url", manifest.replace(tag, "old"))):
            with self.subTest(field=key), self.assertRaises(ValueError):
                organization.package_source(dict(item, source_distribution={**source, key: value}),
                                            "weaving", "weaving-wif")
        standalone = organization.SOURCE + "weaving-wif"
        item["source_distribution"] = {"url": standalone}
        self.assertEqual(organization.package_source(item, "weaving", "weaving-wif"), standalone)
        with self.assertRaises(ValueError):
            organization.package_source(item, "weaving", "other")

    def test_command_index_binds_each_package_and_checker(self):
        ref = json.loads((ROOT / "site/catalog.json").read_bytes())["command_check"]
        raw = (ROOT / "site/commands.json").read_bytes()
        self.assertEqual(ref["index_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(ref["sha256"], hashlib.sha256((ROOT / "tools/check_commands.py").read_bytes()).hexdigest())
        index = check_commands.document(raw)
        self.assertEqual(index["release"], json.loads((ROOT / "capabilities.json").read_bytes())["release"])
        self.assertEqual([p["domain"] for p in index["platforms"]], [p["domain"] for p in PLATFORMS])
        for row, platform in zip(index["platforms"], PLATFORMS):
            with self.subTest(domain=row["domain"]):
                self.assertEqual(row["card_url"], platform["released_capability_url"])
                self.assertEqual(row["package"], platform["name"])
                self.assertEqual(row["version"], platform["version"])
                self.assertEqual(row["commands"], sorted(set(row["commands"])))
                self.assertIn(row["capability_argv"][-1], row["commands"])
                self.assertEqual(row["response_pointer"], platform["capability_response_pointer"])
                self.assertRegex(row["card_sha256"], "^[a-f0-9]{64}$")

    def test_capability_comparison_detects_same_version_changes(self):
        for platform in PLATFORMS:
            with self.subTest(domain=platform["domain"]):
                card = check_commands.document((ROOT / platform["capability"]).read_bytes())
                # Exercise the transport independently of the installed release.
                platform = dict(platform)
                platform["version"] = check_commands.identity(platform["domain"], card)[1]
                row = check_commands.make_entry(platform, card)
                reordered = dict(reversed(list(card.items())))
                if row["response_pointer"] == "/result":
                    response = {"ok": True, "result": reordered}
                else:
                    response = reordered
                    if row["domain"] == "lighting":
                        response["ok"] = True
                self.assertEqual(check_commands.compare(row, response), "match")
                self.assertEqual(check_commands.compare(dict(row, package="wrong"), response), "package_mismatch")
                self.assertEqual(check_commands.compare(dict(row, version="old"), response), "version_mismatch")
                reordered["extra_declaration"] = True
                self.assertEqual(check_commands.compare(row, response), "contract_mismatch")
                self.assertEqual(check_commands.compare(row, dict(response, ok=False)), "invalid_response")

    def test_command_checker_refuses_missing_steps_and_invalid_input(self):
        cmd = [sys.executable, "-I", "-S", "-B", str(ROOT / "tools/check_commands.py"), "lighting"]
        for options, payload, code, status in (
            (["--require", "import-patch", "--require", "validate"], b"", 0, "reference"),
            (["--require", "validate", "--require", "no-such-step"], b"", 1, "not_declared"),
            (["--response", "-"], b'{"ok":true,"ok":false,"note":"PRIVATE"}', 2, "invalid_response"),
            (["--response", "-"], b'{"ok":true,"note":"PRIVATE"}', 2, "invalid_response"),
        ):
            proc = subprocess.run(cmd + options, input=payload, capture_output=True, check=False)
            self.assertEqual(proc.returncode, code)
            self.assertEqual(json.loads(proc.stdout)["status"], status)
            self.assertNotIn(b"PRIVATE", proc.stdout + proc.stderr)
        self.assertEqual(check_commands.document(b'\xef\xbb\xbf{"ok":true}'), {"ok": True})
        for bad in (b"[]", b'{"ok":NaN}', b'{"a":1,"a":2}', b" " * (check_commands.LIMIT + 1)):
            with self.assertRaises(ValueError):
                check_commands.document(bad)

    def test_skill_manifest_and_independent_references(self):
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        self.assertEqual(catalog["skill_check"]["sha256"],
                         hashlib.sha256((ROOT / "tools/check_skill.py").read_bytes()).hexdigest())
        index = ROOT / "organization-site/.well-known/agent-skills/index.json"
        served = {s["name"]: s["digest"] for s in json.loads(index.read_bytes())["skills"]}
        for task in catalog["tasks"]:
            domain = task["domain"]
            with self.subTest(domain=domain):
                ref = check_skill.reference(domain)
                path = f"skills/{ref['name']}/SKILL.md"
                source = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
                # CI has the full tag history. A regenerated hash must also match
                # the pinned release, even if both generated indexes were edited.
                if (ROOT / ".git").exists():
                    pinned = subprocess.check_output(
                        ["git", "show", f"{ref['reference']}:{path}"], cwd=ROOT)
                    self.assertEqual(source, pinned)
                self.assertEqual(check_skill.compare(io.BytesIO(source), ref["sha256"]), "match")
                self.assertEqual(check_skill.compare(io.BytesIO(source + b" "), ref["sha256"]), "mismatch")
                self.assertEqual(served.pop(ref["name"]), "sha256:" + ref["sha256"])
                self.assertEqual(ref["source"], "https://raw.githubusercontent.com/agent-domain-platforms/"
                                 f"agent-domain-platforms/{ref['reference']}/{path}")
                page = (ROOT / "site/tasks" / domain / "index.html").read_text(encoding="utf-8")
                self.assertIn(ref["sha256"], page)
                self.assertIn(ref["source"], page)
        for item in organization.independent_guides(catalog["independent_releases"]):
            name = item["optional_agent_skill"]["name"]
            with self.subTest(domain=item["domain"]):
                source = (ROOT / "skills" / name / "SKILL.md").read_bytes().replace(b"\r\n", b"\n")
                self.assertEqual(check_skill.compare(io.BytesIO(source), item["guide_digest"]), "match")
                self.assertEqual(served.pop(name), "sha256:" + item["guide_digest"])
                self.assertIn(item["wheel"]["sha256"].encode(), source)
                self.assertIn(item["released_capability_url"].encode(), source)
        self.assertEqual(served.pop("trpg-session-prep"), "sha256:" + organization.CAMPAIGN_DIGEST)
        self.assertFalse(served)

    def test_skill_checker_reports_only_reference_data(self):
        cmd = [sys.executable, "-I", "-B", str(ROOT / "tools/check_skill.py")]
        for data, status, rc in [(b"", "invalid_input", 2),
                                 (b"not-the-guide" * 100000, "invalid_input", 2),
                                 (b"not-the-guide", "mismatch", 1)]:
            p = subprocess.run(cmd + ["weaving", "--file", "-"], input=data, capture_output=True)
            self.assertEqual((json.loads(p.stdout)["status"], p.returncode), (status, rc))
            self.assertNotIn(b"not-the-guide", p.stdout + p.stderr)
        p = subprocess.run(cmd + ["unknown"], capture_output=True)
        self.assertEqual((json.loads(p.stdout), p.returncode), ({"status": "reference_unavailable"}, 2))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "SKILL.md"
            path.write_bytes((ROOT / "skills/wif-weaving/SKILL.md").read_bytes().replace(b"\r\n", b"\n"))
            p = subprocess.run(cmd + ["weaving", "--file", str(path)], capture_output=True)
            self.assertEqual((json.loads(p.stdout)["status"], p.returncode), ("match", 0))
            p = subprocess.run(cmd + ["quilting", "--file", str(path)], capture_output=True)
            self.assertEqual((json.loads(p.stdout)["status"], p.returncode), ("mismatch", 1))
            self.assertNotIn(str(path).encode(), p.stdout + p.stderr)

    def test_task_search_and_local_reporting_paths(self):
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        report = catalog["optional_feedback"]["local_report"]
        self.assertFalse(catalog["optional_feedback"]["automatic_upload"])
        self.assertEqual(report["sha256"], hashlib.sha256((ROOT / "tools/workflow_report.py").read_bytes()).hexdigest())
        guides = (ROOT / "docs/discovery.md").read_text(encoding="utf-8")
        index = (ROOT / "site/llms.txt").read_text(encoding="utf-8")
        for task in catalog["tasks"]:
            with self.subTest(domain=task["domain"]):
                route = task["discovery"]
                words = route["search_argv"]
                self.assertEqual(words[:5], ["gh", "search", "repos", "--topic", "agent-skills"])
                self.assertTrue(all(" " not in token for token in words))
                self.assertFalse(route["installs"])
                self.assertNotIn("agent-domain-platforms", " ".join(words))
                self.assertIn(" ".join(words), guides)
                self.assertIn(" ".join(words), index)
                preview = route["preview_argv"]
                self.assertEqual(preview[:3], ["gh", "skill", "preview"])
                dist = task["source_distribution"]
                if dist.get("kind") != "monorepo":
                    self.assertEqual("https://github.com/" + preview[3], dist["url"])
                    self.assertEqual(preview[4], task["optional_agent_skill"]["name"] + "@" + dist["commit"])
                step = report["steps"][task["domain"]]
                self.assertEqual(step["reference_version"], task["version"])
                html = (ROOT / "site/tasks" / task["domain"] / "index.html").read_text(encoding="utf-8")
                for cmd in (words, preview, step["describe_argv"]):
                    self.assertIn(" ".join(cmd), html)

    def test_selection_guide_links_published_checks_and_real_evidence(self):
        site = ROOT / "site"
        contents = (site / "selection.json").read_bytes()
        index = json.loads(contents)
        full = (site / "catalog.json").read_bytes()
        catalog = json.loads(full)
        self.assertLess(len(contents), len(full) // 10)
        self.assertEqual(catalog["selection"]["sha256"], hashlib.sha256(contents).hexdigest())
        self.assertTrue(catalog["selection"]["repository_copy"].endswith("/main/site/selection.json"))
        url = catalog["selection"]["url"]
        base = url.removesuffix("selection.json")
        for parent in (site, ROOT / "organization-site"):
            self.assertIn(url, (parent / "llms.txt").read_text(encoding="utf-8"))
            self.assertIn("selection.json", (parent / "index.html").read_text(encoding="utf-8"))
        tasks = {t["domain"]: t for t in catalog["tasks"]}
        self.assertEqual(len(tasks), len(index["profiles"]))
        for item in index["profiles"]:
            domain = item["domain"]
            with self.subTest(domain=domain):
                task = tasks.pop(domain)
                self.assertEqual(item["version"], task["version"])
                self.assertEqual(item["guide"], task["url"])
                self.assertEqual(item["package"], task["name"])
                self.assertEqual(item["skill_url"], task["optional_agent_skill"]["url"])
                self.assertEqual(item["skill_sha256"], task["optional_agent_skill"]["sha256"])
                recipe = task["integration_example"]
                self.assertEqual(item["integration"], {k: recipe[k] for k in ("url", "mode")})
                self.assertTrue(recipe["url"].startswith(base + "integrations/"))
                page = (site / recipe["url"][len(base):] / "index.html").read_text(encoding="utf-8")
                self.assertIn(recipe["script_url"], page)
                script = ROOT / recipe["script_url"].split("/blob/main/")[1]
                self.assertEqual(hashlib.sha256(script.read_bytes()).hexdigest(), recipe["script_sha256"])
                if domain in ("quilting", "lighting"):
                    self.assertEqual(recipe["mode"], "sample_readback")
                    self.assertIsNone(recipe["cli_version"])
                    self.assertIn("without running the CLI", page)
                else:
                    self.assertEqual(recipe["mode"], "package_workflow")
                    self.assertEqual(recipe["cli_version"], item["version"])
                    self.assertIn(task["release_assets"][0]["filename"], page)
                    if domain in ("publishing", "garment"):
                        self.assertIn(item["version"], script.read_text(encoding="utf-8"))
                        capability = task["released_capability_url"].replace(
                            "https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/",
                            "https://github.com/agent-domain-platforms/agent-domain-platforms/blob/")
                        self.assertIn(capability, page)
                        self.assertIn(task["first_check"]["release_tag"], capability)
                check, example = item["first_check"], item["example"]
                self.assertEqual(check["url"], task["first_check"]["json_url"])
                self.assertIn(example["guide"], [s["url"] for s in task["additional_checks"]])
                for target, sha in [(check["url"], check["sha256"]),
                                    (example["evidence"], example["sha256"])]:
                    self.assertTrue(target.startswith(base + "tasks/" + domain + "/"))
                    payload = (site / target[len(base):]).read_bytes()
                    self.assertEqual(sha, hashlib.sha256(payload).hexdigest())
                proof = json.loads(payload)
                selection_guide.check_value(proof, example["pointer"], example["expected"])
                self.assertIn(example["evidence"], (site / "index.html").read_text(encoding="utf-8"))
        self.assertFalse(tasks)

    def test_selection_checks_reject_missing_or_mistyped_evidence(self):
        sample = {"checks": [{"a/b~c": False}, {"count": 6}]}
        selection_guide.check_value(sample, "/checks/0/a~1b~0c", False)
        for path, value in (("/checks/0/a~1b~0c", 0), ("/checks/1/count", "6"),
                            ("/checks/1/count", 7), ("/checks/01/count", 6),
                            ("/checks/-1/count", 6), ("/checks/2/count", 6),
                            ("/checks/1", {}), ("/unknown", False), ("/~2", False)):
            with self.subTest(pointer=path), self.assertRaises(ValueError):
                selection_guide.check_value(sample, path, value)

    def test_agent_feed_matches_published_contracts(self):
        site = ROOT / "site"
        feed = json.loads((site / "feed.json").read_bytes())
        catalog = json.loads((site / "catalog.json").read_bytes())
        base = "https://agent-domain-platforms.github.io/agent-domain-platforms/"
        self.assertEqual(feed["version"], "https://jsonfeed.org/version/1.1")
        self.assertEqual(feed["feed_url"], base + "feed.json")
        self.assertIn(feed["feed_url"], (site / "llms.txt").read_text(encoding="utf-8"))
        home = (site / "index.html").read_text(encoding="utf-8")
        self.assertIn('rel="alternate" type="application/feed+json" href="' + feed["feed_url"] + '"', home)
        self.assertEqual(len(feed["items"]), len(catalog["tasks"]))
        by_url = {row["url"]: row for row in feed["items"]}
        self.assertEqual(len(set(row["id"] for row in feed["items"])), len(by_url))
        for task in catalog["tasks"]:
            item = by_url[task["url"]]
            proof = task["worked_example"]
            check = task["first_check"]
            meta = item["_adp"]
            with self.subTest(task=task["domain"]):
                self.assertEqual(item["id"], task["url"] + "#" + task["version"])
                self.assertEqual(meta["package"], task["name"])
                self.assertEqual(meta["version"], task["version"])
                self.assertEqual(meta["version_check"], check["version_check"])
                self.assertEqual(meta["setup_url"], check["setup_url"])
                self.assertEqual(meta["release_install"], check["release_install"])
                self.assertIn(check["limit"], item["content_text"])
                self.assertIn(proof["after"], item["content_text"])
                self.assertEqual(meta["example_source"], proof["source_commit"])
                self.assertEqual(meta["example_input"], "synthetic")
                for field, link in (("first_check", check["json_url"]), ("result", proof["evidence_url"])):
                    self.assertEqual(meta[field]["url"], link)
                    self.assertTrue(link.startswith(base))
                    local = (site / link[len(base):]).read_bytes()
                    self.assertEqual(meta[field]["sha256"], hashlib.sha256(local).hexdigest())

    def test_plain_text_indexes_pair_every_first_check_with_its_package(self):
        tasks = json.loads((ROOT / "site/catalog.json").read_bytes())["tasks"]
        for folder in ("site", "organization-site"):
            lines = (ROOT / folder / "llms.txt").read_text(encoding="utf-8").splitlines()
            for task in tasks:
                with self.subTest(index=folder, domain=task["domain"]):
                    card = task["first_check"]
                    rows = [line for line in lines if card["json_url"] in line]
                    self.assertEqual(len(rows), 1)
                    check = card["version_check"]
                    self.assertIn(f'[{task["name"]} {check["expected"]}]({card["setup_url"]})', rows[0])
                    self.assertIn(json.dumps(check["argv"]), rows[0])
                    self.assertIn(check["json_pointer"], rows[0])

    def test_each_measurement_identifies_the_current_package_and_setup(self):
        tasks = ROOT / "site/tasks"
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        visited = set()
        for task in catalog["tasks"]:
            root = tasks / task["domain"]
            check = json.loads((root / "first-check.json").read_bytes())
            self.assertEqual(check["version_check"]["expected"], task["version"])
            self.assertEqual(check["setup_url"], task["readme_url"])
            self.assertIn('id="your-files"', (root / "index.html").read_text(encoding="utf-8"))
            self.assertTrue(task["additional_checks"])
            for note in task["additional_checks"]:
                path = root / note["url"].rstrip("/").split("/")[-1] / "index.html"
                visited.add(path)
                with self.subTest(path=path.relative_to(tasks)):
                    html = path.read_text(encoding="utf-8")
                    self.assertIn(f'Current package <code>{task["name"]} {task["version"]}</code>', html)
                    self.assertIn(f'href="{check["setup_url"]}"', html)
                    self.assertIn('href="../first-check.json"', html)
                    self.assertIn('href="../#your-files"', html)
        self.assertEqual(visited, set(tasks.glob("*/*/index.html")))

    def test_publishing_catalog_distinguishes_csv_and_photo_inputs(self):
        site = ROOT / "site"
        catalog = json.loads((site / "catalog.json").read_bytes())
        task = next(t for t in catalog["tasks"] if t["domain"] == "publishing")
        entry = next(n for n in task["additional_checks"] if n["url"].endswith("/csv-to-pdf/"))
        instructions = json.loads((site / "tasks/publishing/first-check.json").read_bytes())
        self.assertEqual(instructions["table_csv"], {"guide": entry["url"], **entry["prepare"]})
        self.assertEqual(instructions["fixed_card_input_check"]["profile"], "fixed-card-a4@2")
        self.assertEqual(entry["prepare"]["profile"], "catalog-table-a4@1")
        proofs = {f["url"]: f["sha256"] for f in entry["files"]}
        for name in ("before.pdf", "after.pdf"):
            pdf = (site / "tasks/publishing/csv-to-pdf" / name).read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-"))
            self.assertEqual(hashlib.sha256(pdf).hexdigest(), proofs[entry["url"] + name])
        self.assertIn(entry["url"], (site / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn(entry["url"], (site / "llms.txt").read_text(encoding="utf-8"))
        self.assertIn(entry["evidence_url"], catalog["data_copies"])
        base = "examples/decisions/publishing/table-csv/"
        command = entry["prepare"]["argv_template"]
        self.assertEqual(command, ["python", "-I", "-S", "-B", base + "csv_to_init.py",
                                   "--input", "<csv>", "--output", "<new-request.json>"])
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "new request.json"
            args = [sys.executable, *command[1:5], "--input", base + "sample.csv", "--output", output]
            first = json.loads(subprocess.check_output(args, cwd=ROOT, timeout=30))
            self.assertEqual(first["status"], entry["prepare"]["success"])
            saved = output.read_bytes()
            request = json.loads(saved)
            self.assertEqual(request["profile"], entry["prepare"]["profile"])
            rows = request["data"]["rows"]
            self.assertEqual([r["id"] for r in rows], ["Item-001", "007", "item_003"])
            self.assertEqual([r["price"] for r in rows], ["001490", "002690", "000325"])
            retry = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=30)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(json.loads(retry.stdout)["status"], entry["prepare"]["refusal"])
            self.assertEqual(output.read_bytes(), saved)

    def test_fresh_export_checks_are_separate_from_saved_examples(self):
        site = ROOT / "site"
        tasks = json.loads((site / "catalog.json").read_bytes())["tasks"]
        expected = {
            "quilting": (["adp-quilting", "verify-export", "{kit_json}"], "/valid"),
            "lighting": (["adp-lighting", "--store", "{store}", "verify-csv",
                          "--revision", "{revision}", "--file", "{handoff_csv}"], "/ok"),
        }
        self.assertEqual({t["domain"] for t in tasks if "fresh_export_check" in t["integration_example"]},
                         set(expected))
        for task in tasks:
            domain = task["domain"]
            if domain not in expected:
                continue
            with self.subTest(domain=domain):
                recipe = task["integration_example"]
                self.assertIsNone(recipe["cli_version"])
                self.assertEqual(recipe["mode"], "sample_readback")
                check = recipe["fresh_export_check"]
                self.assertEqual(check["cli_version"], task["version"])
                argv, pointer = expected[domain]
                self.assertEqual(check["argv_template"], argv)
                self.assertEqual(check["success"]["exit_code"], 0)
                self.assertEqual(check["success"]["json_pointer"], pointer)
                self.assertIs(check["success"]["equals"], True)
                slug = recipe["url"].rstrip("/").split("/")[-1]
                page = (site / "integrations" / slug / "index.html").read_text(encoding="utf-8")
                self.assertIn(task["version"], page)
                self.assertIn("verify-export" if domain == "quilting" else "verify-csv", page)

    def test_legacy_integrations_keep_release_matched_capabilities(self):
        prefix = "https://github.com/agent-domain-platforms/agent-domain-platforms/blob/"
        for slug, version, path in (
            ("typst-publishing", "4", "publishing/src/agent_domain_publishing/capability.json"),
            ("freesewing-sandy", "3", "garment/capability.json"),
        ):
            html = (ROOT / "site" / "integrations" / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn(f"{prefix}v0.1.0-alpha.{version}/packages/{path}", html)
            self.assertNotIn(f"{prefix}main/packages/{path}", html)
            self.assertIn(f"{prefix}main/examples/decisions/", html)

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

    def test_release_install_and_integration_routes(self):
        site = ROOT / "site"
        tasks = json.loads((site / "catalog.json").read_bytes())["tasks"]
        self.assertEqual(len(tasks), len(PLATFORMS))
        for task in tasks:
            with self.subTest(domain=task["domain"]):
                card = task["first_check"]
                install = card["release_install"]
                self.assertTrue(install["requires_verified_archive"])
                self.assertEqual(install["local_argv"][-1], "./" + install["filename"])
                self.assertEqual(card["release_readme_url"], task["release_readme_url"])
                self.assertIn("/blob/" + card["release_tag"] + "/", card["release_readme_url"])
                self.assertIn("/blob/" + first_checks.setup_ref(card["release_tag"]) + "/", card["setup_url"])
                page = (site / "tasks" / task["domain"] / "index.html").read_text(encoding="utf-8")
                for field in ("filename", "url", "sha256", "size_bytes"):
                    self.assertEqual(install[field], task["release_assets"][0][field])
                for field in ("url", "sha256", "manifest_url", "checksums_url"):
                    self.assertIn(install[field], page)
                self.assertIn(" ".join(install["local_argv"]), page)
                slug = task["integration_example"]["url"].rstrip("/").split("/")[-1]
                self.assertIn(f"../../integrations/{slug}/", page)
                self.assertTrue((site / "integrations" / slug / "index.html").is_file())
                self.assertTrue((ROOT / "integrations" / slug).is_dir())
        self.assertEqual(first_checks.setup_ref("v1.2.3"), "v1.2.3")

    def test_skill_setup_matches_reviewed_guide_and_install_asset(self):
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        for task in catalog["tasks"]:
            skill = ROOT / "skills" / task["optional_agent_skill"]["name"] / "SKILL.md"
            body = skill.read_text(encoding="utf-8")
            installs = [asset for asset in task["release_assets"]
                        if asset["filename"].endswith((".whl", ".tgz"))]
            with self.subTest(domain=task["domain"], field="guide"):
                self.assertIn(f"({task['readme_url']})", body)
                if task["readme_url"] != task["release_readme_url"]:
                    self.assertNotIn(f"({task['release_readme_url']})", body)
            with self.subTest(domain=task["domain"], field="install"):
                self.assertEqual(len(installs), 1)
                asset, = installs
                self.assertIn(f"({asset['url']})", body)
                self.assertEqual(re.findall(r"expected digest `([a-f0-9]{64})`", body),
                                 [asset["sha256"]])

    def test_reviewed_guides_and_release_card_corrections(self):
        site = ROOT / "site"
        catalog = json.loads((site / "catalog.json").read_bytes())
        commands = json.loads((site / "commands.json").read_bytes())
        if commands["release"] != "0.1.0-alpha.10":
            self.assertTrue(all("capability_corrections" not in task for task in catalog["tasks"]))
            return
        cards = commands["platforms"]
        fingerprints = {card["domain"]: card["card_sha256"] for card in cards}
        rows = {t["domain"]: t for t in catalog["tasks"]}
        for domain, task in rows.items():
            with self.subTest(domain=domain):
                self.assertNotEqual(task["readme_url"], task["release_readme_url"])
                self.assertEqual(task["readme_url"], task["first_check"]["setup_url"])
                note = task.get("capability_corrections")
                if domain not in ("weaving", "garment"):
                    self.assertIsNone(note)
                    continue
                self.assertEqual(note["card_sha256"], fingerprints[domain])
                self.assertEqual(len(note["corrections"]), 5 if domain == "weaving" else 2)
                path = next(p["capability"] for p in PLATFORMS if p["domain"] == domain)
                if (ROOT / ".git").exists():
                    raw = subprocess.check_output(
                        ["git", "show", "refs/tags/v0.1.0-alpha.10:" + path], cwd=ROOT)
                else:
                    raw = (ROOT / path).read_bytes()
                card = check_commands.document(raw)
                self.assertEqual(check_commands.fingerprint(card), note["card_sha256"])
                pointers = set()
                for item in note["corrections"]:
                    self.assertNotEqual(item["archived"], item["reviewed"])
                    pointer = item["json_pointer"]
                    self.assertTrue(pointer.startswith(("/commands/", "/task_intents/")))
                    self.assertNotIn(pointer, pointers)
                    pointers.add(pointer)
                    archived = card
                    for field in pointer[1:].split("/"):
                        archived = archived[int(field)] if isinstance(archived, list) else archived[field]
                    self.assertEqual(archived, item["archived"])

    def test_sample_inputs_are_local_and_complete(self):
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        for task in catalog["tasks"]:
            card = task["first_check"]
            with self.subTest(domain=task["domain"]):
                samples = card["sample_inputs"]
                self.assertEqual(samples["relative_to"], card["cwd"])
                self.assertTrue(samples["synthetic"])
                page = (ROOT / "site/tasks" / task["domain"] / "index.html").read_text(encoding="utf-8")
                for row in samples["files"]:
                    source = ROOT / card["cwd"] / row["source"]
                    self.assertEqual(row["sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
                    self.assertIn(row["url"], page)
                    self.assertIn(row["target"], page)
                    self.assertIn("/blob/" + card["release_tag"] + "/", row["url"])
                spec = {"domain": card["domain"], "inputs": samples["files"]}
                broken = copy.deepcopy(spec)
                broken["inputs"].pop()
                with self.assertRaises(ValueError):
                    first_checks.sample_inputs(card, ROOT, broken)
                for key, value in (("source", "../README.md"), ("mode", "run"),
                                   ("target", "wrong-input.json"), ("required", "true")):
                    broken = copy.deepcopy(spec)
                    broken["inputs"][0][key] = value
                    with self.assertRaises(ValueError):
                        first_checks.sample_inputs(card, ROOT, broken)

    def test_companion_inputs_keep_their_roles(self):
        def inputs(domain):
            card = json.loads((ROOT / "site/tasks" / domain / "first-check.json").read_bytes())
            return {r["target"]: r for r in card["sample_inputs"]["files"]}
        subs = inputs("subtitles")
        for lang in ("ko", "en"):
            self.assertEqual(subs[f"interview.{lang}.srt"]["source"], f"examples/{lang}.srt")
        self.assertEqual(inputs("lighting")["fixture-map.json"]["source"], "examples/mapping.json")
        self.assertEqual(inputs("publishing")["catalog-table.request.json"]["mode"], "wrap")
        self.assertEqual(inputs("stained-glass")["my-pattern.pdf"]["mode"], "generate")
        self.assertNotIn("my-sandy-state.json", inputs("garment"))
        self.assertFalse(inputs("quilting")["cutting-list.pdf"]["required"])

    def test_untrusted_release_install_is_rejected(self):
        for field, bad in (("filename", "../a.whl"), ("url", "https://example.org/a.whl"),
                           ("sha256", "0" * 63), ("size_bytes", 0)):
            item = copy.deepcopy(PLATFORMS[0])
            item["release_assets"][0][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                first_checks.release_install(item, "v" + json.loads((ROOT / "capabilities.json").read_bytes())["release"])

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
