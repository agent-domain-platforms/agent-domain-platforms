# SPDX-License-Identifier: Apache-2.0
"""End-to-end checks for the four dependency-free checkout workflows."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import source_cli
import try_workflow


ROOT = source_cli.ROOT


class SourceWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="local check ")
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.env = dict(os.environ, PATH=str(self.scratch), PIP_NO_INDEX="1")

    def execute(self, launcher, *args, isolated=True, ok=True):
        flags = ["-I", "-B", "-S"] if isolated else []
        result = subprocess.run(
            [sys.executable, *flags, ROOT / "tools" / launcher, *args],
            cwd=self.scratch, capture_output=True, timeout=90, env=self.env,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr[-500:])
            return json.loads(result.stdout.decode("utf-8"))
        self.assertNotEqual(result.returncode, 0)
        return result.stderr.decode("utf-8", "replace")

    def test_lighting_runner_rejects_mismatched_package_before_import(self):
        package = self.scratch / "package"
        shutil.copytree(ROOT / "packages/lighting/examples", package / "examples")
        script = ROOT / "examples/verified/lighting/run.py"
        for label, name, version in (
            ("wrong-version", "agent-domain-lighting", "99.0.0"),
            ("wrong-package", "other-package", try_workflow.platforms()["lighting"]["version"]),
        ):
            with self.subTest(label=label):
                (package / "pyproject.toml").write_text(
                    f'[project]\nname = "{name}"\nversion = "{version}"\n', encoding="utf-8")
                out = self.scratch / label
                error = self.execute(script, "--package", package, "--out", out,
                                     "--source-cli", ROOT / "tools/source_cli.py", ok=False)
                self.assertIn("lighting", error)
                self.assertFalse((out / "rig.sqlite").exists())

    def test_contracts_with_empty_path(self):
        self.assertEqual(set(source_cli.MODULES), try_workflow.CHECKOUT_DOMAINS)
        for name in sorted(source_cli.MODULES):
            with self.subTest(domain=name):
                definition = try_workflow.platforms()[name]
                identity = self.execute("source_cli.py", name, "--version")["result"]
                self.assertEqual(identity, {"name": definition["name"], "version": definition["version"],
                                            "source": "local-checkout"})
                contract = json.loads((ROOT / definition["capability"]).read_text(encoding="utf-8"))
                data = self.execute("source_cli.py", name, "capabilities")
                if definition["capability_response_pointer"] == "/result":
                    data = data["result"]
                if name == "lighting":
                    self.assertIs(data.pop("ok"), True)
                self.assertEqual(data, contract)
        regular = self.execute("source_cli.py", "weaving", "--version", isolated=False)
        self.assertEqual(regular["result"]["version"], try_workflow.platforms()["weaving"]["version"])

    def test_local_runs_preserve_results_and_match_the_published_checks(self):
        for name in sorted(source_cli.MODULES):
            with self.subTest(domain=name):
                plan = self.execute("try_workflow.py", name, "--plan")
                self.assertTrue(plan["checkout_available"])
                argv = plan["checkout_argv"]
                self.assertEqual(argv[4:8], ["tools/try_workflow.py", name, "--checkout", "--out"])
                run = self.execute("try_workflow.py", *argv[5:])
                self.assertEqual(run["package_source"], "local-checkout")
                sample = ROOT / "examples" / "verified" / name / "sample" / try_workflow.RECEIPT
                self.assertEqual(run["checks"], json.loads(sample.read_text(encoding="utf-8"))["checks"])
                receipt = self.scratch / argv[-1] / try_workflow.RECEIPT
                self.assertEqual(run, json.loads(receipt.read_text(encoding="utf-8")))
                self.assertIn("already exists", self.execute("try_workflow.py", *argv[5:], ok=False))
                check = self.execute("try_workflow.py", name, "--verify", argv[-1])
                self.assertTrue(check["verified"])

    def test_korean_output_even_with_legacy_pipe_default(self):
        self.env["PYTHONIOENCODING"] = "ascii"
        result = self.execute("try_workflow.py", "subtitles", "--checkout", "--out", "bilingual", isolated=False)
        receipt = (self.scratch / "bilingual" / try_workflow.RECEIPT).read_text(encoding="utf-8")
        self.assertTrue(any("\uac00" <= char <= "\ud7a3" for char in receipt))
        self.assertEqual(result, json.loads(receipt))

    def test_unsupported_profiles_stop_before_creating_output(self):
        for name in set(try_workflow.platforms()) - set(source_cli.MODULES):
            self.assertIn("--checkout", self.execute("try_workflow.py", name, "--checkout", "--out", "x", ok=False))
        self.assertIn("PDF extra", self.execute("source_cli.py", "quilting", "review-pdf", ok=False))
        self.execute("try_workflow.py", "lighting", "--checkout", "--cli", "x", "--out", "x", ok=False)
        self.assertFalse((self.scratch / "x").exists())
