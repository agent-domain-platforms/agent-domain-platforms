import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from adp_archives.cli import main

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from make_fixture import make_fixture, png, table


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source, self.rework, self.empty = make_fixture(self.root)
        self.store = self.root / "state.sqlite"
        self.output = self.root / "delivery"

    def cli(self, *args, success=True, store=None):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(["--store", str(store or self.store), *map(str, args)])
        result = json.loads(stdout.getvalue())
        self.assertEqual(code, 0 if success else 2, result)
        self.assertIs(result["ok"], success)
        return result

    def load(self):
        return self.cli("import-batch", "--input", self.source, "--operation-id", "intake")

    def proposal(self, imported, op="repair"):
        return self.cli(
            "propose", "--base", imported["revision"], "--rework", self.rework,
            "--remove", "s13-extra", "--remove", "s22", "--remove", "s30", "--operation-id", op
        )["candidate"]

    def validate(self, candidate, op="evidence"):
        return self.cli("validate", "--candidate", candidate, "--operation-id", op)

    def commit(self, candidate, evidence, op="approval", success=True):
        return self.cli("commit", "--candidate", candidate, "--validation", evidence["validation"],
                        "--operation-id", op, success=success)

    def test_full_rework_preserves_sources_and_unaffected_assets(self):
        original = {path.relative_to(self.source): path.read_bytes()
                    for path in self.source.rglob("*") if path.is_file()}
        imported = self.load()
        report = imported["report"]
        self.assertEqual((report["expected_count"], report["intake_count"]), (40, 40))
        self.assertEqual(report["missing_page_ids"], ["p12"])
        self.assertEqual(report["duplicate_claims"], [{"page_id": "p13", "scan_ids": ["s13", "s13-extra"]}])
        self.assertEqual(report["kind_mismatches"], [
            {"page_id": "p30", "scan_id": "s30", "observed_kind": "page", "expected_kind": "foldout"}
        ])
        self.assertFalse(report["ocr_rework_page_ids"])
        candidate = self.proposal(imported)
        validated = self.validate(candidate)
        self.assertTrue(validated["valid"])
        self.assertEqual(validated["report"]["ocr_rework_page_ids"], ["p22"])
        committed = self.commit(candidate, validated)
        self.assertEqual(imported["object"], committed["object"])
        self.assertTrue(self.commit(candidate, validated)["replayed"])
        self.assertEqual(self.cli("status", "--operation-id", "approval")["receipt"]["revision"],
                         committed["revision"])
        export = ["export", "--revision", committed["revision"], "--output", self.output,
                  "--operation-id", "delivery"]
        artifact = self.cli(*export)
        self.assertTrue(self.cli(*export)["replayed"])
        self.assertEqual(artifact["image_count"], 40)
        verification = self.cli("verify-export", "--revision", committed["revision"], "--output", self.output)
        self.assertEqual(artifact["artifact"], verification["artifact"])
        lines = (self.output / "intake.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[5], "s05,p05,blank,s05.png")
        self.assertEqual(lines[12], "new-p12,p12,page,new-p12.png")
        self.assertEqual(lines[30], "new-p30,p30,foldout,new-p30.png")
        for file in (self.output / "scans").iterdir():
            if not file.name.startswith("new-"):
                self.assertEqual(file.read_bytes(), original[file.relative_to(self.output)])
        self.assertEqual((self.output / "scans" / "new-p30.png").read_bytes(), original[Path("scans/s30.png")])
        for file in (self.output / "ocr").iterdir():
            self.assertEqual(file.read_bytes(), original[file.relative_to(self.output)])
        self.assertEqual(original, {path.relative_to(self.source): path.read_bytes()
                                   for path in self.source.rglob("*") if path.is_file()})
        (self.output / "scans" / "s05.png").write_bytes(png(4))
        self.cli("verify-export", "--revision", committed["revision"], "--output", self.output, success=False)
        self.cli(*export, success=False)
        self.assertEqual((self.output / "scans" / "s05.png").read_bytes(), png(4))

    def test_invalid_candidate_and_wrong_or_stale_validation_leave_head(self):
        imported = self.load()
        bad = self.cli("propose", "--base", imported["revision"], "--rework", self.empty,
                       "--operation-id", "incomplete")["candidate"]
        invalid = self.validate(bad, "missing")
        self.assertFalse(invalid["valid"])
        self.commit(bad, invalid, "refused", success=False)
        good = self.proposal(imported)
        self.commit(good, invalid, "wrong-evidence", success=False)
        self.assertEqual(self.cli("status")["head"], imported["revision"])
        self.cli("export", "--revision", imported["revision"], "--output", self.output,
                 "--operation-id", "unapproved-export", success=False)
        self.assertFalse(self.output.exists())
        evidence = self.validate(good)
        committed = self.commit(good, evidence)
        self.commit(good, evidence, "stale", success=False)
        self.assertEqual(self.cli("status")["head"], committed["revision"])

    def test_unknown_register_reports_suspicions_without_approval(self):
        (self.source / "expected.csv").unlink()
        imported = self.load()
        report = imported["report"]
        self.assertIsNone(report["expected_count"])
        self.assertFalse(report["missing_page_ids"])
        self.assertTrue(report["duplicate_claims"])
        self.assertTrue(report["needed_evidence"])
        candidate = self.proposal(imported)
        evidence = self.validate(candidate)
        self.assertFalse(evidence["valid"])
        self.commit(candidate, evidence, success=False)
        self.assertEqual(self.cli("status")["head"], imported["revision"])

    def test_same_id_replay_and_changed_payload(self):
        imported = self.load()
        self.assertTrue(self.load()["replayed"])
        candidate = self.proposal(imported)
        self.assertEqual(candidate, self.proposal(imported))
        (self.rework / "scans" / "new-p22.png").write_bytes(png(123))
        self.cli("propose", "--base", imported["revision"], "--rework", self.rework,
                 "--remove", "s13-extra", "--remove", "s22", "--remove", "s30",
                 "--operation-id", "repair", success=False)
        self.assertEqual(self.cli("status", "--operation-id", "repair")["receipt"]["candidate"], candidate)

    def test_image_reuse_audit_is_read_only_and_follows_repair(self):
        source = self.root / "reuse-source"
        (source / "scans").mkdir(parents=True)
        pages = [("p01", "page"), ("p02", "page"), ("p03", "blank"), ("p04", "blank"),
                 ("p05", "page")]
        rows = [(f"s{page[1:]}", page, kind, f"{page}.png") for page, kind in pages]
        for (_, _, _, filename), shade in zip(rows, [20, 20, 255, 255, 5], strict=True):
            (source / "scans" / filename).write_bytes(png(shade))
        table(source / "expected.csv", "page_id,kind", pages)
        table(source / "intake.csv", "scan_id,page_id,kind,file", rows)
        imported = self.cli("import-batch", "--input", source, "--operation-id", "intake")
        original = self.cli("audit")
        self.assertTrue(original["report"]["valid_for_commit"])
        self.assertNotIn("image_reuse_review", original)
        self.assertEqual(original["report"]["duplicate_claims"], [])
        review = self.cli("audit", "--check-image-reuse")
        findings = review.pop("image_reuse_review")
        self.assertEqual(review, original)
        self.assertEqual(findings, [{
            "image_sha256": hashlib.sha256(png(20)).hexdigest(),
            "page_ids": ["p01", "p02"],
            "scans": [{"scan_id": "s01", "page_id": "p01", "file": "p01.png"},
                      {"scan_id": "s02", "page_id": "p02", "file": "p02.png"}],
        }])
        self.assertEqual(self.cli("audit", "--check-image-reuse")["image_reuse_review"], findings)
        self.assertEqual(self.cli("status", "--operation-id", "intake")["head"], imported["revision"])

        bad = self.cli("propose", "--base", imported["revision"], "--rework", self.empty,
                       "--remove", "s02", "--operation-id", "drop-only")["candidate"]
        invalid = self.validate(bad, "missing-image")
        self.commit(bad, invalid, "refused", success=False)
        self.assertEqual(self.cli("audit", "--check-image-reuse")["image_reuse_review"], findings)

        replacement = self.root / "replacement"
        (replacement / "scans").mkdir(parents=True)
        table(replacement / "intake.csv", "scan_id,page_id,kind,file",
              [("new02", "p02", "page", "new02.png")])
        (replacement / "scans" / "new02.png").write_bytes(png(22))
        proposal = ["propose", "--base", imported["revision"], "--rework", replacement,
                    "--remove", "s02", "--operation-id", "repair"]
        candidate = self.cli(*proposal)["candidate"]
        evidence = self.validate(candidate)
        self.assertEqual(self.cli(*proposal)["candidate"], candidate)
        approved = self.commit(candidate, evidence)
        self.assertTrue(self.commit(candidate, evidence)["replayed"])
        self.assertEqual(self.cli("audit", "--check-image-reuse")["image_reuse_review"], [])
        self.assertEqual(self.cli("audit", "--revision", imported["revision"],
                                  "--check-image-reuse")["image_reuse_review"], findings)
        self.assertEqual((source / "scans" / "p02.png").read_bytes(), png(20))
        self.assertEqual(self.cli("status")["head"], approved["revision"])

    def test_image_reuse_distinguishes_claims_and_requires_blank_authority(self):
        self.load()
        self.assertEqual(self.cli("audit", "--check-image-reuse")["image_reuse_review"], [])
        for name in ("s01.png", "s02.png"):
            (self.source / "scans" / name).write_bytes(png(255))
        intake = self.source / "intake.csv"
        data = intake.read_bytes().replace(b"p01,page,", b"p01,blank,").replace(b"p02,page,", b"p02,blank,")
        intake.write_bytes(data)
        (self.source / "expected.csv").unlink()
        new_store = self.root / "no-register.sqlite"
        self.cli("import-batch", "--input", self.source, "--operation-id", "intake", store=new_store)
        review = self.cli("audit", "--check-image-reuse", store=new_store)
        self.assertFalse(review["report"]["trusted_expected"])
        self.assertFalse(review["report"]["valid_for_commit"])
        self.assertEqual([group["page_ids"] for group in review["image_reuse_review"]], [["p01", "p02", "p05"]])

    def test_paths_and_existing_destination(self):
        self.cli("import-batch", "--input", self.source, "--operation-id", "bad-path",
                 store=self.source / "state.sqlite", success=False)
        self.assertFalse((self.source / "state.sqlite").exists())
        original = (self.source / "intake.csv").read_bytes()
        (self.source / "intake.csv").write_bytes(original.replace(b"s01.png", b"../s01.png"))
        self.cli("import-batch", "--input", self.source, "--operation-id", "bad-path", success=False)
        (self.source / "intake.csv").write_bytes(original)
        imported = self.load()
        candidate = self.proposal(imported)
        committed = self.commit(candidate, self.validate(candidate))
        for output in (self.source / "overlap", self.rework / "overlap", self.root, self.store, self.output):
            if output == self.output:
                output.mkdir()
                (output / "keep.txt").write_text("keep", encoding="utf-8")
            self.cli("export", "--revision", committed["revision"], "--output", output,
                     "--operation-id", "bad-output", success=False)
        self.assertEqual((self.output / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_links_rejected(self):
        original = self.source / "scans" / "s01.png"
        other = self.root / "original.png"
        original.rename(other)
        try:
            original.symlink_to(other)
        except OSError as error:
            self.skipTest(f"Symlink creation unavailable: {error}")
        self.cli("import-batch", "--input", self.source, "--operation-id", "intake", success=False)
        self.assertFalse(self.store.exists())
        original.unlink()
        other.rename(original)
        imported = self.load()
        candidate = self.proposal(imported)
        committed = self.commit(candidate, self.validate(candidate))
        self.output.symlink_to(self.source, target_is_directory=True)
        self.cli("export", "--revision", committed["revision"], "--output", self.output,
                 "--operation-id", "bad-output", success=False)

    @unittest.skipUnless(os.name == "nt", "Windows junction test")
    def test_windows_junctions_rejected(self):
        import _winapi

        link = self.root / "junction"
        _winapi.CreateJunction(str(self.source), str(link))
        self.addCleanup(link.rmdir)
        result = self.cli("import-batch", "--input", link, "--operation-id", "junction", success=False)
        self.assertIn("reparse points", result["error"])
        self.assertFalse(self.store.exists())
        imported = self.load()
        proposal = self.proposal(imported)
        committed = self.commit(proposal, self.validate(proposal))
        result = self.cli("export", "--revision", committed["revision"], "--output", link / "unsafe",
                          "--operation-id", "junction", success=False)
        self.assertIn("reparse points", result["error"])
        self.assertFalse((self.source / "unsafe").exists())


if __name__ == "__main__":
    unittest.main()
