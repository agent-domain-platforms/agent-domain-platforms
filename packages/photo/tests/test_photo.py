from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from adp_photo import delivery
from adp_photo.files import PhotoError, file_digest
from adp_photo.workflow import run


PACKAGE = Path(__file__).resolve().parents[1]
make_fixture = runpy.run_path(str(PACKAGE / "examples" / "make_fixture.py"))["make_fixture"]


class PhotoWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.originals = base / "originals"
        self.workspace = base / "work"
        make_fixture(self.originals)
        self.inputs = {
            "root": str(self.originals), "before": "before.csv", "after": "after.csv",
            "mapping": "mapping.csv", "xmp": "xmp.csv",
        }

    def call(self, command, operation=None, **arguments):
        return run(self.workspace, command, arguments, operation)

    def candidate(self):
        imported = self.call("import_inputs", "import", **self.inputs)
        proposal = self.call("propose", "propose", source=imported["source"])
        validation = self.call("validate", "validate", candidate=proposal["candidate"])
        return proposal, validation

    def commit_args(self):
        proposal, validation = self.candidate()
        return {"candidate": proposal["candidate"], "validation": validation["validation"]}

    def committed(self):
        return self.call("commit", "commit", **self.commit_args(), accept_unresolved=True)["revision"]

    def original_hashes(self):
        return {str(path): file_digest(path) for path in self.originals.rglob("*") if path.is_file()}

    def test_two_swaps_and_ambiguous_row(self):
        originals = self.original_hashes()
        proposal, validation = self.candidate()
        self.assertEqual(validation["counts"], {"retained": 1, "added": 2, "withdrawn": 2, "unresolved": 1})
        self.assertEqual([(row["session_id"], row["asset_id"]) for row in proposal["delta"]["added"]],
                         [("cam-a", "new-a"), ("cam-b", "new-b")])
        self.assertEqual([row["asset_id"] for row in proposal["delta"]["withdrawn"]], ["old-a", "old-b"])
        retained, = proposal["delta"]["retained"]
        self.assertEqual((retained["asset_id"], retained["previous_selection_id"], retained["selection_id"]),
                         ("keep", "IMG_0003", "KEEP-renamed"))
        pending, = proposal["delta"]["unresolved"]
        self.assertEqual(pending["reason"], "ambiguous_mapping")
        self.assertEqual(pending["candidate_asset_ids"], ["possible-a", "possible-b"])
        arguments = {"candidate": proposal["candidate"], "validation": validation["validation"]}
        with self.assertRaisesRegex(PhotoError, "acknowledge"):
            self.call("commit", "commit", **arguments, accept_unresolved=False)
        self.assertIsNone(self.call("status")["head"])
        committed = self.call("commit", "commit", **arguments, accept_unresolved=True)
        revision = committed["revision"]
        self.assertEqual(self.call("commit", "commit", **arguments, accept_unresolved=True), committed)
        exported = self.call("export", "export", revision=revision)
        self.assertEqual(self.call("verify", revision=revision), exported)
        folder = Path(exported["folder"])
        self.assertEqual(sorted(item.relative_to(folder).as_posix() for item in folder.rglob("*") if item.is_file()), [
            "manifest.json",
            "media/cam-a/new-a/IMG_0002.nef", "media/cam-a/new-a/IMG_0002.xmp",
            "media/cam-b/new-b/IMG_0002.nef", "media/cam-b/new-b/IMG_0002.xmp",
        ])
        self.assertEqual(self.original_hashes(), originals)
        self.assertEqual(self.call("status", operation_id="export")["receipt"], exported)
        with self.assertRaisesRegex(PhotoError, "already has another request"):
            self.call("export", "commit", revision=revision)

    def test_stale_inputs_preserve_committed_head(self):
        head = self.committed()
        first = self.call("status")["source"]
        proposal = self.call("propose", "propose-next", source=first)
        validation = self.call("validate", "validate-next", candidate=proposal["candidate"])
        proof = self.originals / "cam-a" / "proof" / "IMG_0002.jpg"
        proof.write_bytes(proof.read_bytes() + b"changed")
        with self.assertRaisesRegex(PhotoError, "changed"):
            self.call("commit", "commit-next", candidate=proposal["candidate"],
                      validation=validation["validation"], accept_unresolved=True)
        self.assertEqual(self.call("status")["head"], head)
        updated = self.call("import_inputs", "import-next", **self.inputs)["source"]
        different = self.call("propose", "new-candidate", source=updated)["candidate"]
        with self.assertRaisesRegex(PhotoError, "different candidate"):
            self.call("commit", "commit-next", candidate=different,
                      validation=validation["validation"], accept_unresolved=True)
        self.assertEqual(self.call("status")["head"], head)
        with self.assertRaisesRegex(PhotoError, "newer source revision"):
            self.call("export", "export", revision=head)

    def test_resume_partial_copy(self):
        revision = self.committed()

        def interrupt(source, stream):
            stream.write(b"partial")
            raise OSError("simulated interruption")

        with patch.object(delivery, "copy_media", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "interruption"):
                self.call("export", "export", revision=revision)
        parent = self.workspace / "deliveries"
        self.assertEqual([path.name for path in parent.iterdir()], [f".{revision}.partial"])
        self.assertIsNone(self.call("status", operation_id="export")["receipt"])
        exported = self.call("export", "export", revision=revision)
        self.assertEqual(self.call("export", "export", revision=revision), exported)
        self.assertEqual([path.name for path in parent.iterdir()], [revision])
        self.assertEqual(exported["verified_files"], 4)

    def test_resume_promotion_before_receipt_and_detect_tampering(self):
        revision = self.committed()
        actual_verify = delivery.verify

        def interrupt(folder, plan):
            if folder.name == revision:
                raise OSError("simulated interruption after rename")
            return actual_verify(folder, plan)

        with patch.object(delivery, "verify", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "interruption"):
                self.call("export", "export", revision=revision)
        folder = self.workspace / "deliveries" / revision
        self.assertTrue(folder.is_dir())
        self.assertIsNone(self.call("status", operation_id="export")["receipt"])
        recovered = self.call("export", "export", revision=revision)
        manifest = folder / "manifest.json"
        originally = manifest.read_bytes()
        manifest.write_bytes(originally + b" ")
        for command, operation in (("verify", None), ("export", "export")):
            with self.assertRaisesRegex(PhotoError, "bytes differ"):
                self.call(command, operation, revision=revision)
        manifest.write_bytes(originally)
        item = json.loads(originally)["files"][0]
        (folder / item["path"]).write_bytes(b"other image")
        with self.assertRaisesRegex(PhotoError, "bytes differ"):
            self.call("verify", revision=revision)
        (folder / item["path"]).write_bytes((self.originals / item["source"]).read_bytes())
        (folder / "unexpected.txt").touch()
        with self.assertRaisesRegex(PhotoError, "files or directories differ"):
            self.call("verify", revision=revision)
        (folder / "unexpected.txt").unlink()
        self.assertEqual(self.call("verify", revision=revision), recovered)

    def test_reject_overlap_before_creating_workspace_and_traversal(self):
        unsafe = self.originals / "new-workspace"
        with self.assertRaisesRegex(PhotoError, "disjoint"):
            run(unsafe, "import_inputs", self.inputs, "import")
        self.assertFalse(unsafe.exists())
        args = {**self.inputs, "before": "../before.csv"}
        with self.assertRaisesRegex(PhotoError, "relative path"):
            self.call("import_inputs", "import", **args)

    def test_reject_source_and_output_links(self):
        def make_link(path, target):
            try:
                path.symlink_to(target, target_is_directory=True)
                return path.unlink
            except OSError as error:
                if sys.platform != "win32" or error.winerror != 1314:
                    raise
                # Junctions exercise the Windows reparse-point guard without admin privileges.
                powershell = "New-Item -ItemType Junction -Path $args[0] -Target $args[1] | Out-Null"
                quoted = ["'" + str(pathlike).replace("'", "''") + "'" for pathlike in (path, target)]
                command = f"& {{ {powershell} }} {' '.join(quoted)}"
                subprocess.run(["powershell", "-NoProfile", "-Command", command],
                               capture_output=True, check=True)
                return path.rmdir

        outside = self.workspace.parent / "external"
        outside.mkdir()
        malicious = self.originals / "cam-a" / "original"
        malicious.rename(malicious.with_name("saved"))
        remove_link = make_link(malicious, outside)
        with self.assertRaisesRegex(PhotoError, "Links and reparse points"):
            self.call("import_inputs", "import", **self.inputs)
        remove_link()
        malicious.with_name("saved").rename(malicious)
        revision = self.committed()
        remove_link = make_link(self.workspace / "deliveries", outside)
        with self.assertRaisesRegex(PhotoError, "Links and reparse points"):
            self.call("export", "export", revision=revision)
        self.assertEqual(list(outside.iterdir()), [])
        remove_link()

    def test_ambiguous_other_revision_prevents_copy(self):
        after = self.originals / "after.csv"
        with after.open("a", encoding="utf-8") as stream:
            stream.write("cam-a,IMG_0004\n")
        mapping = self.originals / "mapping.csv"
        with mapping.open("a", encoding="utf-8") as stream:
            stream.write("cam-a,IMG_0004,possible-a,cam-a/proof/IMG_0004.jpg,cam-a/original/IMG_0004.nef\n")
        with (self.originals / "before.csv").open("a", encoding="utf-8") as stream:
            stream.write("cam-a,choice-unknown\n")
        proposal, _ = self.candidate()
        self.assertEqual([row["asset_id"] for row in proposal["delta"]["added"]], ["new-a", "new-b"])
        self.assertIn("ambiguous_other_revision", [row["reason"] for row in proposal["delta"]["unresolved"]])

    def test_concurrent_export_is_serialized(self):
        revision = self.committed()
        code = (
            "import sys; from adp_photo.cli import main; "
            "raise SystemExit(main(sys.argv[1:]))"
        )
        args = [
            sys.executable, "-B", "-c", code, "--workspace", str(self.workspace),
            "export", "--revision", revision, "--operation-id", "export",
        ]
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as first:
            second = subprocess.run(args, capture_output=True, timeout=20)
            output, errors = first.communicate(timeout=20)
            self.assertEqual(first.returncode, 0, (output, errors))
            self.assertEqual(second.returncode, 0, (second.stdout, second.stderr))
        self.assertEqual(json.loads(output), json.loads(second.stdout))
        with closing(sqlite3.connect(self.workspace / "photo.sqlite3", autocommit=True)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM receipts WHERE id='export'").fetchone(), (1,))

    def test_case_only_session_conflict_is_blocked_before_commit(self):
        head = self.committed()
        prior = self.call("export", "export-original", revision=head)
        original_status = self.call("status")
        for name in ("before.csv", "after.csv", "mapping.csv", "xmp.csv"):
            table = self.originals / name
            table.write_bytes(table.read_bytes().replace(b"cam-b,", b"CAM-A,"))

        with self.assertRaises(PhotoError) as failure:
            self.call("import_inputs", "import-next", **self.inputs)
        self.assertEqual(failure.exception.code, "conflicting_evidence")
        self.assertIn("'CAM-A' and 'cam-a'", str(failure.exception))
        self.assertEqual(self.call("status"), original_status)
        self.assertIsNone(self.call("status", operation_id="import-next")["receipt"])
        self.assertEqual(self.call("verify", revision=head), prior)
        self.assertEqual([path.name for path in Path(prior["folder"]).parent.iterdir()], [head])

        # The same two session IDs are safe when only one produces files.
        after = self.originals / "after.csv"
        after.write_bytes(after.read_bytes().replace(b"CAM-A,IMG_0002", b"CAM-A,IMG_0001"))
        imported = self.call("import_inputs", "import-next", **self.inputs)
        self.assertEqual(self.call("import_inputs", "import-next", **self.inputs), imported)
        proposal = self.call("propose", "propose-next", source=imported["source"])
        self.assertEqual([item["asset_id"] for item in proposal["delta"]["added"]], ["new-a"])
        validated = self.call("validate", "validate-next", candidate=proposal["candidate"])
        revision = self.call("commit", "commit-next", candidate=proposal["candidate"],
                             validation=validated["validation"], accept_unresolved=True)["revision"]
        handoff = self.call("export", "export-next", revision=revision)
        self.assertEqual(handoff["verified_files"], 2)
        self.assertEqual(self.call("export", "export-next", revision=revision), handoff)
        self.assertEqual(self.call("verify", revision=head), prior)


if __name__ == "__main__":
    unittest.main()
