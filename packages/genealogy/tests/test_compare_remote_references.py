"""Synthetic remote FILE and TRAN payloads. Never retrieve remote media."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from adp_genealogy.migration import baseline
from adp_genealogy.store import identity

SCRIPT = Path(__file__).resolve().parents[1] / "examples/compare_remote_references.py"
REMOTE = "https://example.invalid/private-image?code=" + "abcdef" * 400 + "&page=1"
LOCAL = "media/private-photo.png"


def synthetic_tree(first=REMOTE, second=LOCAL):
    return (
        "0 HEAD\r\n1 GEDC\r\n2 VERS 7.0\r\n0 @PRIVATEPERSON@ INDI\r\n"
        "1 NAME Synthetic /Private/\r\n1 OBJE @PRIVATEPHOTO@\r\n"
        f"0 @PRIVATEPHOTO@ OBJE\r\n1 FILE {first}\r\n2 FORM image/png\r\n"
        f"2 TRAN {second}\r\n3 FORM image/png\r\n0 TRLR\r\n"
    ).encode("utf-8-sig")


class RemoteComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ged = self.root / "received.ged"
        self.original = self.root / "trusted.json"
        self.received = self.root / "received.json"
        self.media = self.root / "media-root"
        self.media.mkdir()
        self.write_snapshot(self.original, synthetic_tree())

    def write_snapshot(self, target, raw):
        self.ged.write_bytes(raw)
        evidence = baseline(self.ged, self.media)
        target.write_text(json.dumps({"ok": True, "baseline": evidence}), encoding="utf-8")
        return evidence

    def check_report(self, exit_code, status):
        before = {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), str(self.original), str(self.received), str(self.ged)],
            capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, exit_code, result.stderr[:100])
        self.assertEqual(result.stderr, b"")
        self.assertEqual({p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}, before)
        report = json.loads(result.stdout)
        self.assertEqual(set(report), {"status", "counts", "slots"})
        self.assertEqual(report["status"], status)
        for secret in (b"example.invalid", b"private", b"page=", b"abcdef", b"synthetic", b"sha256"):
            self.assertNotIn(secret, result.stdout.lower())
        return report

    def test_unmodified_remote_and_moved_local_with_no_local_media(self):
        self.write_snapshot(self.received, synthetic_tree())
        report = self.check_report(0, "remote_text_matches")
        self.assertEqual(report["counts"], {"unchanged": 1})
        self.assertEqual(report["slots"], [{"slot": 1, "line": 8, "status": "unchanged"}])

    def test_moving_only_local_bytes_preserves_remote_text(self):
        old = self.media / LOCAL
        old.parent.mkdir()
        old.write_bytes(b"synthetic local media")
        self.write_snapshot(self.original, synthetic_tree())
        old.rename(old.with_name("moved.png"))
        self.write_snapshot(self.received, synthetic_tree(second="media/moved.png"))
        self.assertEqual(self.check_report(0, "remote_text_matches")["counts"], {"unchanged": 1})

    def test_query_tail_and_transitions_report_only_slot_positions(self):
        for first, second, statuses in (
            (REMOTE[:-1] + "2", LOCAL, ["changed"]),
            (LOCAL, REMOTE, ["remote_to_local", "local_to_remote"]),
            ("../private.png", LOCAL, ["unsupported_path"]),
        ):
            with self.subTest(statuses=statuses):
                self.write_snapshot(self.received, synthetic_tree(first, second))
                result = self.check_report(1, "review_required")
                self.assertEqual(result["counts"], dict.fromkeys(statuses, 1))
                self.assertEqual([row["status"] for row in result["slots"]], statuses)
                self.assertEqual([row["line"] for row in result["slots"]], [8, 10][:len(statuses)])

    def test_reject_incomparable_structure_stale_tree_and_corrupt_evidence(self):
        self.write_snapshot(self.received, synthetic_tree().replace(b"@PRIVATEPERSON@", b"@OTHER@"))
        self.assertEqual(self.check_report(2, "incomparable")["slots"], [])
        self.write_snapshot(self.received, synthetic_tree())
        self.ged.write_bytes(synthetic_tree(first=REMOTE[:-1] + "2"))
        self.assertEqual(self.check_report(2, "incomparable")["slots"], [])
        self.received.write_bytes(b"private invalid JSON")
        self.assertEqual(self.check_report(2, "incomparable")["slots"], [])

    def test_recomputed_digest_cannot_pair_wrong_slots_or_attachments(self):
        for tamper in ("slots", "links", "received_payload"):
            with self.subTest(tamper=tamper):
                data = self.write_snapshot(self.received, synthetic_tree())
                refs = data["references"]
                key = "@PRIVATEPHOTO@/FILE[1]"
                if tamper == "slots":
                    refs["@OTHER@/FILE[1]"] = refs.pop(key)
                elif tamper == "links":
                    refs[key]["attachments"] = []
                else:
                    refs[key]["payload"] = REMOTE + "altered"
                del data["id"]
                data["id"] = identity("baseline", data)
                self.received.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(self.check_report(2, "incomparable")["slots"], [])

    def test_local_only_receipt_does_not_claim_remote_coverage(self):
        self.write_snapshot(self.original, synthetic_tree(first=LOCAL))
        self.write_snapshot(self.received, synthetic_tree(first=LOCAL))
        self.assertEqual(self.check_report(1, "no_remote_slots")["counts"], {})
