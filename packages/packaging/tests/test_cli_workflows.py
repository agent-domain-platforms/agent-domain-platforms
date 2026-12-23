# SPDX-License-Identifier: Apache-2.0
"""Black-box CLI checks against independently authored synthetic examples.

Run with: python -m unittest discover -s tests -v
No product implementation is imported, and no expected verdict is derived from it.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


TESTS = Path(__file__).resolve().parent
PACKAGE = TESTS.parent
EXAMPLES = PACKAGE / "examples"


class PackagingCLIWorkflows(unittest.TestCase):
    def setUp(self):
        output_root = TESTS / ".test-output"
        output_root.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="run-", dir=output_root)
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.state = self.work / "state"
        self.temp = self.work / "tmp"
        self.temp.mkdir()
        self.spec_path = EXAMPLES / "approval.json"
        self.spec = json.loads(self.spec_path.read_text(encoding="utf-8"))
        self.gold = json.loads((EXAMPLES / "expected_workflows.json").read_text(encoding="utf-8"))
        self.size_gold = json.loads((TESTS / "font_size_expectations.json").read_text(encoding="utf-8"))
        self.env = os.environ.copy()
        self.env.update(PYTHONDONTWRITEBYTECODE="1", TMP=str(self.temp), TEMP=str(self.temp))
        # The caller chooses source development or an installed wheel. Do not
        # inject src here: that would silently shadow the wheel under test.
        self.command = [sys.executable, "-m", "agent_domain_packaging"]
        self.operation = 0

    def operation_id(self, name):
        self.operation += 1
        return f"{name}-{self.operation}"

    def invoke(self, *args, lose_response=False, with_state=True):
        state_args = ["--state", str(self.state)] if with_state else []
        process = subprocess.run(
            self.command + state_args + [str(arg) for arg in args],
            cwd=PACKAGE,
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        if lose_response:
            # Discard stdout without parsing any result/ID; recover through status/retry.
            self.assertEqual(process.returncode, 0, process.stderr)
            return None
        try:
            envelope = json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"CLI must emit one JSON envelope: {exc}; stdout={process.stdout!r}; stderr={process.stderr!r}")
        self.assertIsInstance(envelope, dict)
        self.assertIsInstance(envelope.get("ok"), bool, envelope)
        if envelope["ok"]:
            self.assertEqual(process.returncode, 0, (envelope, process.stderr))
            self.assertIsInstance(envelope.get("result"), dict, envelope)
        else:
            self.assertNotEqual(process.returncode, 0, envelope)
            self.assertIsInstance(envelope.get("error", {}).get("code"), str, envelope)
        return envelope

    def success(self, *args):
        envelope = self.invoke(*args)
        self.assertTrue(envelope["ok"], envelope)
        return envelope["result"]

    def reject(self, code, *args):
        envelope = self.invoke(*args)
        self.assertFalse(envelope["ok"], envelope)
        self.assertEqual(envelope["error"]["code"], code, envelope)
        return envelope["error"]

    def init(self, source=None):
        return self.success(
            "init", "--svg", source or EXAMPLES / "label.svg", "--spec", self.spec_path,
            "--operation-id", self.operation_id("init"),
        )["revision"]

    def patch(self, revision, field, *changes, operation_id=None):
        return self.success(
            "patch", "--base-revision", revision, "--field", field, *changes,
            "--operation-id", operation_id or self.operation_id("patch"),
        )["revision"]

    def export_validate(self, revision):
        artifact = self.success(
            "export", "--revision", revision, "--operation-id", self.operation_id("export")
        )
        self.assertIsInstance(artifact["artifact"], str)
        self.assertTrue(Path(artifact["path"]).is_absolute(), artifact)
        self.assertTrue(Path(artifact["path"]).is_file(), artifact)
        validation = self.success(
            "validate", "--revision", revision, "--artifact", artifact["artifact"],
            "--operation-id", self.operation_id("validate"),
        )
        self.assertIsInstance(validation["validation"], str)
        self.assertIsInstance(validation["issues"], list)
        return artifact, validation

    def commit(self, revision, validation, operation_id=None):
        return self.success(
            "commit", "--revision", revision, "--validation", validation,
            "--operation-id", operation_id or self.operation_id("commit"),
        )

    def state_counts(self):
        state = self.success("status")
        return {key: state[key] for key in ("revision_count", "artifact_count", "validation_count")}

    def approved_candidate(self):
        imported = self.init()
        revision = self.patch(
            imported, "product", "--text", self.gold["workflow_1"]["steps"][1]["change"]["text"],
            "--x", self.gold["workflow_1"]["steps"][2]["change"]["x"],
        )
        return imported, revision

    def assert_final_pdf(self, artifact, require_safe=True):
        """Observe delivered bytes independently using public PDF/barcode libraries."""
        from pypdf import PdfReader
        from PIL import ImageDraw
        import pypdfium2 as pdfium
        import zxingcpp

        path = Path(artifact["path"])
        reader = PdfReader(path)
        self.assertEqual(len(reader.pages), 1)
        page = reader.pages[0]
        extracted = " ".join((page.extract_text() or "").split())
        for field in self.spec["copy"]:
            self.assertIn(field["expected"], extracted)
        self.assertAlmostEqual(float(page.mediabox.width) * 25.4 / 72, self.spec["canvas_mm"][0], places=2)
        self.assertAlmostEqual(float(page.mediabox.height) * 25.4 / 72, self.spec["canvas_mm"][1], places=2)

        doc = pdfium.PdfDocument(str(path))
        rendered_page = doc[0]
        textpage = rendered_page.get_textpage()
        bitmap = None
        try:
            # Actual glyph bounds, not SVG x/font metadata or the engine's report.
            height_mm = self.spec["canvas_mm"][1]
            copy_glyphs = {field["id"]: [] for field in self.spec["copy"]}
            for index in range(textpage.count_chars()):
                character = textpage.get_text_range(index, 1)
                if not character.strip():
                    continue
                left, bottom, right, top = textpage.get_charbox(index)
                observed = [left * 25.4 / 72, height_mm - top * 25.4 / 72,
                            right * 25.4 / 72, height_mm - bottom * 25.4 / 72]
                cx, cy = (observed[0] + observed[2]) / 2, (observed[1] + observed[3]) / 2
                for field in self.spec["copy"]:
                    region = field["region_mm"]
                    if region[0] <= cx <= region[2] and region[1] <= cy <= region[3]:
                        copy_glyphs[field["id"]].append((character, observed))
            for field in self.spec["copy"]:
                self.assertEqual("".join(char for char, _ in copy_glyphs[field["id"]]),
                                 "".join(field["expected"].split()))
            glyphs = [box for _, box in copy_glyphs["product"]]
            self.assertTrue(glyphs, "No actual product glyphs in the final PDF")
            ink = [min(b[0] for b in glyphs), min(b[1] for b in glyphs),
                   max(b[2] for b in glyphs), max(b[3] for b in glyphs)]
            safe = self.gold["safe_bbox_mm"]
            tolerance = self.spec["cut"]["tolerance_mm"]
            if require_safe:
                self.assertGreaterEqual(ink[0], safe[0] - tolerance)
                self.assertGreaterEqual(ink[1], safe[1] - tolerance)
                self.assertLessEqual(ink[2], safe[2] + tolerance)
                self.assertLessEqual(ink[3], safe[3] + tolerance)

            dpi = self.spec["render_dpi"]
            bitmap = rendered_page.render(scale=dpi / 72)
            image = bitmap.to_pil().convert("RGB")
            region = self.spec["barcode"]["region_mm"]
            crop = image.crop(tuple(round(value * dpi / 25.4) for value in region))
            decoded = zxingcpp.read_barcodes(crop, formats=zxingcpp.BarcodeFormat.EAN13)
            self.assertEqual([symbol.text for symbol in decoded if symbol.valid], [self.gold["barcode_payload"]])
            crop.close()
            # Exact pixels outside the edited field must remain unchanged.
            # This observes quantity, barcode, dieline, and background together.
            product_region = next(field["region_mm"] for field in self.spec["copy"] if field["id"] == "product")
            ImageDraw.Draw(image).rectangle(
                tuple(round(value * dpi / 25.4) for value in product_region), fill="white"
            )
            unedited_pixels_sha256 = hashlib.sha256(image.tobytes()).hexdigest()
            image.close()
            return {"copy_glyphs": copy_glyphs, "product_ink_bbox_mm": ink,
                    "unedited_pixels_sha256": unedited_pixels_sha256}
        finally:
            if bitmap is not None:
                bitmap.close()
            textpage.close()
            rendered_page.close()
            doc.close()

    def assert_pdf_scale_about_anchor(self, before, after, anchor_mm, scale):
        self.assertEqual(after["unedited_pixels_sha256"], before["unedited_pixels_sha256"])
        self.assertEqual(after["copy_glyphs"]["quantity"], before["copy_glyphs"]["quantity"])
        old_glyphs, new_glyphs = before["copy_glyphs"]["product"], after["copy_glyphs"]["product"]
        self.assertEqual(len(old_glyphs), len(new_glyphs))
        for (old_char, old_box), (new_char, new_box) in zip(old_glyphs, new_glyphs):
            self.assertEqual(new_char, old_char)
            for origin, old_value, new_value in zip(anchor_mm * 2, old_box, new_box):
                self.assertAlmostEqual(new_value, origin + (old_value - origin) * scale,
                                       delta=0.03, msg="Actual PDF glyphs must scale about the preserved anchor")

    def test_font_size_comparison_preserves_job_and_replays_only_intact_proofs(self):
        consumer = EXAMPLES / "consumer"
        source = consumer / "input-label.svg"
        original = source.read_bytes()
        self.spec = json.loads((consumer / "approval.json").read_text(encoding="utf-8"))
        self.spec["copy"][0]["min_font_size_mm"] = 4.25
        self.spec_path = self.work / "approved.json"
        self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        approval_bytes = self.spec_path.read_bytes()
        self.gold["safe_bbox_mm"] = [14, 12, 106, 88]
        self.gold["barcode_payload"] = "2345678901234"
        imported = self.init(source)
        previous = self.patch(imported, "product", "--text", "BOTANICAL HAND SOAP REFILL",
                              "--font-size-mm", 4.25)
        prior_pdf, prior_check = self.export_validate(previous)
        self.assertEqual(prior_check["status"], "pass")
        self.commit(previous, prior_check["validation"])
        current = self.patch(previous, "product", "--font-size-mm", 5)
        status_before = self.success("status")
        before = {path.relative_to(self.state): path.read_bytes()
                  for path in self.state.rglob("*") if path.is_file()}

        out = self.work / "proofs"
        args = ("compare-font-sizes", "--revision", current, "--field", "product", "--out", out)
        sizes = ("--font-size-mm", 5, "--font-size-mm", 4, "--font-size-mm", 4.25)
        result = self.success(*args, *sizes)
        self.assertFalse(result["commit_eligible"])
        self.assertEqual(result["revision"], current)
        self.assertEqual(result["anchor_mm"], [33, 28])
        active = self.success("inspect")
        self.assertEqual(result["source_sha256"], active["revision_sha256"])
        self.assertEqual(result["spec_sha256"], active["spec_sha256"])
        candidates = result["candidates"]
        self.assertEqual([(row["font_size_mm"], row["status"]) for row in candidates],
                         [(5, "fail"), (4, "fail"), (4.25, "pass")])
        self.assertIn("TEXT_UNSAFE", [issue["code"] for issue in candidates[0]["issues"]])
        self.assertEqual({issue["origin"] for issue in candidates[1]["issues"]
                          if issue["code"] == "FONT_TOO_SMALL"}, {"svg", "pdf"})
        self.assertIsNone(candidates[0]["pdf"])
        self.assertIsNone(candidates[1]["pdf"])
        self.assertFalse(candidates[2]["issues"])
        proof = candidates[2]["pdf"]
        path = Path(proof["path"])
        self.assertEqual(list(out.glob("*.pdf")), [path])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), proof["sha256"])
        self.assert_final_pdf(proof)

        saved = {item.name: (item.read_bytes(), item.stat().st_mtime_ns) for item in out.iterdir()}
        self.assertEqual(self.success(*args, *sizes), result)
        self.assertEqual({item.name: (item.read_bytes(), item.stat().st_mtime_ns) for item in out.iterdir()}, saved)
        self.reject("COMPARISON_OUTPUT_CONFLICT", *args, "--font-size-mm", 4.25)
        self.reject("INVALID_ARGUMENT", *args, "--font-size-mm", 5, "--font-size-mm", 5.0)

        receipt_path = out / "comparison.json"
        original_receipt = receipt_path.read_bytes()
        for row, key in ((0, "issues"), (2, "candidate_svg_sha256"), (2, "pdf_observations")):
            with self.subTest(missing_comparison_field=key):
                receipt = json.loads(original_receipt)
                del receipt["result"]["candidates"][row][key]
                changed = json.dumps(receipt).encode("utf-8")
                receipt_path.write_bytes(changed)
                self.reject("INVALID_COMPARISON_RECEIPT", *args, *sizes)
                self.assertEqual(receipt_path.read_bytes(), changed)
        receipt = json.loads(original_receipt)
        receipt["result"]["anchor_mm"][0] += 1
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        self.reject("INVALID_COMPARISON_RECEIPT", *args, *sizes)
        receipt = json.loads(original_receipt)
        receipt["result"]["candidates"][2].update(status="fail", pdf=None)
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        self.reject("INVALID_COMPARISON_RECEIPT", *args, *sizes)
        receipt_path.write_bytes(original_receipt)
        self.assertEqual(self.success(*args, *sizes), result)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), proof["sha256"])

        no_proofs = self.work / "no-proofs"
        no_pass = (*args[:-1], no_proofs, "--font-size-mm", 4, "--font-size-mm", 100_000_000)
        no_pass_result = self.success(*no_pass)
        self.assertEqual([row["status"] for row in no_pass_result["candidates"]], ["fail", "unknown"])
        self.assertEqual(no_pass_result["candidates"][1]["issues"][0]["code"], "FONT_SIZE_UNVERIFIABLE")
        self.assertEqual(self.success(*no_pass), no_pass_result)
        self.assertEqual(list(no_proofs.iterdir()), [no_proofs / "comparison.json"])

        self.assertEqual(self.success("status"), status_before)
        self.assertEqual({item.relative_to(self.state): item.read_bytes()
                          for item in self.state.rglob("*") if item.is_file()}, before)
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(self.spec_path.read_bytes(), approval_bytes)

        self.reject("STALE_VALIDATION", "commit", "--revision", current, "--validation",
                    result["comparison_id"], "--operation-id", "commit-comparison")
        selected = self.patch(current, "product", "--font-size-mm", 4.25)
        selected_pdf, selected_check = self.export_validate(selected)
        self.assertEqual(selected_pdf["artifact_sha256"], proof["sha256"])
        self.assertEqual(selected_check["status"], "pass")
        self.assertEqual(self.success("status")["committed_revision"], previous)
        self.assertEqual(hashlib.sha256(Path(prior_pdf["path"]).read_bytes()).hexdigest(),
                         prior_pdf["artifact_sha256"])
        self.assertEqual(self.success(*args, *sizes), result)
        path.write_bytes(b"tampered")
        self.reject("COMPARISON_PROOF_MISMATCH", *args, *sizes)
        self.assertEqual(path.read_bytes(), b"tampered")

    def alpha4_inputs(self):
        inputs = self.work / "inputs"
        subprocess.run([sys.executable, str(EXAMPLES / "alpha4" / "prepare.py"), str(inputs)],
                       check=True, timeout=30)
        return inputs

    def test_ean13_quiet_zones_distinguish_decodable_outputs_and_gate_commit(self):
        inputs = self.alpha4_inputs()
        self.spec_path = inputs / "quiet-approval.json"
        self.spec = json.loads(self.spec_path.read_text(encoding="utf-8"))
        clean = self.init(inputs / "quiet-clean.svg")
        clean_art, clean_result = self.export_validate(clean)
        self.assertEqual(clean_result["status"], "pass", clean_result["issues"])
        measurement = clean_result["pdf"]["observations"]["barcode_quiet_zone"]
        self.assertAlmostEqual(measurement["module_width_mm"], 0.5, delta=0.001)
        self.assertAlmostEqual(measurement["sides"]["left"]["required_mm"], 5.5, delta=0.001)
        self.assertAlmostEqual(measurement["sides"]["right"]["required_mm"], 3.5, delta=0.001)
        self.assert_final_pdf(clean_art)
        self.commit(clean, clean_result["validation"])

        for name in ("blocked", "low-resolution", "invalid-rule", "legacy-without-rule"):
            with self.subTest(name=name):
                self.state = self.work / name
                self.spec = json.loads((inputs / "quiet-approval.json").read_text(encoding="utf-8"))
                if name == "low-resolution":
                    self.spec["render_dpi"] = 150  # Still decodes, but 0.5 mm < 4 pixels.
                elif name == "invalid-rule":
                    self.spec["barcode"]["quiet_zone"]["left_modules"] = True
                elif name == "legacy-without-rule":
                    del self.spec["barcode"]["quiet_zone"]
                self.spec_path = self.work / f"{name}.json"
                self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
                source = inputs / f"quiet-{'clean' if name == 'low-resolution' else 'blocked'}.svg"
                if name == "invalid-rule":
                    self.reject("UNSUPPORTED_INPUT", "init", "--svg", source, "--spec", self.spec_path,
                                "--operation-id", "invalid-rule")
                    self.assertEqual(self.success("status", "--operation-id", "invalid-rule")["status"], "failed")
                    continue
                revision = self.init(source)
                # Check that an actual candidate cannot acquire a new confirmed HEAD.
                candidate = self.patch(revision, "product", "--x", "36")
                artifact, verdict = self.export_validate(candidate)
                self.assert_final_pdf(artifact)
                if name == "legacy-without-rule":
                    self.assertEqual(verdict["status"], "pass", verdict["issues"])
                    self.assertNotIn("barcode_quiet_zone", verdict["pdf"]["observations"])
                    continue
                quiet = verdict["pdf"]["observations"]["barcode_quiet_zone"]
                if name == "low-resolution":
                    self.assertEqual(verdict["status"], "unknown", verdict["issues"])
                    self.assertEqual(quiet["status"], "unknown")
                    self.assertIn("BARCODE_QUIET_ZONE_UNVERIFIABLE", [item["code"] for item in verdict["issues"]])
                else:
                    self.assertEqual(verdict["status"], "fail", verdict["issues"])
                    intrusions = {item["observed"]["side"]: item for item in verdict["issues"]
                                  if item["code"] == "BARCODE_QUIET_ZONE_INTRUSION"}
                    self.assertEqual(set(intrusions), {"left", "right"})
                    for side, expected in (("left", (23, 71, 25, 72)), ("right", (76, 71, 77, 72))):
                        for actual, coordinate in zip(intrusions[side]["bbox_mm"], expected):
                            self.assertAlmostEqual(actual, coordinate, delta=0.08)
                self.reject("VALIDATION_FAILED", "commit", "--revision", candidate,
                            "--validation", verdict["validation"], "--operation-id", "blocked-confirm")
                self.assertEqual(self.success("status")["committed_revision"], revision)

    def test_sku_ean13_audit_flags_both_distinct_skus_without_writing(self):
        inputs = self.alpha4_inputs()
        first, second = inputs / "approval-a.json", inputs / "approval-b.json"
        second_spec = json.loads(second.read_text(encoding="utf-8"))
        variants = {}
        for name, value in {"shared": "1234567890135", "leading": "0123456789012",
                            "wrong_checksum": "0123456789013", "numeric": 123456789012}.items():
            spec = {**second_spec, "barcode": {**second_spec["barcode"], "expected": value}}
            path = inputs / f"{name}.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            variants[name] = path
        duplicate = inputs / "duplicate-key.json"
        duplicate.write_text('{"schema_version":"2",'+second.read_text(encoding="utf-8").lstrip()[1:],
                             encoding="utf-8")
        self.init()
        old = self.success("status")
        before = {path: path.read_bytes() for path in self.work.rglob("*") if path.is_file()}

        def audit(left, right):
            return self.invoke("audit-sku-ean13", "--spec", left, "--spec", right, with_state=False)

        distinct = audit(first, second)["result"]
        self.assertEqual(distinct["status"], "pass")
        self.assertEqual(distinct["issues"], [])
        self.assertEqual([(row["sku_id"], row["ean13"]) for row in distinct["entries"]],
                         [("REFILL-A", "1234567890135"), ("REFILL-B", "1234567890142")])
        collision = audit(first, variants["shared"])["result"]
        self.assertEqual(collision["status"], "review")
        self.assertEqual([(row["index"], row["sku_id"], row["status"]) for row in collision["entries"]],
                         [(0, "REFILL-A", "review"), (1, "REFILL-B", "review")])
        self.assertEqual(collision["issues"], [{"code": "EAN13_SHARED_BY_MULTIPLE_SKUS",
                                              "ean13": "1234567890135", "input_indexes": [0, 1]}])
        self.assertEqual(collision["entries"][1]["input_sha256"],
                         hashlib.sha256(before[variants["shared"]]).hexdigest())
        self.assertEqual(audit(first, variants["shared"])["result"], collision)
        self.assertEqual(audit(variants["leading"], first)["result"]["entries"][0]["ean13"],
                         "0123456789012")
        for operand in (variants["wrong_checksum"], variants["numeric"], duplicate):
            with self.subTest(invalid_approval=operand.name):
                error = audit(first, operand)["error"]
                self.assertEqual((error["code"], error["input_index"]), ("UNSUPPORTED_INPUT", 1))
        self.assertEqual(audit(first, first)["error"]["code"], "DISTINCT_SKUS_REQUIRED")
        self.assertEqual(audit(first, inputs / "missing.json")["error"]["code"], "APPROVAL_READ_ERROR")
        self.reject("INVALID_ARGUMENT", "audit-sku-ean13", "--spec", first, "--spec", second)
        self.assertEqual(self.success("status"), old)
        self.assertEqual({path: path.read_bytes() for path in self.work.rglob("*") if path.is_file()}, before)

    def test_two_generated_skus_bind_distinct_approval_output_and_evidence(self):
        inputs = self.alpha4_inputs()
        template = inputs / "sku-template.svg"
        original = template.read_bytes()
        facts = {"a": ("REFILL-A", "LEMON REFILL", "100 g", "1234567890135"),
                 "b": ("REFILL-B", "MINT REFILL", "120 g", "1234567890142")}
        outcomes = {}
        for key, (sku, copy, quantity, barcode) in facts.items():
            self.state = self.work / sku
            self.spec_path = inputs / f"approval-{key}.json"
            self.spec = json.loads(self.spec_path.read_text(encoding="utf-8"))
            if key == "b":
                self.reject("SKU_MISMATCH", "derive-sku", "--svg", template, "--spec", self.spec_path,
                            "--sku", "REFILL-A", "--operation-id", "wrong-sku")
                self.assertEqual(self.success("status", "--operation-id", "wrong-sku")["status"], "failed")
            request = ("derive-sku", "--svg", template, "--spec", self.spec_path,
                       "--sku", sku, "--operation-id", "derive")
            result = self.success(*request)
            self.assertEqual(self.success(*request), result)
            self.assertEqual(self.success("status", "--operation-id", "derive")["result"], result)
            self.reject("OPERATION_CONFLICT", *request[:-3], "OTHER-SKU", *request[-2:])
            self.assertEqual(result["sku_id"], sku)
            self.assertEqual(result["current_candidate"], result["revision"])
            self.assertNotEqual(result["committed_revision"], result["revision"])
            self.assertEqual(result["template_sha256"], hashlib.sha256(original).hexdigest())
            if key == "b":
                _, previous_art, previous_verdict, _ = outcomes["a"]
                self.reject("STALE_ARTIFACT", "validate", "--revision", result["revision"],
                            "--artifact", previous_art["artifact"], "--operation-id", "wrong-artifact")
                self.reject("STALE_VALIDATION", "commit", "--revision", result["revision"],
                            "--validation", previous_verdict["validation"], "--operation-id", "wrong-evidence")
                wrong = self.patch(result["revision"], "sku", "--text", "REFILL-A")
                _, wrong_verdict = self.export_validate(wrong)
                self.assertEqual(wrong_verdict["status"], "fail")
                self.assertTrue(any(issue["code"] == "COPY_MISMATCH" and issue["element_id"] == "sku"
                                    for issue in wrong_verdict["issues"]))
                self.reject("VALIDATION_FAILED", "commit", "--revision", wrong,
                            "--validation", wrong_verdict["validation"], "--operation-id", "wrong-copy")
                self.assertEqual(self.success("status")["committed_revision"], result["committed_revision"])
                revision = self.patch(wrong, "sku", "--text", sku)
            else:
                revision = result["revision"]
            artifact, verdict = self.export_validate(revision)
            self.assertEqual(verdict["status"], "pass", verdict["issues"])
            self.assertEqual(verdict["spec_sha256"], result["spec_sha256"])
            self.gold["barcode_payload"] = barcode
            self.assert_final_pdf(artifact)
            from pypdf import PdfReader
            extracted = PdfReader(artifact["path"]).pages[0].extract_text()
            for expected in (sku, copy, quantity, barcode):
                self.assertIn(expected, extracted)
            commit_id = self.operation_id("confirm")
            self.assertEqual(self.commit(revision, verdict["validation"], commit_id),
                             self.commit(revision, verdict["validation"], commit_id))
            outcomes[key] = (self.state, artifact, verdict, revision)
        self.assertEqual(template.read_bytes(), original)
        self.assertNotEqual(outcomes["a"][1]["artifact_sha256"], outcomes["b"][1]["artifact_sha256"])
        for key, (directory, artifact, _, revision) in outcomes.items():
            self.state = directory
            self.assertEqual(self.success("status")["committed_revision"], revision)
            self.assertEqual(hashlib.sha256(Path(artifact["path"]).read_bytes()).hexdigest(), artifact["artifact_sha256"])

        # Deliberately import an independently produced wrong output: B has its
        # own visible SKU and copy, but its artwork carries A's valid barcode.
        root = ET.fromstring(original)
        barcode_path = runpy.run_path(str(EXAMPLES / "generate_fixture.py"))["barcode_path"]
        by_id = {node.get("id"): node for node in root.iter() if node.get("id")}
        by_id["sku"].text = "REFILL-B"
        by_id["quantity"].text = "120 g"
        by_id["barcode_hri"].text = facts["a"][3]
        by_id["barcode_bars"].set("d", barcode_path(facts["a"][3]))
        wrong_source = self.work / "swapped-barcode.svg"
        wrong_source.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))
        self.state = self.work / "misbound-b"
        old = self.init(wrong_source)
        wrong = self.patch(old, "product", "--text", "MINT REFILL")
        _, rejected = self.export_validate(wrong)
        self.assertEqual(rejected["status"], "fail")
        mismatch = next(issue for issue in rejected["issues"] if issue["code"] == "BARCODE_MISMATCH")
        self.assertEqual((mismatch["expected"], mismatch["observed"]), (facts["b"][3], facts["a"][3]))
        self.reject("VALIDATION_FAILED", "commit", "--revision", wrong,
                    "--validation", rejected["validation"], "--operation-id", "swapped-barcode")
        self.assertEqual(self.success("status")["committed_revision"], old)

    def test_copy_fix_requires_font_size_repair_and_new_validation(self):
        imported = self.init()
        self.assertEqual(self.success("inspect", "--revision", imported)["revision"], imported)
        corrected = self.patch(imported, "product", "--text", self.spec["copy"][0]["expected"])
        old_artifact, failed = self.export_validate(corrected)
        self.assertEqual(failed["status"], self.gold["workflow_1"]["steps"][1]["expected_status"])
        codes = {item["code"] for item in failed["issues"]}
        self.assertIn("TEXT_UNSAFE", codes)
        self.assertNotIn("COPY_MISMATCH", codes)
        self.reject("VALIDATION_FAILED", "commit", "--revision", corrected,
                    "--validation", failed["validation"], "--operation-id", self.operation_id("blocked-commit"))
        self.assertEqual(self.success("status")["committed_revision"], imported)

        before = self.assert_final_pdf(old_artifact, require_safe=False)
        self.assertGreater(before["product_ink_bbox_mm"][2], self.gold["safe_bbox_mm"][2])
        old_fields = self.success("inspect", "--revision", corrected)["objects"]["copy_fields"]
        counts = self.state_counts()
        invalid_sizes = (("0", "product", "INVALID_PATCH"),
                         ("-1", "product", "INVALID_PATCH"),
                         ("NaN", "product", "INVALID_ARGUMENT"),
                         ("Infinity", "product", "INVALID_ARGUMENT"),
                         ("4.5", "barcode", "INVALID_PATCH"))
        for size, field, code in invalid_sizes:
            with self.subTest(font_size_mm=size, field=field):
                self.reject(code, "patch", "--base-revision", corrected, "--field", field,
                            "--font-size-mm", size, "--operation-id", self.operation_id("invalid-size"))
                state = self.success("status")
                self.assertEqual(state["committed_revision"], imported)
                self.assertEqual(state["current_candidate"], corrected)
                self.assertEqual(self.state_counts(), counts)

        size_gold = self.size_gold
        op = self.operation_id("lost-font-size")
        args = ("patch", "--base-revision", corrected, "--field", "product",
                "--font-size-mm", size_gold["repaired_font_size_mm"], "--operation-id", op)
        self.invoke(*args, lose_response=True)
        receipt = self.success("status", "--operation-id", op)
        self.assertEqual(receipt["status"], "succeeded")
        self.assertEqual(receipt["command"], "patch")
        repaired = receipt["result"]["revision"]
        counts = self.state_counts()
        self.assertEqual(self.success(*args), receipt["result"])
        self.assertEqual(self.state_counts(), counts)
        self.reject("OPERATION_CONFLICT", "patch", "--base-revision", corrected, "--field", "product",
                    "--font-size-mm", 4, "--operation-id", op)
        self.assertEqual(self.success("status", "--operation-id", op)["result"], receipt["result"])
        self.assertEqual(self.state_counts(), counts)

        new_fields = self.success("inspect", "--revision", repaired)["objects"]["copy_fields"]
        self.assertEqual({field["id"] for field in old_fields}, {field["id"] for field in new_fields})
        for old_field in old_fields:
            new_field = next(field for field in new_fields if field["id"] == old_field["id"])
            if old_field["id"] == "product":
                self.assertEqual(old_field["font_size_mm"], size_gold["initial_font_size_mm"])
                self.assertEqual(new_field["font_size_mm"], size_gold["repaired_font_size_mm"])
                self.assertEqual([new_field["x_mm"], new_field["y_mm"]], size_gold["product_anchor_mm"])
                self.assertEqual({key: value for key, value in old_field.items() if key != "font_size_mm"},
                                 {key: value for key, value in new_field.items() if key != "font_size_mm"})
            else:
                self.assertEqual(new_field, old_field)
        self.reject("STALE_ARTIFACT", "validate", "--revision", repaired,
                    "--artifact", old_artifact["artifact"], "--operation-id", self.operation_id("stale-output"))
        self.reject("STALE_VALIDATION", "commit", "--revision", repaired,
                    "--validation", failed["validation"], "--operation-id", self.operation_id("stale-commit"))
        self.assertEqual(self.success("status")["committed_revision"], imported)
        artifact, passed = self.export_validate(repaired)
        self.assertEqual(passed["status"], "pass", passed)
        self.assertNotEqual(artifact["artifact"], old_artifact["artifact"])
        self.assertEqual(self.commit(repaired, passed["validation"])["revision"], repaired)
        self.assertEqual(self.success("status")["committed_revision"], repaired)
        after = self.assert_final_pdf(artifact)
        self.assert_pdf_scale_about_anchor(before, after, size_gold["product_anchor_mm"], size_gold["expected_scale"])

    def test_optional_minimum_font_size_requires_exact_floor_recovery(self):
        # This work-order minimum is independent of the validator's reports.
        # Existing workflows exercise the unchanged optional/no-minimum path.
        minimum = self.size_gold["minimum_approval"]
        original_spec = self.spec_path
        invalid_minima = (("boolean", True), ("zero", 0), ("negative", -1), ("null", None),
                         ("outside-float-range", 10**309))
        for case, value in invalid_minima:
            with self.subTest(invalid_minimum=case):
                bad_spec = json.loads(original_spec.read_text(encoding="utf-8"))
                bad_spec["copy"][0]["min_font_size_mm"] = value
                path = self.work / f"invalid-min-{case}.json"
                path.write_text(json.dumps(bad_spec), encoding="utf-8")
                operation_id = self.operation_id("invalid-minimum")
                request = ("init", "--svg", EXAMPLES / "label.svg", "--spec", path,
                           "--operation-id", operation_id)
                if case == "outside-float-range":
                    oversized_request = request
                error = self.reject("UNSUPPORTED_INPUT", *request)
                if case == "outside-float-range":
                    receipt = self.success("status", "--operation-id", operation_id)
                    self.assertEqual(receipt["status"], "failed")
                    self.assertFalse(receipt["ok"])
                    self.assertEqual(receipt["error"], error)
                    self.reject("NOT_INITIALIZED", "status")

        self.spec["copy"][0]["min_font_size_mm"] = minimum["min_font_size_mm"]
        self.spec_path = self.work / "approval-with-minimum.json"
        self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        imported = self.init()
        baseline = self.patch(imported, "product", "--text", self.spec["copy"][0]["expected"],
                              "--font-size-mm", minimum["baseline_font_size_mm"])
        _, baseline_validation = self.export_validate(baseline)
        self.assertEqual(baseline_validation["status"], "pass", baseline_validation)
        self.commit(baseline, baseline_validation["validation"])
        confirmed_state = self.success("status")
        self.assertEqual(confirmed_state["committed_revision"], baseline)
        self.reject("UNSUPPORTED_INPUT", *oversized_request)
        self.assertEqual(self.success("status"), confirmed_state)

        too_small = self.patch(baseline, "product", "--font-size-mm", minimum["rejected_font_size_mm"])
        small_artifact, failed = self.export_validate(too_small)
        self.assertEqual(failed["status"], "fail", failed)
        for origin in ("svg", "pdf"):
            with self.subTest(validation_origin=origin):
                self.assertEqual(failed[origin]["status"], "fail", failed[origin])
                issues = [issue for issue in failed[origin]["issues"] if issue["code"] == "FONT_TOO_SMALL"]
                self.assertTrue(issues, failed[origin])
                self.assertEqual({issue["element_id"] for issue in issues}, {"product"})
                self.assertNotIn("TEXT_UNSAFE", {issue["code"] for issue in failed[origin]["issues"]})
                for issue in issues:
                    self.assertEqual(issue["expected"]["min_font_size_mm"], minimum["min_font_size_mm"])
                    measured_key = "font_size_mm" if origin == "svg" else "min_font_size_mm"
                    self.assertAlmostEqual(issue["observed"][measured_key], minimum["rejected_font_size_mm"], delta=0.001)
        # Geometry fits and barcode decodes even though the approval minimum fails.
        before = self.assert_final_pdf(small_artifact)
        self.reject("VALIDATION_FAILED", "commit", "--revision", too_small,
                    "--validation", failed["validation"], "--operation-id", self.operation_id("reject-small"))
        state = self.success("status")
        self.assertEqual(state["committed_revision"], baseline)
        self.assertEqual(state["current_candidate"], too_small)

        repaired = self.patch(too_small, "product", "--font-size-mm", minimum["repaired_font_size_mm"])
        inspected = self.success("inspect", "--revision", repaired)
        product = next(field for field in inspected["objects"]["copy_fields"] if field["id"] == "product")
        self.assertEqual(product["font_size_mm"], minimum["min_font_size_mm"])
        self.assertEqual([product["x_mm"], product["y_mm"]], self.size_gold["product_anchor_mm"])
        self.assertEqual(inspected["approval_spec"]["copy"][0]["min_font_size_mm"], minimum["min_font_size_mm"])
        self.reject("STALE_ARTIFACT", "validate", "--revision", repaired,
                    "--artifact", small_artifact["artifact"], "--operation-id", self.operation_id("old-small-output"))
        self.reject("STALE_VALIDATION", "commit", "--revision", repaired,
                    "--validation", failed["validation"], "--operation-id", self.operation_id("old-small-evidence"))
        self.assertEqual(self.success("status")["committed_revision"], baseline)
        artifact, passed = self.export_validate(repaired)
        self.assertNotEqual(artifact["artifact"], small_artifact["artifact"])
        self.assertNotEqual(passed["validation"], failed["validation"])
        self.assertEqual(passed["status"], "pass", passed)
        self.assertEqual(self.commit(repaired, passed["validation"])["revision"], repaired)
        self.assertEqual(self.success("status")["committed_revision"], repaired)
        after = self.assert_final_pdf(artifact)
        self.assert_pdf_scale_about_anchor(before, after, self.size_gold["product_anchor_mm"],
                                          minimum["expected_repair_scale"])

    def test_lost_receipt_retry_conflict_and_stale_evidence_recovery(self):
        _, approved = self.approved_candidate()
        _, approved_validation = self.export_validate(approved)
        self.assertEqual(approved_validation["status"], "pass")
        self.commit(approved, approved_validation["validation"])

        bad_quantity = self.patch(approved, "quantity", "--text", "90 g")
        op = self.operation_id("lost-export")
        args = ("export", "--revision", bad_quantity, "--operation-id", op)
        self.invoke(*args, lose_response=True)
        receipt = self.success("status", "--operation-id", op)
        self.assertEqual(receipt["status"], "succeeded")
        self.assertEqual(receipt["command"], "export")
        old_artifact = receipt["result"]
        old_path = Path(old_artifact["path"])
        old_hash = hashlib.sha256(old_path.read_bytes()).hexdigest()

        self.reject("STALE_REVISION", "patch", "--base-revision", approved,
                    "--field", "quantity", "--text", "100 g", "--operation-id", self.operation_id("stale-patch"))
        failed = self.success("validate", "--revision", bad_quantity,
                              "--artifact", old_artifact["artifact"],
                              "--operation-id", self.operation_id("bad-quantity"))
        self.assertEqual(failed["status"], "fail")
        self.assertIn("COPY_MISMATCH", {item["code"] for item in failed["issues"]})
        self.assertEqual(self.success("status")["committed_revision"], approved)

        restored = self.patch(bad_quantity, "quantity", "--text", "100 g")
        before_retry = self.state_counts()
        # Delivery can be repeated after the active candidate has advanced.
        # Remove only this test's output and require identical recorded bytes.
        old_path.unlink()
        retry = self.success(*args)
        self.assertEqual(retry, old_artifact)
        self.assertEqual(hashlib.sha256(old_path.read_bytes()).hexdigest(), old_hash)
        self.assertEqual(self.state_counts(), before_retry)
        self.reject("OPERATION_CONFLICT", "export", "--revision", restored, "--operation-id", op)
        self.assertEqual(self.success("status", "--operation-id", op)["result"], old_artifact)
        self.reject("STALE_REVISION", "validate", "--revision", bad_quantity,
                    "--artifact", old_artifact["artifact"], "--operation-id", self.operation_id("old-candidate"))
        self.reject("STALE_ARTIFACT", "validate", "--revision", restored,
                    "--artifact", old_artifact["artifact"], "--operation-id", self.operation_id("old-output"))
        self.reject("STALE_VALIDATION", "commit", "--revision", restored,
                    "--validation", approved_validation["validation"], "--operation-id", self.operation_id("old-evidence"))
        self.assertEqual(self.success("status")["committed_revision"], approved)
        artifact, validation = self.export_validate(restored)
        self.assertEqual(validation["status"], "pass", validation)
        commit_op = self.operation_id("commit-once")
        committed = self.commit(restored, validation["validation"], operation_id=commit_op)
        counts = self.state_counts()
        self.assertEqual(self.commit(restored, validation["validation"], operation_id=commit_op), committed)
        self.assertEqual(self.state_counts(), counts)
        self.assertEqual(self.success("status")["committed_revision"], restored)
        self.assert_final_pdf(artifact)

    def test_artifact_tampering_cannot_reuse_passing_validation(self):
        imported, revision = self.approved_candidate()
        artifact, validation = self.export_validate(revision)
        self.assertEqual(validation["status"], "pass")
        path = Path(artifact["path"])
        original_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open("ab") as output:
            output.write(b"\n% changed after validation\n")
        self.assertNotEqual(hashlib.sha256(path.read_bytes()).hexdigest(), original_hash)
        op = self.operation_id("tampered-commit")
        self.reject("ARTIFACT_MISMATCH", "commit", "--revision", revision,
                    "--validation", validation["validation"], "--operation-id", op)
        self.assertEqual(self.success("status")["committed_revision"], imported)
        receipt = self.success("status", "--operation-id", op)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error"]["code"], "ARTIFACT_MISMATCH")

    def test_hidden_approved_copy_is_rejected_at_import(self):
        root = ET.parse(EXAMPLES / "label.svg").getroot()
        product = next(node for node in root.iter() if node.get("id") == "product")
        product.text = self.spec["copy"][0]["expected"]
        product.set("x", "20")
        quantity = next(node for node in root.iter() if node.get("id") == "quantity")
        quantity.set("opacity", "0")
        hidden = self.work / "hidden.svg"
        ET.ElementTree(root).write(hidden, encoding="utf-8", xml_declaration=True)
        self.reject("UNSUPPORTED_INPUT", "init", "--svg", hidden, "--spec", self.spec_path,
                    "--operation-id", self.operation_id("hidden-init"))

    def test_missing_pdf_glyph_cannot_pass_on_size_and_barcode_alone(self):
        example = EXAMPLES / "consumer" / "check_missing_glyph.py"
        out = self.work / "glyph-proof"
        process = subprocess.run([sys.executable, "-B", str(example), "--out", str(out)], cwd=PACKAGE,
                                 env=self.env, capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(process.returncode, 0, process.stderr)
        result = json.loads(process.stdout)
        good, bad = result["complete"], result["pdf_only_omission"]
        self.assertEqual((good["status"], bad["status"]), ("pass", "fail"))
        self.assertEqual((good["text"], bad["text"]), ("BOTANICAL HAND SOAP REFILL", "BOTANICAL HAND SOAP REILL"))
        self.assertEqual(result["candidate_commit_rejected"], "VALIDATION_FAILED")
        self.assertTrue(result["confirmed_artifact_preserved"])
        self.assertEqual({item["origin"] for item in bad["issues"] if item["code"] == "COPY_MISMATCH"}, {"pdf"})

    def test_fixed_barcode_position_does_not_hide_changed_value_or_unreadable_output(self):
        example = EXAMPLES / "consumer" / "check_barcode_value.py"
        out = self.work / "barcode-proof"
        process = subprocess.run([sys.executable, "-B", str(example), "--out", str(out)], cwd=PACKAGE,
                                 env=self.env, capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(process.returncode, 0, process.stderr)
        result = json.loads(process.stdout)
        self.assertEqual(result, json.loads((out / "report.json").read_bytes()))
        normal, wrong, unreadable = (result["cases"][k] for k in ("approved", "wrong_value", "unreadable"))
        self.assertEqual([case["status"] for case in (normal, wrong, unreadable)], ["pass", "fail", "unknown"])
        self.assertEqual(normal["decoded"][0]["text"], "2345678901234")
        self.assertEqual((wrong["issues"][0]["expected"], wrong["issues"][0]["observed"]), ("2345678901234", "2345678901241"))
        self.assertEqual(unreadable["decoded"], [])
        self.assertEqual(unreadable["issues"][0]["code"], "BARCODE_UNREADABLE")
        self.assertTrue(result["inputs_and_confirmed_pdf_preserved"])

    def test_lower_resolution_barcode_pass_requires_a_consistent_600_dpi_read(self):
        consumer = EXAMPLES / "consumer"
        spec = json.loads((consumer / "approval.json").read_bytes())
        approved = spec["barcode"]["expected"]
        different = "2345678901241"
        encode = runpy.run_path(str(consumer / "regenerate_input.py"))["barcode_path"]
        ns = "{http://www.w3.org/2000/svg}"

        def bars_at(value, top, module_mm):
            def point(match):
                x, y = map(float, match.groups())
                return f"{60 + (x - 60) * module_mm / .5:g} {top + (y - 55) * .5:g}"

            return re.sub(r"(\d+(?:\.\d+)?) (\d+(?:\.\d+)?)", point, encode(value))

        cases = (
            ("single-low", 96, approved, None, [approved], [approved], "pass", None),
            ("single-max", 600, approved, None, [approved], None, "pass", None),
            ("wrong-low", 96, different, None, [different], None, "fail", "BARCODE_MISMATCH"),
            ("two-wide", 96, approved, (different, .5), [approved, different], None, "unknown", "BARCODE_AMBIGUOUS"),
            ("thin-low", 96, approved, (different, .19), [approved], [approved, different], "unknown", "BARCODE_AMBIGUOUS"),
            ("thin-max", 600, approved, (different, .19), [approved, different], None, "unknown", "BARCODE_AMBIGUOUS"),
            ("duplicate-low", 96, approved, (approved, .5), [approved], [approved], "pass", None),
        )
        thin_pdfs = []
        for name, dpi, upper, lower, primary, recheck, status, issue in cases:
            with self.subTest(name=name):
                tree = ET.parse(consumer / "input-label.svg")
                nodes = {node.get("id"): node for node in tree.iter()}
                nodes["product"].text = spec["copy"][0]["expected"]
                nodes["product"].set("font-size", "4.4")
                group = nodes["barcode"]
                group.remove(nodes["barcode_bars"])
                group.remove(nodes["barcode_hri"])
                ET.SubElement(group, f"{ns}path", {"d": bars_at(upper, 54, .5)})
                if lower:
                    value, width = lower
                    ET.SubElement(group, f"{ns}path", {"d": bars_at(value, 72, width)})
                source = self.work / f"{name}.svg"
                tree.write(source, encoding="utf-8")
                self.spec_path = self.work / f"{name}.json"
                self.spec_path.write_text(json.dumps({**spec, "render_dpi": dpi}), encoding="utf-8")
                self.state = self.work / name
                base = self.init(source)
                candidate = self.patch(base, "quantity", "--x", 21)
                artifact, report = self.export_validate(candidate)
                pdf = Path(artifact["path"])
                original = pdf.read_bytes()
                if name.startswith("thin-"):
                    thin_pdfs.append(original)
                scan = report["pdf"]["observations"]["barcode_decoding"]
                self.assertEqual(report["status"], status, report["issues"])
                self.assertEqual([i["code"] for i in report["issues"]], [issue] if issue else [])
                self.assertEqual(scan["dpi"], dpi)
                self.assertEqual([d["text"] for d in scan["decoded"] if d["valid"]], primary)
                if recheck is None:
                    self.assertNotIn("recheck", scan)
                else:
                    self.assertEqual(scan["recheck"]["dpi"], 600)
                    self.assertEqual([d["text"] for d in scan["recheck"]["decoded"] if d["valid"]], recheck)
                if name == "thin-low":
                    retry = ("validate", "--revision", candidate, "--artifact", artifact["artifact"],
                             "--operation-id", "same-validation")
                    fresh = self.success(*retry)
                    self.assertEqual(self.success(*retry), fresh)
                    self.assertEqual(fresh["validation"], report["validation"])
                    before = self.success("status")
                    confirm = ("commit", "--revision", candidate, "--validation", report["validation"],
                               "--operation-id", "blocked")
                    rejection = self.reject("VALIDATION_FAILED", *confirm)
                    self.assertEqual(self.reject("VALIDATION_FAILED", *confirm), rejection)
                    self.assertEqual(self.success("status"), before)
                    self.assertEqual(before["committed_revision"], base)
                    self.assertEqual(pdf.read_bytes(), original)
                if name == "single-low":
                    self.assertEqual(self.commit(candidate, report["validation"])["confirmation"], "validated")
        self.assertEqual(len(thin_pdfs), 2)
        self.assertEqual(*thin_pdfs)

    def test_unknown_spec_version_and_keys_are_rejected(self):
        variants = (
            ("schema-version", lambda spec: spec.update(schema_version="2")),
            ("root-key", lambda spec: spec.update(unrecognized=True)),
            ("cut-key", lambda spec: spec["cut"].update(unrecognized=True)),
            ("copy-key", lambda spec: spec["copy"][0].update(unrecognized=True)),
        )
        for name, mutate in variants:
            with self.subTest(name=name):
                spec = json.loads(self.spec_path.read_text(encoding="utf-8"))
                mutate(spec)
                path = self.work / f"{name}.json"
                path.write_text(json.dumps(spec), encoding="utf-8")
                self.reject("UNSUPPORTED_INPUT", "init", "--svg", EXAMPLES / "label.svg",
                            "--spec", path, "--operation-id", self.operation_id(name))

    def test_approval_barcode_values_are_never_coerced_or_padded(self):
        fixture = EXAMPLES / "consumer"
        source = ET.parse(fixture / "input-label.svg")
        nodes = {node.get("id"): node for node in source.iter()}
        approved = "0042100005264"
        barcode_path = runpy.run_path(str(fixture / "regenerate_input.py"))["barcode_path"]
        nodes["barcode_bars"].set("d", barcode_path(approved))
        nodes["barcode_hri"].text = approved
        artwork = self.work / "leading-zero.svg"
        source.write(artwork, encoding="utf-8")
        spec = json.loads((fixture / "approval.json").read_text(encoding="utf-8"))
        self.spec_path = self.work / "approval.json"
        spec["barcode"]["expected"] = approved
        self.spec_path.write_text(json.dumps(spec), encoding="utf-8")
        imported = self.init(artwork)
        revision = self.patch(imported, "product", "--text", spec["copy"][0]["expected"], "--font-size-mm", 4.4)
        artifact, verdict = self.export_validate(revision)
        self.assertEqual(verdict["status"], "pass", verdict["issues"])
        decoded = verdict["pdf"]["observations"]["barcode_decoding"]["decoded"]
        self.assertEqual([(item["text"], item["valid"]) for item in decoded], [(approved, True)])
        self.commit(revision, verdict["validation"])
        confirmed_state = self.state
        old_status = self.success("status")
        old_pdf = Path(artifact["path"]).read_bytes()

        variants = (
            ("numeric", int(approved), "quoted JSON string"),
            ("short", approved[1:], "has 12 digits"),
            ("text", "invalid", "13 ASCII digits"),
        )
        for name, value, message in variants:
            with self.subTest(name=name):
                self.state = self.work / name
                invalid_path = self.work / f"{name}.json"
                spec["barcode"]["expected"] = value
                invalid_path.write_text(json.dumps(spec), encoding="utf-8")
                request = ("init", "--svg", artwork, "--spec", invalid_path, "--operation-id", "bad-barcode")
                rejected = self.reject("UNSUPPORTED_INPUT", *request)
                self.assertIn(message, rejected["message"])
                self.assertEqual(rejected, self.reject("UNSUPPORTED_INPUT", *request))
                receipt = self.success("status", "--operation-id", "bad-barcode")
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["error"], rejected)

        self.state = confirmed_state
        self.assertEqual(self.success("status"), old_status)
        self.assertEqual(Path(artifact["path"]).read_bytes(), old_pdf)

    def test_sheet_layout_detects_printable_and_slot_clipping_and_preserves_inputs(self):
        fixture = EXAMPLES / "sheet-layout.json"
        label = EXAMPLES / "label.svg"
        approval = EXAMPLES / "approval.json"
        originals = {path: path.read_bytes() for path in (fixture, label, approval)}
        args = ("check-sheet-layout", "--spec", fixture)
        self.reject("INVALID_ARGUMENT", *args)
        first = self.invoke(*args, with_state=False)
        self.assertTrue(first["ok"], first)
        verdict = first["result"]
        self.assertEqual(verdict["contract"], "sheet-layout-v1")
        self.assertEqual(verdict["sheet_spec_sha256"], hashlib.sha256(originals[fixture]).hexdigest())
        self.assertFalse(verdict["commit_eligible"])
        self.assertEqual(verdict["status"], "fail")
        self.assertEqual(verdict["counts"], {
            "labels": 6, "printable_clipped": 2, "slot_clipped": 6,
            "artwork_outside_margins": 0, "slots_outside_margins": 0,
            "overlapping_artworks": 0, "overlapping_slots": 0,
        })
        clipped = [p for p in verdict["placements"] if p["printable_clip_sides"]]
        self.assertEqual([p["id"] for p in clipped], ["r1c3", "r2c3"])
        self.assertEqual(clipped[0]["slot_bbox_mm"], [80, 10, 105.4, 35.4])
        self.assertEqual(clipped[0]["artwork_bbox_mm"], [86, 11, 109.4, 34.4])
        self.assertEqual(clipped[0]["printable_clip_sides"], ["right"])
        self.assertEqual(clipped[0]["slot_clip_sides"], ["right"])
        self.assertEqual(verdict["correction"], {"possible": True, "reason_codes": [],
                         "delta_x_range_mm": [-6, -4], "delta_y_range_mm": [-1, 1], "nearest_delta_mm": [-4, 0]})
        self.assertEqual(first, self.invoke(*args, with_state=False))

        candidate = self.work / "adjusted-sheet.json"
        spec = json.loads(originals[fixture])
        for offset, status, expected_count in (([1, 0], "pass", 0), ([1.001, 0], "fail", 6)):
            spec["offset_mm"] = offset
            candidate.write_text(json.dumps(spec), encoding="utf-8")
            corrected = self.invoke("check-sheet-layout", "--spec", candidate, with_state=False)["result"]
            self.assertEqual(corrected["status"], status)
            self.assertEqual(corrected["counts"]["slot_clipped"], expected_count)
            self.assertNotEqual(corrected["sheet_check_id"], verdict["sheet_check_id"])
        self.assertFalse(self.state.exists())
        self.assertEqual({path: path.read_bytes() for path in originals}, originals)

    def test_sheet_layout_reports_impossible_translation_and_rejects_malformed_specs(self):
        original = json.loads((EXAMPLES / "sheet-layout.json").read_bytes())
        path = self.work / "sheet.json"
        args = ("check-sheet-layout", "--spec", path)
        for overrides, reasons in (
            ({"pitch_mm": [20, 40]}, ["LABELS_OVERLAP", "SLOTS_OVERLAP"]),
            ({"printable_bbox_mm": [6, 6, 100, 190]}, ["GRID_EXCEEDS_SHEET_OR_SLOT_LIMITS"]),
            ({"pitch_mm": [70, 40]}, ["GRID_EXCEEDS_SHEET_OR_SLOT_LIMITS", "SLOTS_EXCEED_MARGINS"]),
        ):
            with self.subTest(overrides=overrides):
                path.write_text(json.dumps({**original, **overrides}), encoding="utf-8")
                result = self.invoke(*args, with_state=False)["result"]
                self.assertEqual(result["status"], "fail")
                self.assertEqual(result["correction"]["reason_codes"], reasons)
                self.assertIsNone(result["correction"]["nearest_delta_mm"])
                self.assertFalse(result["correction"]["possible"])
                if "LABELS_OVERLAP" in reasons:
                    self.assertEqual(result["placements"][0]["artwork_overlap_with"], ["r1c2"])
                    self.assertEqual(result["placements"][1]["artwork_overlap_with"], ["r1c1", "r1c3"])
        for invalid in ({"rows": True}, {"columns": 257}, {"offset_mm": [0.0001, 0]},
                        {"offset_mm": [float("inf"), 0]}, {"printable_bbox_mm": [6, 6, 149, 190]},
                        {"artwork_insets_mm": [13, 0, 13, 0]}, {"rotation": 90}):
            with self.subTest(invalid=invalid):
                path.write_text(json.dumps({**original, **invalid}), encoding="utf-8")
                error = self.invoke(*args, with_state=False)["error"]
                self.assertEqual(error["code"], "UNSUPPORTED_INPUT")
        path.write_text('{"schema_version":"1","schema_version":"1"}', encoding="utf-8")
        error = self.invoke(*args, with_state=False)["error"]
        self.assertIn("Duplicate sheet layout key", error["message"])
        missing = self.invoke("check-sheet-layout", "--spec", self.work / "missing.json", with_state=False)
        self.assertEqual(missing["error"]["code"], "SHEET_SPEC_READ_ERROR")


if __name__ == "__main__":
    unittest.main()
