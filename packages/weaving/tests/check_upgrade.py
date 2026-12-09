"""Check historical receipts and pending output across two installed CLI versions."""
# SPDX-License-Identifier: Apache-2.0
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

PACKAGE = Path(__file__).resolve().parents[1]
EXIT_AFTER_LINK = """
import os
import sys
from agent_domain_weaving.cli import main
from agent_domain_weaving.state import Workspace

publish = Workspace._publish
def publish_and_exit(stage, destination, payload):
    publish(stage, destination, payload)
    os._exit(85)

Workspace._publish = staticmethod(publish_and_exit)
raise SystemExit(main(sys.argv[1:]))
"""


def call(cli, *arguments, error=None):
    result = subprocess.run([cli, *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    body = json.loads(result.stdout)
    if error:
        assert result.returncode == 2 and body["error"]["code"] == error, body
    else:
        assert result.returncode == 0 and body["ok"], (body, result.stderr)
    return body


def check(alpha1, alpha1_python, alpha2, scratch):
    assert call(alpha1, "--version")["result"]["version"] == "0.1.0a1"
    assert call(alpha2, "--version")["result"]["version"] == "0.1.0a2"
    with tempfile.TemporaryDirectory(prefix="upgrade-", dir=scratch) as temporary:
        temporary = Path(temporary)
        scope = ("--state", str(temporary / "state"))
        source = temporary / "source.wif"
        raw = (PACKAGE / "examples" / "repeat-boundary.wif").read_bytes()
        source.write_bytes(raw)
        initial = call(alpha1, *scope, "import", "--operation-id", "import", "--input", str(source))["result"]
        patch_args = ("patch", "--operation-id", "patch", "--ref", initial["ref"], "--edits", '{"4":4}')
        old_patch = call(alpha1, *scope, *patch_args)
        candidate = old_patch["result"]["ref"]
        proof = call(alpha1, *scope, "verify", "--operation-id", "proof", "--ref", candidate,
                     "--periodic-ends", "--periodic-picks", "--max-float", "2")["result"]
        assert proof["data"]["passed"]

        output = temporary / "original-export.wif"
        export_args = ("export", "--operation-id", "export", "--ref", initial["ref"], "--out", str(output))
        interrupted = subprocess.run([alpha1_python, "-I", "-B", "-c", EXIT_AFTER_LINK, *scope, *export_args],
                                     capture_output=True, check=False)
        assert interrupted.returncode == 85, interrupted.stderr
        before = output.stat()
        stage, = temporary.glob(".adp-weaving-*.stage")
        assert stage.samefile(output) and output.read_bytes() == raw

        historical = call(alpha2, *scope, "status", "--operation-id", "patch")["result"]
        assert historical["state"] == "succeeded" and historical["receipt"] == old_patch
        assert call(alpha2, *scope, *patch_args) == {**old_patch, "replayed": True}
        call(alpha2, *scope, *patch_args[:-1], '{"4":3}', error="OPERATION_ID_CONFLICT")
        assert call(alpha2, *scope, "status", "--operation-id", "patch")["result"] == historical
        same_import = call(alpha2, *scope, "import", "--operation-id", "import-again", "--input", str(source))["result"]
        assert same_import["ref"] == initial["ref"] and same_import["draft_id"] == initial["draft_id"]

        committed = call(alpha2, *scope, "commit", "--operation-id", "commit", "--ref", candidate,
                         "--evidence", proof["artifact_id"])["result"]
        rethreaded = call(alpha2, *scope, "rethread", "--operation-id", "rethread", "--ref", committed["ref"],
                          "--end", "3", "--shaft", "1")["result"]
        assert rethreaded["parent_revision"] == committed["ref"]
        assert rethreaded["changes"] == [{"section": "THREADING", "index": 3, "before": 3, "after": 1}]

        pending = call(alpha2, *scope, "status", "--operation-id", "export")["result"]
        assert pending["state"] == "pending" and pending["receipt"] is None
        resumed = call(alpha2, *scope, *export_args)
        assert resumed["replayed"] and not stage.exists()
        after = output.stat()
        assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
        assert output.read_bytes() == raw and source.read_bytes() == raw
        receipt = call(alpha2, *scope, "status", "--operation-id", "export")["result"]
        assert receipt["state"] == "succeeded" and receipt["receipt"] == resumed

    print(json.dumps({"passed": True, "versions": ["0.1.0a1", "0.1.0a2"],
                      "checks": ["historical_receipt_and_replay", "id_conflict", "stable_import_identity",
                                 "historical_proof_commit", "new_operation", "pending_export_resume"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha1", type=Path, required=True, help="old installed CLI")
    parser.add_argument("--alpha1-python", type=Path, required=True, help="interpreter that installed alpha 1")
    parser.add_argument("--alpha2", type=Path, required=True, help="new installed CLI")
    parser.add_argument("--scratch", type=Path, required=True, help="parent directory for an isolated workspace")
    args = parser.parse_args()
    check(args.alpha1.resolve(), args.alpha1_python.resolve(), args.alpha2.resolve(), args.scratch.resolve())
