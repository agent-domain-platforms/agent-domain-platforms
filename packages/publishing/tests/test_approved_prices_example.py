"""Public example assertions for exact whole-batch price approval."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


PROFILE = "catalog-table-a4@1"
REVISION = "rev-example"
REF = {"kind": "revision", "id": REVISION, "request_field": "base_revision_id"}
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "check-approved-prices.py"


class ApprovedPriceExample(unittest.TestCase):
    def test_only_exact_nonempty_batch_can_stage(self):
        expected = [{"row_id": "001", "price": "000995"}, {"row_id": "002", "price": "000120"}]
        fragments = [{"row_id": x["row_id"], "changes": {"price": x["price"]}} for x in expected]
        approval = {"base_revision_id": REVISION, "prices": expected}
        plan = {"ok": True, "profile": PROFILE, "base_revision_id": REVISION, "reference": REF,
                "operation_id": "plan", "changed_cells": 2, "edits": fragments}
        head = {"ok": True, "active_profile": PROFILE, "head_revision_id": REVISION, "revision_id": REVISION, "reference": REF}
        # The guard consumes files just as the README example does.
        with TemporaryDirectory() as directory:
            files = [Path(directory) / name for name in ("plan.json", "approval.json", "head.json")]
            command = [sys.executable, "-I", "-B", str(EXAMPLE),
                       "--plan", str(files[0]), "--approval", str(files[1]), "--head", str(files[2])]
            cases = [
                ("exact", {}, {}, None),
                ("id-lost-zero", {}, {"prices": [{**expected[0], "row_id": "1"}, expected[1]]}, "APPROVAL_MISMATCH"),
                ("price-lost-zero", {}, {"prices": [{**expected[0], "price": "995"}, expected[1]]}, "APPROVAL_MISMATCH"),
                ("numeric-approval", {}, {"prices": [{**expected[0], "price": 995}, expected[1]]}, "INVALID_PRICE_ENTRY"),
                ("missing", {}, {"prices": expected[:1]}, "APPROVAL_MISMATCH"),
                ("unused", {}, {"prices": [*expected, {"row_id": "003", "price": "000130"}]}, "APPROVAL_MISMATCH"),
                ("duplicate", {}, {"prices": [*expected, expected[0]]}, "DUPLICATE_PRICE_ROW"),
                ("reordered-approval", {}, {"prices": list(reversed(expected))}, "APPROVAL_ORDER_MISMATCH"),
                ("reordered-table", {"ok": False, "error": {"code": "ROW_ORDER_CHANGED"}}, {}, "PLAN_REFUSED"),
                ("empty", {"edits": [], "changed_cells": 0}, {}, "EMPTY_PLAN"),
                ("mixed", {"edits": [{"row_id": "001", "changes": {"price": "000995", "spec": "new"}}]}, {}, "NON_PRICE_EDIT"),
                ("stale-approval", {}, {"base_revision_id": "rev-old"}, "APPROVAL_BASE_MISMATCH"),
                ("stale-plan", {"base_revision_id": "rev-old"}, {}, "PLAN_BASE_MISMATCH"),
            ]
            for name, plan_changes, approval_changes, error in cases:
                with self.subTest(case=name):
                    for path, doc in zip(files, ({**plan, **plan_changes}, {**approval, **approval_changes}, head)):
                        path.write_text(json.dumps(doc), encoding="utf-8")
                    before = [path.read_bytes() for path in files]
                    completed = subprocess.run(command, capture_output=True, check=False, encoding="utf-8", timeout=15)
                    reply = json.loads(completed.stdout)
                    if error is None:
                        self.assertEqual((completed.returncode, reply["decision"], reply["edits"], reply["reference"]),
                                         (0, "ready_to_stage", fragments, REF))
                    else:
                        self.assertEqual((completed.returncode, reply["decision"], reply["error"]["code"]), (1, "stop", error))
                        self.assertNotIn("edits", reply)
                        self.assertNotIn("reference", reply)
                        if name == "reordered-table":
                            self.assertEqual(reply["error"]["planner_code"], "ROW_ORDER_CHANGED")
                    self.assertEqual([path.read_bytes() for path in files], before)
