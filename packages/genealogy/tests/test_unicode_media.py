"""Exercise Unicode media paths with the filename spelling the host exposes."""

import io
import json
import runpy
import tempfile
import unicodedata
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from adp_genealogy.cli import main

NFC = "caf\u00e9.png"
NFD = unicodedata.normalize("NFD", NFC)
PNG = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples/make_demo.py"))["png"]
PHOTO = PNG((22, 88, 210))


def tree(path, filename):
    path.write_bytes((
        "0 HEAD\n1 GEDC\n2 VERS 7.0\n0 @I@ INDI\n1 OBJE @M@\n"
        f"0 @M@ OBJE\n1 FILE media/{filename}\n2 FORM image/png\n0 TRLR\n"
    ).encode("utf-8"))


def snapshot(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class UnicodeMediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "state.sqlite"

    def cli(self, *args, code=0):
        output = io.StringIO()
        with redirect_stdout(output):
            result = main([str(x) for x in args])
        data = json.loads(output.getvalue())
        self.assertEqual(result, code, data)
        return data

    def make_media(self, label, filename):
        folder = self.root / label
        (folder / "media").mkdir(parents=True)
        (folder / "media" / filename).write_bytes(PHOTO)
        actual, = (folder / "media").iterdir()
        return folder, actual.name

    def inspect(self, folder, filename, code=0):
        return self.cli("inspect", "--ged", folder / filename, "--media-root", folder, code=code)

    def plan(self, folder, filename, evidence, operation):
        revision = self.cli(
            "import", "--ged", folder / filename, "--media-root", folder, "--store", self.store,
            "--operation-id", f"import-{operation}",
        )["revision"]
        return self.cli(
            "propose", "--revision", revision, "--baseline", evidence, "--store", self.store,
            "--operation-id", f"propose-{operation}",
        )["plan"][0]

    def test_reference_uses_exact_spelling_from_inventory(self):
        for spelling in (NFC, NFD):
            with self.subTest(spelling=ascii(spelling)):
                folder, actual = self.make_media(str(len(spelling)), spelling)
                self.assertIn(actual, (NFC, NFD))
                for reference in (NFC, NFD):
                    tree(folder / "family.ged", reference)
                    before = snapshot(folder)
                    report = self.inspect(folder, "family.ged")
                    row, = report["files"]
                    self.assertTrue(report["ok"])
                    self.assertEqual(row["status"], "present" if reference == actual else "missing_or_excluded")
                    self.assertEqual(row["sha256"] is not None, reference == actual)
                    self.assertEqual(snapshot(folder), before)

    def test_digest_evidence_and_explicit_reference_correction(self):
        original, original_filename = self.make_media("original", "before.png")
        tree(original / "family.ged", original_filename)
        evidence = self.root / "baseline.json"
        baseline = self.cli("baseline", "--ged", original / "family.ged", "--media-root", original)
        evidence.write_text(json.dumps(baseline), encoding="utf-8")
        expected = baseline["baseline"]["references"]["@M@/FILE[1]"]["sha256"]

        received, actual = self.make_media("received", NFD)
        self.assertIn(actual, (NFC, NFD))
        tree(received / "family.ged", NFC if actual == NFD else NFD)
        before = snapshot(received)
        original_before = snapshot(original)
        row = self.plan(received, "family.ged", evidence, "unique")
        self.assertEqual(row["resolution"], "repair")
        self.assertEqual(row["matching_paths"], [f"media/{actual}"])
        self.assertIsNone(row["sha256"])
        self.assertEqual(row["expected_sha256"], expected)
        self.assertEqual(snapshot(received), before)

        (received / "media/another.png").write_bytes(PHOTO)
        duplicate = self.plan(received, "family.ged", evidence, "ambiguous")
        self.assertEqual(duplicate["resolution"], "ambiguous_digest_match")
        self.assertEqual(set(duplicate["matching_paths"]), {"media/another.png", f"media/{actual}"})
        self.assertIsNone(duplicate["copy_path"])

        tree(received / "corrected.ged", actual)
        corrected, = self.inspect(received, "corrected.ged")["files"]
        self.assertEqual((corrected["status"], corrected["sha256"]), ("present", expected))
        self.assertEqual(self.plan(received, "corrected.ged", evidence, "corrected")["resolution"], "preserved")
        self.assertEqual(snapshot(original), original_before)
        self.assertEqual({p: (received / p).read_bytes() for p in before}, before)

    def test_equivalent_names_with_distinct_bytes_fail_when_both_can_coexist(self):
        folder, actual = self.make_media("coexist", NFC)
        self.assertIn(actual, (NFC, NFD))
        other = NFD if actual == NFC else NFC
        try:
            with (folder / "media" / other).open("xb") as file:
                file.write(PNG((220, 12, 79)))
        except FileExistsError:
            self.skipTest("The fixture filesystem aliases NFC and NFD on exclusive create")
        self.assertEqual({p.name for p in (folder / "media").iterdir()}, {NFC, NFD})
        tree(folder / "family.ged", actual)
        before = snapshot(folder)
        result = self.inspect(folder, "family.ged", code=2)
        self.assertFalse(result["ok"])
        self.assertIn("Unicode alias", result["error"])
        self.assertEqual(snapshot(folder), before)
