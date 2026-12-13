# SPDX-License-Identifier: Apache-2.0
"""Reproduce the public Alpha 9 two-card overflow and repair example locally."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


VERSION = "0.1.0a5"
POLICY = "fixed-card-ink@1"
BEFORE = {"card-A": "SKU-A", "card-B": "SKU-B"}
AFTER = {"card-A": "SKU-B", "card-B": "SKU-A"}


def need(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def edit_base(receipt, kind, value):
    expected_key = f"base_{kind}_id"
    ref = receipt["reference"]
    need(ref["request_field"] == expected_key and ref["id"] == value, "unexpected edit-base reference")
    return {expected_key: value}


def compose(state, cli, package, out, trace):
    scratch = state.parent
    environment = {key: value for key, value in os.environ.items() if key not in {"PYTHONHOME", "PYTHONPATH"}}
    environment.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch),
                       PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")

    def call(name, error=None, **request):
        command = [cli, "--version"] if name == "--version" else [cli, "--state", str(state), name]
        if request:
            command.extend(["--request", "-"])
        response = subprocess.run(command, cwd=scratch, env=environment, shell=False,
                                  input=json.dumps(request) if request else "", capture_output=True,
                                  encoding="utf-8", timeout=120)
        value = json.loads(response.stdout)
        trace.append({"argv": command, "request": request, "exit_code": response.returncode, "response": value})
        if error is not None:
            need(response.returncode == 1 and value.get("error", {}).get("code") == error,
                 f"{name} did not return the expected {error} error")
        else:
            need(response.returncode == 0 and value.get("ok", True) is True, f"{name} failed")
        return value

    def export(revision, op):
        receipt = call("export", operation_id=op, revision_id=revision["revision_id"])
        path = Path(receipt["path"]).resolve(strict=True)
        need(path.is_relative_to(state), "export path escaped the state directory")
        data = path.read_bytes()
        need(receipt["artifact_id"] == revision["artifact_id"]
             and sha256(data).hexdigest() == receipt["sha256"], "export differs from committed artifact")
        return receipt, data

    resources = package / "src/agent_domain_publishing/resources"
    fixture = read_json(resources / "example.json")
    task = read_json(package / "examples/slot-swap-task.json")["input"]["approved_sku_a"]
    preferred = task["description"]["preferred"]
    fallback = task["description"]["fallback_if_preferred_does_not_fit"]
    need(preferred == "W" * 100, "expected the released 100-W input")
    need(call("--version")["version"] == VERSION, "unexpected installed publishing version")

    initial = call("init", operation_id="example", example=True)
    head = call("inspect")
    need(initial["revision"] == 0 and initial["data"] == fixture
         and head["head_revision_id"] == initial["revision_id"] and head["slot_assignments"] == BEFORE,
         "initial state differs from the two-card fixture")
    png = (resources / "assets" / task["image"]).read_bytes()
    need(head["approved_assets"]["SKU-A"][task["image"]] == sha256(png).hexdigest(),
         "the alternate PNG does not match its registered approval")
    original, old_bytes = export(initial, "export-initial")

    edited = call("patch", operation_id="preferred-edits", **edit_base(head, "revision", initial["revision_id"]),
                  changes=[{"sku": "SKU-A", "field": key, "value": value} for key, value in
                           (("name", task["name"]), ("image", task["image"]), ("description", preferred))])
    swapped = call("swap-slots", operation_id="swap", **edit_base(edited, "candidate", edited["candidate_id"]),
                   slot_ids=["card-A", "card-B"])
    rejected = call("validate", operation_id="check-preferred", candidate_id=swapped["candidate_id"])
    overflows = [diagnostic for diagnostic in rejected["diagnostics"]
                 if diagnostic["code"] == "DESCRIPTION_OVERFLOW" and
                 (diagnostic.get("sku"), diagnostic.get("field"), diagnostic.get("slot_id")) ==
                 ("SKU-A", "description", "card-B")]
    need(rejected["passed"] is False and rejected["artifact_id"] is None
         and swapped["slot_assignments"] == AFTER and overflows, "expected a blocking overflow")
    widths = next(item for item in rejected["metrics"]["measurements"]
                  if item["sku"] == "SKU-A" and item["field"] == "description")
    need(widths["max_unbreakable_width_pt"] > widths["allowed_width_pt"], "expected width to exceed the frame")
    blocked = call("commit", "VALIDATION_FAILED", operation_id="blocked-commit",
                   candidate_id=swapped["candidate_id"], validation_id=rejected["validation_id"])
    need(call("inspect") == head, "rejected commit changed the accepted head")
    _, rechecked_bytes = export(initial, "export-after-rejection")
    need(rechecked_bytes == old_bytes, "rejected commit changed the accepted PDF bytes")

    repaired = call("patch", operation_id="approved-fallback",
                    **edit_base(swapped, "candidate", swapped["candidate_id"]),
                    changes=[{"sku": "SKU-A", "field": "description", "value": fallback}])
    expected_a = {**fixture["products"][0], "name": task["name"], "image": task["image"], "description": fallback}
    expected = {**fixture, "products": [expected_a, fixture["products"][1]]}
    candidate = call("inspect", candidate_id=repaired["candidate_id"])
    need(candidate["data"] == expected and candidate["slot_assignments"] == AFTER,
         "fallback dropped or changed another pending edit")
    checked = call("validate", operation_id="check-fallback", candidate_id=repaired["candidate_id"])
    need(checked["passed"] is True and checked["validation_policy"] == POLICY and not checked["diagnostics"]
         and checked["candidate_id"] == repaired["candidate_id"]
         and checked["candidate_sha256"] == repaired["candidate_sha256"]
         and checked["slot_assignments"] == AFTER and call("inspect") == head,
         "passing candidate validation differs or advanced the head")

    request = {"operation_id": "commit-fallback", "candidate_id": repaired["candidate_id"],
               "validation_id": checked["validation_id"]}
    edition = call("commit", **request)
    head_after = call("inspect")
    need(edition["revision"] == 1 and head_after["head_revision_id"] == edition["revision_id"]
         and head_after["data"] == expected and edition["slot_assignments"] == AFTER,
         "wrong committed edition")
    need(call("commit", **request) == edition, "exact retry changed the commit receipt")
    exported, new_bytes = export(edition, "export-committed")
    need(exported["artifact_id"] == checked["artifact_id"]
         and exported["sha256"] == checked["metrics"]["pdf_sha256"], "export is not the checked PDF")
    _, history = export(initial, "export-history")
    need(history == old_bytes, "later commit changed the previous PDF")
    before_file, after_file = out / "before.pdf", out / "after.pdf"
    before_file.write_bytes(old_bytes)
    after_file.write_bytes(new_bytes)

    # Reuse the released independent PDF test oracle without importing engine code.
    oracle = runpy.run_path(str(package / "tests/pdf_oracle.py"))
    layout = read_json(resources / "layout_contract.json")
    checks = unittest.TestCase()
    original_pdf = oracle["assert_pdf_matches"](checks, before_file, fixture, layout, resources, slot_assignments=BEFORE)
    final_pdf = oracle["assert_pdf_matches"](checks, after_file, expected, layout, resources, slot_assignments=AFTER)
    oracle["assert_card_translated"](checks, original_pdf, final_pdf,
                                     before_origin_mm=(110, 40), after_origin_mm=(15, 40), sku="SKU-B")

    def summary(revision, receipt, observed, filename):
        return {"revision": revision["revision"], "revision_id": revision["revision_id"],
                "artifact_id": revision["artifact_id"], "pdf_sha256": receipt["sha256"], "file": filename,
                "slot_assignments": revision["slot_assignments"], "pages": len(observed["pages"]),
                "text_regions_checked": len(observed["ink_checks"]),
                "source_rgb_images_checked": len(observed["pages"][0]["images"])}

    return {"domain": "publishing", "package_version": VERSION, "release": "v0.1.0-alpha.9", "ok": True,
            "profile": "fixed-card-a4@2", "validation_policy": POLICY,
            "fixture": "synthetic-catalog-slot-swap-1",
            "rejected": {"diagnostic": "DESCRIPTION_OVERFLOW", "sku": "SKU-A", "field": "description",
                         "slot_id": "card-B", "input_length": len(preferred),
                         "unbreakable_width_pt": round(widths["max_unbreakable_width_pt"], 3),
                         "allowed_width_pt": round(widths["allowed_width_pt"], 3),
                         "commit_error": blocked["error"]["code"]},
            "approved": {"name": task["name"], "description": fallback, "image": task["image"]},
            "before": summary(initial, original, original_pdf, "before.pdf"),
            "after": {**summary(edition, exported, final_pdf, "after.pdf"),
                      "candidate_sha256": repaired["candidate_sha256"], "validation_id": checked["validation_id"]},
            "checks": {"prior_pdf_bytes_preserved": True, "fallback_preserved_other_edits": True,
                       "untouched_card_translated_95_mm": True, "validation_leaves_head_unchanged": True,
                       "exact_commit_retry_matches": True, "export_matches_passing_validation": True,
                       "before_and_after_pdf_read_independently": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path, help="publishing package root from the tagged source")
    parser.add_argument("--out", required=True, type=Path, help="new local directory with an existing parent")
    parser.add_argument("--cli", default="adp-publishing", help="installed executable or command")
    parser.add_argument("--private-trace", action="store_true", help="retain local paths and CLI responses for private verification")
    args = parser.parse_args()
    out = args.out.resolve()
    package = args.package.resolve(strict=True)
    cli = shutil.which(args.cli)
    need(cli is not None, "installed adp-publishing was not found")
    cli = str(Path(cli).resolve())
    need(not out.is_relative_to(package), "the output directory must be outside the package")
    out.mkdir(exist_ok=False)
    trace = []
    try:
        with TemporaryDirectory(prefix="card-work-", dir=out) as directory:
            scratch = Path(directory).resolve()
            need(scratch.parent == out, "temporary workspace escaped output")
            result = compose(scratch / "catalog", cli, package, out, trace)
        write_json(out / "public-result.json", result)
        print(json.dumps(result, ensure_ascii=True))
    finally:
        if args.private_trace:
            write_json(out / "private-cli-trace.json", trace)


if __name__ == "__main__":
    main()
