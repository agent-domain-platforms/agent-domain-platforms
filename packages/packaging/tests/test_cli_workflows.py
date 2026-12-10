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

    def invoke(self, *args, lose_response=False):
        process = subprocess.run(
            self.command + ["--state", str(self.state)] + [str(arg) for arg in args],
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


if __name__ == "__main__":
    unittest.main()
