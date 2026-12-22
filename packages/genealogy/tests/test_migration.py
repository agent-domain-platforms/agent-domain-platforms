import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from adp_genealogy.cli import main
from adp_genealogy.gedcom import Gedcom
from adp_genealogy.paths import file_path, inventory

SPEC = importlib.util.spec_from_file_location(
    "make_demo", Path(__file__).resolve().parents[1] / "examples/make_demo.py"
)
DEMO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DEMO)


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.before, self.after = DEMO.create(self.root / "demo")
        self.store = self.root / "state.sqlite"
        self.evidence = self.root / "baseline.json"
        result = self.call("baseline", "--ged", self.before / "family.ged", "--media-root", self.before)
        self.evidence.write_text(json.dumps(result), encoding="utf-8")

    def call(self, *args, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = main([str(arg) for arg in args])
        result = json.loads(output.getvalue())
        self.assertEqual(rc, code, result)
        return result

    def state(self, command, *args, operation=None, code=0):
        flags = ["--operation-id", operation] if operation else []
        return self.call(command, "--store", self.store, *flags, *args, code=code)

    def load(self, operation="load"):
        return self.state(
            "import", "--ged", self.after / "family.ged", "--media-root", self.after,
            operation=operation,
        )["revision"]

    def propose(self, revision, *flags, operation="propose"):
        return self.state(
            "propose", "--revision", revision, "--baseline", self.evidence, *flags,
            operation=operation,
        )

    def validate(self, candidate, *, operation="validate", code=0):
        return self.state("validate", "--candidate", candidate, operation=operation, code=code)

    def commit(self, candidate, validation, *, operation="commit", code=0):
        return self.state(
            "commit", "--candidate", candidate, "--validation", validation, "--approve", candidate,
            operation=operation, code=code,
        )

    def complete(self, output=None):
        candidate = self.propose(self.load())["candidate"]
        validated = self.validate(candidate)["validation"]
        revision = self.commit(candidate, validated)["revision"]
        output = output or self.root / "result"
        result = self.state("export", "--revision", revision, "--output", output, operation="export")
        return revision, result, output

    def preflight(self, tree, *, media_root=None, baseline=None, code=0):
        return self.call(
            "preflight", "--ged", tree / "family.ged", "--media-root", media_root or tree,
            "--baseline", baseline or self.evidence, code=code,
        )

    def test_preflight_against_complete_receipt_is_repeatable_and_read_only(self):
        original = inventory(self.before)
        report = self.preflight(self.before)
        self.assertEqual(report, self.preflight(self.before))
        self.assertTrue(report["valid"])
        self.assertEqual(report["inventory"]["file_count"], 4)
        self.assertEqual(report["attachment_check"], "matches_baseline")
        self.assertEqual(report["counts"]["expected_path"], {"matches": 4})
        self.assertEqual(report["counts"]["content"], {"at_expected_path": 4})
        self.assertEqual(inventory(self.before), original)
        self.assertFalse(self.store.exists())

    def test_preflight_separates_wrong_bytes_relocated_copies_and_missing_content(self):
        expected = self.before / "media/east/photo.png"
        duplicate = self.after / "media/copy.png"
        duplicate.write_bytes(expected.read_bytes())
        original = inventory(self.after)
        report = self.preflight(self.after, code=1)
        rows = {row["id"]: row for row in report["files"]}
        self.assertEqual(report["attachment_check"], "matches_baseline")
        self.assertEqual(rows["@A@/FILE[1]"]["expected_path_status"], "different_bytes")
        self.assertEqual(rows["@A@/FILE[1]"]["content_status"], "multiple_elsewhere")
        self.assertEqual(rows["@A@/FILE[1]"]["matching_paths"], [
            "media/copy.png", "media/west/photo.png",
        ])
        self.assertEqual(rows["@B@/FILE[1]"]["received_reference"]["status"], "different_bytes")
        self.assertEqual(rows["@B@/FILE[1]"]["content_status"], "elsewhere")
        self.assertEqual(rows["@B@/FILE[1]"]["matching_paths"], ["media/east/photo.png"])
        self.assertEqual(rows["@C@/FILE[1]"]["expected_path_status"], "matches")
        self.assertEqual(rows["@D@/FILE[1]"]["expected_path_status"], "missing")
        self.assertEqual(rows["@D@/FILE[1]"]["content_status"], "not_found")
        self.assertEqual(inventory(self.after), original)

    def test_preflight_reports_tree_and_baseline_without_any_received_media(self):
        empty = self.root / "empty_delivery"
        empty.mkdir()
        (empty / "family.ged").write_bytes((self.before / "family.ged").read_bytes())
        evidence = empty / "baseline.json"
        evidence.write_bytes(self.evidence.read_bytes())
        report = self.preflight(empty, baseline=evidence, code=1)
        self.assertTrue(report["inventory"]["empty"])
        self.assertEqual(report["attachment_check"], "matches_baseline")
        self.assertEqual(report["counts"]["expected_path"], {"missing": 4})
        self.assertEqual(report["counts"]["content"], {"not_found": 4})

    def test_preflight_distinguishes_changed_file_path_from_attachment_structure(self):
        target = self.after / "media/healthy.png"
        target.rename(target.with_name("received.png"))
        ged = self.after / "family.ged"
        original = ged.read_bytes()
        ged.write_bytes(original.replace(b"media/healthy.png", b"./media/received.png"))
        report = self.preflight(self.after, code=1)
        row = next(row for row in report["files"] if row["id"] == "@C@/FILE[1]")
        self.assertEqual(report["attachment_check"], "matches_baseline")
        self.assertEqual(row["expected_path_status"], "missing")
        self.assertEqual(row["content_status"], "elsewhere")
        self.assertEqual(row["received_reference"]["status"], "matches")
        self.assertFalse(row["received_reference"]["matches_baseline_path"])
        ged.write_bytes(original.replace(b"1 OBJE @C@", b"1 OBJE @D@"))
        report = self.preflight(self.after, code=1)
        self.assertEqual(report["attachment_check"], "structure_mismatch")
        self.assertTrue(all(row["received_reference"] is None for row in report["files"]))

    def test_preflight_leaves_missing_baseline_evidence_unverified_and_rejects_tampering(self):
        document = self.call("baseline", "--ged", self.after / "family.ged", "--media-root", self.after)
        self.evidence.write_text(json.dumps(document), encoding="utf-8")
        (self.after / "media/missing.png").write_bytes(b"received bytes with no trusted original digest")
        report = self.preflight(self.after, code=1)
        row = next(row for row in report["files"] if row["id"] == "@D@/FILE[1]")
        self.assertEqual(row["expected_path_status"], "no_baseline_digest")
        self.assertEqual(row["content_status"], "unverifiable")
        self.assertIsNotNone(row["expected_path_sha256"])
        document["baseline"]["references"]["@D@/FILE[1]"]["sha256"] = "a" * 64
        self.evidence.write_text(json.dumps(document), encoding="utf-8")
        self.assertIn("Invalid baseline", self.preflight(self.after, code=2)["error"])

    def test_repairs_shared_event_links_and_preserves_originals(self):
        before_input = inventory(self.before)
        after_input = inventory(self.after)
        revision = self.load()
        proposed = self.propose(revision)
        self.assertEqual(proposed["counts"], {"repair": 2, "preserved": 1, "baseline_file_missing": 1})
        shared = proposed["plan"][0]["attachments"]
        self.assertEqual([link["record"] for link in shared], ["@I1@", "@I2@"])
        self.assertEqual(shared[1]["path"], ["INDI", "EVEN", "OBJE"])

        _, export, output = self.complete()
        report = self.state("verify", "--artifact", export["artifact"])
        self.assertTrue(report["valid"])
        self.assertEqual(report["media_count"], 3)
        self.assertEqual([r["id"] for r in report["references"] if r["observed_sha256"] is None],
                         ["@D@/FILE[1]"])

        original = (self.after / "family.ged").read_bytes()
        expected = original.replace(b"east/photo.png", b"swap/photo.png")
        expected = expected.replace(b"west/photo.png", b"east/photo.png")
        expected = expected.replace(b"swap/photo.png", b"west/photo.png")
        self.assertEqual((output / "tree.ged").read_bytes(), expected)
        self.assertEqual(inventory(self.before), before_input)
        self.assertEqual(inventory(self.after), after_input)

        east, west = output / "media/east/photo.png", output / "media/west/photo.png"
        first, second = east.read_bytes(), west.read_bytes()
        east.write_bytes(second)
        west.write_bytes(first)
        media_swapped = self.state("verify", "--artifact", export["artifact"], code=1)
        self.assertEqual(media_swapped["file_count"], report["file_count"])
        self.assertEqual(
            [e["id"] for e in media_swapped["errors"] if e["reason"] == "media_association_mismatch"],
            ["@A@/FILE[1]", "@B@/FILE[1]"],
        )
        east.write_bytes(first)
        west.write_bytes(second)

        # Change association only. Both outputs still contain the same files and bytes.
        (output / "tree.ged").write_bytes(original)
        changed = self.state("verify", "--artifact", export["artifact"], code=1)
        self.assertEqual(changed["file_count"], report["file_count"])
        invalid = {e["id"] for e in changed["errors"] if e["reason"] == "media_association_mismatch"}
        self.assertEqual(invalid, {"@A@/FILE[1]", "@B@/FILE[1]"})

    def test_repeated_export_and_operation_conflict(self):
        revision, first, output = self.complete()
        second = self.state("export", "--revision", revision, "--output", output, operation="export")
        self.assertEqual(first, second)
        recovered = self.state("export", "--revision", revision, "--output", output, operation="export-copy")
        self.assertEqual(first, recovered)
        self.state("export", "--revision", revision, "--output", self.root / "other", operation="export", code=2)
        self.assertEqual(self.state("status", operation="export")["status"], "complete")
        self.assertFalse((self.root / "other").exists())

    def test_stale_validation_and_retry_preserve_existing_revision(self):
        first, export, output = self.complete()
        old = self.propose(self.load())["candidate"]
        validation = self.validate(old)["validation"]
        healthy = self.after / "media/healthy.png"
        original = healthy.read_bytes()
        healthy.write_bytes(b"changed")
        self.commit(old, validation, operation="stale", code=2)
        self.assertEqual(self.state("status", operation="stale")["status"], "pending")
        self.assertTrue(self.state("verify", "--artifact", export["artifact"])["valid"])
        self.assertTrue(output.exists())
        healthy.write_bytes(original)
        self.assertEqual(self.commit(old, validation, operation="stale")["revision"], first)
        healthy.write_bytes(b"changed again")
        self.load(operation="rescan")
        healthy.write_bytes(original)
        failure = self.commit(old, validation, operation="old-after-rescan", code=2)
        self.assertIn("newer import", failure["error"])

    def test_unresolved_collision_blocks_partial_approval(self):
        candidate = self.propose(self.load(), "--select", "@A@/FILE[1]")["candidate"]
        result = self.validate(candidate, code=1)
        self.assertIn("unresolved_path_would_resolve_in_bundle", [e["reason"] for e in result["errors"]])
        self.commit(candidate, result["validation"], code=2)

    def test_dot_segments_resolve_without_rewriting_healthy_payloads(self):
        for tree in (self.before, self.after):
            ged = tree / "family.ged"
            raw = ged.read_bytes()
            raw = raw.replace(b"media/healthy.png", b"./media/%2e/healthy.png")
            raw = raw.replace(b"media/missing.png", b"./media/missing.png")
            ged.write_bytes(raw)

        observed = self.call("inspect", "--ged", self.after / "family.ged", "--media-root", self.after)
        rows = {row["id"]: row for row in observed["files"]}
        self.assertEqual(rows["@C@/FILE[1]"]["path"], "media/healthy.png")
        self.assertEqual(rows["@C@/FILE[1]"]["status"], "present")
        self.assertEqual(rows["@D@/FILE[1]"]["status"], "missing_or_excluded")
        evidence = self.call("baseline", "--ged", self.before / "family.ged", "--media-root", self.before)
        self.evidence.write_text(json.dumps(evidence), encoding="utf-8")
        before_inputs, after_inputs = inventory(self.before), inventory(self.after)
        revision, exported, folder = self.complete()
        self.assertIn(b"1 FILE ./media/%2e/healthy.png", (folder / "tree.ged").read_bytes())
        report = self.state("verify", "--artifact", exported["artifact"])
        self.assertTrue(report["valid"])
        refs = {ref["id"]: ref for ref in report["references"]}
        self.assertEqual(refs["@C@/FILE[1]"]["resolution"], "preserved")
        self.assertEqual(refs["@D@/FILE[1]"]["resolution"], "baseline_file_missing")
        self.assertFalse((folder / "media/missing.png").exists())
        self.assertEqual(self.state(
            "export", "--revision", revision, "--output", folder, operation="export"
        ), exported)
        self.assertEqual(inventory(self.before), before_inputs)
        self.assertEqual(inventory(self.after), after_inputs)

    def test_wrong_validation_and_changed_record_id_are_rejected(self):
        revision = self.load()
        selected = self.propose(revision, "--select", "@A@/FILE[1]")["candidate"]
        other = self.propose(revision, operation="other")["candidate"]
        evidence = self.validate(other)["validation"]
        self.commit(selected, evidence, code=2)
        path = self.after / "family.ged"
        path.write_bytes(path.read_bytes().replace(b"@I2@", b"@I3@"))
        result = self.state(
            "propose", "--revision", self.load("id-change"), "--baseline", self.evidence,
            operation="id-change-proposal", code=2,
        )
        self.assertIn("record IDs", result["error"])

    def test_export_overlap_existing_destination_and_preservation(self):
        revision, _, _ = self.complete()
        self.state("export", "--revision", revision, "--output", self.after / "bad", operation="nested", code=2)
        self.assertFalse((self.after / "bad").exists())
        occupied = self.root / "occupied"
        occupied.mkdir()
        (occupied / "keep.txt").write_bytes(b"keep")
        self.state("export", "--revision", revision, "--output", occupied, operation="occupied", code=2)
        self.assertEqual(list(occupied.iterdir()), [occupied / "keep.txt"])
        self.assertEqual((occupied / "keep.txt").read_bytes(), b"keep")

    def test_unsafe_payload_can_be_repaired_only_with_baseline(self):
        ged = self.after / "family.ged"
        ged.write_bytes(ged.read_bytes().replace(b"media/east/photo.png", b"../escaped.png"))
        candidate = self.propose(self.load())
        self.assertEqual(candidate["plan"][0]["kind"], "unsafe_or_unsupported_local")
        self.assertEqual(candidate["plan"][0]["output_payload"], "media/west/photo.png")
        self.assertTrue(self.validate(candidate["candidate"])["valid"])

    def test_unsafe_payload_without_supported_match_blocks_export(self):
        ged = self.after / "family.ged"
        ged.write_bytes(ged.read_bytes().replace(b"media/missing.png", b"file:///external/missing.png"))
        candidate = self.propose(self.load())["candidate"]
        report = self.validate(candidate, code=1)
        self.assertIn("unsafe_local_path_unresolved", [e["reason"] for e in report["errors"]])

    def test_symlink_inputs_are_never_used(self):
        linked = self.after / "media/linked.png"
        try:
            os.symlink(self.before / "media/missing.png", linked)
        except OSError as error:
            self.skipTest(str(error))
        candidate = self.propose(self.load())
        self.assertEqual(candidate["plan"][-1]["resolution"], "baseline_file_missing")
        self.assertNotIn("media/linked.png", inventory(self.after)[0])
        self.call("inspect", "--ged", linked, "--media-root", self.after, code=2)

    @unittest.skipUnless(os.name == "nt", "NTFS junction regression")
    def test_junction_inputs_and_outputs_are_refused(self):
        junction = self.after / "media/junction"
        result = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(junction), str(self.before / "media")],
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        candidate = self.propose(self.load())
        self.assertEqual(candidate["plan"][-1]["resolution"], "baseline_file_missing")
        self.assertIn("media/junction", inventory(self.after)[1])
        self.call("inspect", "--ged", self.after / "family.ged", "--media-root", junction, code=2)
        self.preflight(self.after, media_root=junction, code=2)
        revision, _, _ = self.complete()
        self.state("export", "--revision", revision, "--output", junction / "bad", operation="link", code=2)
        self.assertFalse((self.before / "media/bad").exists())

    def test_ambiguous_digest_requires_evidence_to_disambiguate(self):
        original = self.after / "media/east/photo.png"
        (self.after / "media/alt1.png").write_bytes(original.read_bytes())
        (self.after / "media/alt2.png").write_bytes(original.read_bytes())
        original.unlink()
        plan = self.propose(self.load())["plan"]
        self.assertEqual(plan[1]["resolution"], "ambiguous_digest_match")
        self.assertEqual(plan[1]["matching_paths"], ["media/alt1.png", "media/alt2.png"])

    def test_translated_file_void_and_remote_are_indexed(self):
        raw = DEMO.GEDCOM.replace(
            "2 FORM image/png\n0 @B@", "2 FORM image/png\n2 TRAN images/%ED%95%9C.png\n3 FORM image/png\n0 @B@"
        ).replace("1 OBJE @C@", "1 OBJE @VOID@")
        tree = Gedcom(raw.encode())
        self.assertEqual(tree.slots["@A@/FILE[1]/TRAN[1]"].value, "images/%ED%95%9C.png")
        self.assertEqual(tree.void_links[0]["record"], "@I2@")
        self.assertEqual(file_path("images/%ED%95%9C.png"), ("local", "images/한.png"))
        self.assertEqual(file_path("https://site.test/image?x=y"), ("remote", None))
        for value in ("../x", "foo/%2e%2e/x", "./media/.%2E/x", "media/item/.", "media/item/%2E", "./",
                      "./C:/x", "./media//x", "%2Fa", "x/%5cfoo", "C:/x", "x/AUX.png", "//host/x",
                      "x/image.png?query", "x/a%ZZ.jpg", "x/%00", "x/%FF", "file:///etc/passwd"):
            with self.subTest(value=value):
                self.assertEqual(file_path(value), ("unsafe_or_unsupported_local", None))

    def test_profile_rejects_zip_and_old_version(self):
        for raw in (b"PK\x03\x04", DEMO.GEDCOM.replace("7.0", "5.5.1").encode()):
            with self.assertRaises(ValueError):
                Gedcom(raw)

    def test_read_only_status_does_not_create_a_store(self):
        self.state("status", operation="absent", code=2)
        self.assertFalse(self.store.exists())


if __name__ == "__main__":
    unittest.main()
