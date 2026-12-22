import csv
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import tempfile
import unittest

from adp_photo.cli import main


PACKAGE = Path(__file__).resolve().parents[1]
make_fixture = runpy.run_path(str(PACKAGE / "examples" / "make_fixture.py"))["make_fixture"]


class FilenameTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        parent = Path(temporary.name)
        self.root = parent / "source"
        self.workspace = parent / "unused-workspace"
        make_fixture(self.root, filenames_only=True)

    def call(self, *arguments, expected_exit=0):
        stream = StringIO()
        with redirect_stdout(stream):
            code = main(list(arguments))
        self.assertEqual(code, expected_exit, stream.getvalue())
        result = json.loads(stream.getvalue())
        self.assertEqual(result["ok"], expected_exit == 0)
        return result

    def match(self, *selections, scopes="scopes.csv", expected_exit=0):
        args = ["--workspace", str(self.workspace), "match-filenames", "--root", str(self.root),
                "--scopes", scopes]
        for name in selections:
            args.extend(("--selections", name))
        return self.call(*args, expected_exit=expected_exit)

    def table(self, name, header, rows):
        with (self.root / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def test_batch_read_only_and_deterministic(self):
        def files_snapshot():
            return {
                path.relative_to(self.root).as_posix(): path.read_bytes()
                for path in self.root.rglob("*") if path.is_file()
            }

        before = files_snapshot()
        self.assertNotIn("mapping.csv", before)
        result = self.match("initial-names.csv", "latest-names.csv")
        self.assertEqual(result, self.match("initial-names.csv", "latest-names.csv"))
        self.assertEqual(result["inventory"]["raw_count"], 7)
        first, second = result["lists"]
        self.assertEqual(first["counts"], {"matched": 1, "ambiguous": 1, "missing": 2, "conflict": 0, "invalid": 0})
        self.assertEqual(second["counts"], {"matched": 2, "ambiguous": 0, "missing": 0, "conflict": 2, "invalid": 1})
        self.assertEqual(first["rows"][0]["match"], {"session_id": "cam-a", "raw": "cam-a/original/IMG_0001.nef"})
        self.assertEqual(first["rows"][1]["status"], "ambiguous")
        self.assertIsNone(first["rows"][1]["match"])
        self.assertEqual([item["session_id"] for item in first["rows"][1]["candidates"]], ["cam-a", "cam-b"])
        self.assertEqual(first["rows"][2]["reason"], "outside_session")
        self.assertIsNone(first["rows"][2]["match"])
        self.assertEqual(first["rows"][2]["other_session_candidates"][0]["session_id"], "cam-a")
        self.assertEqual(first["rows"][3]["reason"], "no_matching_raw")
        self.assertEqual(second["rows"][2]["reason"], "repeated_raw_in_list")
        self.assertIsNone(second["rows"][2]["match"])
        self.assertEqual(second["rows"][4]["reason"], "unsupported_extension")
        self.assertEqual(files_snapshot(), before)
        self.assertFalse(self.workspace.exists())

    def test_raw_suffix_is_explicit_and_same_raw_can_appear_in_two_lists(self):
        extra = self.root / "cam-a/original/img_0001.ARW"
        extra.write_bytes(b"second raw candidate")
        self.table("one.csv", ("session_id", "filename"), [
            ("cam-a", "IMG_0001"), ("cam-a", "img_0001.NEF"),
            ("cam-a", "IMG_0001.arw"), ("unlisted", "IMG_0001.nef"),
        ])
        self.table("two.csv", ("session_id", "filename"), [("cam-a", "IMG_0001.NEF")])
        first, second = self.match("one.csv", "two.csv")["lists"]
        self.assertEqual(first["rows"][0]["status"], "ambiguous")
        self.assertIsNone(first["rows"][0]["match"])
        self.assertEqual(first["rows"][1]["match"]["raw"], "cam-a/original/IMG_0001.nef")
        self.assertEqual(first["rows"][2]["match"]["raw"], "cam-a/original/img_0001.ARW")
        self.assertEqual(first["rows"][3]["reason"], "unknown_session")
        self.assertEqual(second["rows"][0]["match"], first["rows"][1]["match"])

    def test_nested_paths_and_name_inventory_changes(self):
        first = self.match("initial-names.csv")
        nested = self.root / "cam-b/original/subfolder"
        nested.mkdir()
        path = nested / "IMG_0003.nef"
        path.write_bytes(b"synthetic RAW")
        second = self.match("initial-names.csv")
        self.assertNotEqual(first["report"], second["report"])
        self.assertEqual(second["lists"][0]["rows"][2]["match"]["raw"], "cam-b/original/subfolder/IMG_0003.nef")
        path.write_bytes(b"changed media bytes")
        self.assertEqual(second, self.match("initial-names.csv"))

    def test_case_only_raw_paths_are_conflicts_when_filesystem_can_store_them(self):
        path = self.root / "cam-a/original/img_0001.NEF"
        if path.exists():
            self.skipTest("Filesystem cannot create case-only distinct RAW paths")
        path.write_bytes(b"different raw")
        self.table("one.csv", ("session_id", "filename"), [("cam-a", "IMG_0001.NEF")])
        row = self.match("one.csv")["lists"][0]["rows"][0]
        self.assertEqual(row["reason"], "case_colliding_raw_paths")
        self.assertEqual(len(row["candidates"]), 2)
        self.assertIsNone(row["match"])

    def test_case_colliding_scope_ancestors_from_declared_paths(self):
        proof = self.root / "CAM-A/proof"
        if not proof.is_dir():
            proof.mkdir(parents=True)
        (proof / "other.nef").write_bytes(b"synthetic raw")
        self.table("scope-case.csv", ("session_id", "raw_dir"), [
            ("one", "cam-a/original"), ("two", "CAM-A/proof")
        ])
        self.table("one.csv", ("session_id", "filename"), [("one", "IMG_0001.nef")])
        row = self.match("one.csv", scopes="scope-case.csv")["lists"][0]["rows"][0]
        self.assertEqual(row["reason"], "case_colliding_raw_paths")
        self.assertIsNone(row["match"])

    def test_reports_invalid_csv_paths_and_overlapping_scope(self):
        self.assertEqual(self.match("../outside.csv", expected_exit=2)["error"]["code"], "unsafe_path")
        self.table("invalid.csv", ("session_id", "filename"), [("", "dir/IMG_0001.JPG")])
        self.assertEqual(self.match("invalid.csv", expected_exit=2)["error"]["code"], "unsafe_path")
        self.table("invalid.csv", ("session_id", "filename"), [("", "")])
        self.assertEqual(self.match("invalid.csv", expected_exit=2)["error"]["code"], "invalid_csv")
        self.table("scope-overlap.csv", ("session_id", "raw_dir"), [
            ("one", "cam-a"), ("two", "cam-a/original"),
        ])
        self.assertEqual(self.match("initial-names.csv", scopes="scope-overlap.csv", expected_exit=2)
                         ["error"]["code"], "conflicting_evidence")
        self.table("scope-missing.csv", ("session_id", "raw_dir"), [("cam-a", "absent/raw")])
        self.assertEqual(self.match("initial-names.csv", scopes="scope-missing.csv", expected_exit=2)
                         ["error"]["code"], "unsafe_path")
        self.assertFalse(self.workspace.exists())

    def test_capability_advertises_command(self):
        discovered = self.call("capabilities")
        source = json.loads((PACKAGE / "capabilities.json").read_text(encoding="utf-8"))
        self.assertEqual(discovered, {"ok": True, **source})
        self.assertTrue(discovered["commands"]["match-filenames"]["result_contract"]["read_only"])
        self.assertIn("commit", discovered["commands"])


if __name__ == "__main__":
    unittest.main()
