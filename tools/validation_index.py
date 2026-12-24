# SPDX-License-Identifier: Apache-2.0
"""Publish the verified source-only validation index alongside the installer catalog."""
import hashlib
from html import escape
import json


TAG = "preview-20261224.3"
COMMIT = "b89cd0bd62775e02b7ea02227027a44322542029"
ZIP_SHA256 = "284da535cd1b24ee1c9c4a26714f061a9a1a83f386c355e8f2ca3cab02e3bcf6"
INDEX_SHA256 = "42721a480be49d50ecada259aa3736183d40e026cf2c9443ac41ecd8edc5a230"
FILENAME = "validation-checks.json"


def source_examples():
    """Commands run from adp-source. Dependencies and caller-supplied files are explicit."""
    python = ["python", "-I", "-S", "-B"]
    cli = python + ["tools/source_cli.py"]
    quilt = cli + ["quilting"]
    lighting = cli + ["lighting", "--store", "rig.sqlite"]
    subs = cli + ["subtitles", "--state", "source-numbers.db"]
    cues = "packages/subtitles/examples/source-numbers/"
    return {
        ("publishing", "matches_reference"): {
            "runtime": "Python 3.12",
            "argv": python + ["packages/publishing/examples/check-csv-literals.py", "intermediate.csv",
                              "--reference", "original.csv"],
            "input_files": {
                "intermediate.csv": "Received UTF-8 CSV with the id,name,price,spec header.",
                "original.csv": "A trusted independent copy before the handoff, with the same header.",
            },
            "inspect": ["/ok", "/decision", "/issues", "/differences"],
            "limit": "Only exit 0 and matches_reference confirm the parsed values by exact ID. "
                     "On exit 1, inspect the decision and stop. Quoting style and order may differ. "
                     "Do not infer a missing leading zero without a reference.",
        },
        ("packaging", "BARCODE_MISMATCH"): {
            "runtime": "Python 3.12",
            "dependencies": ["Install packages/packaging from this archive in a fresh environment. "
                             "The Alpha 10 wheel predates the 600 dpi recheck."],
            "argv": ["python", "-B", "packages/packaging/examples/consumer/check_barcode_value.py",
                     "--out", "label-ean-trial"],
            "expected_by_pointer": {
                "/cases/approved/status": "pass", "/cases/wrong_value/status": "fail",
                "/cases/wrong_value/issues/0/code": "BARCODE_MISMATCH",
                "/cases/unreadable/status": "unknown", "/cases/unreadable/issues/0/code": "BARCODE_UNREADABLE",
                "/inputs_and_confirmed_pdf_preserved": True,
            },
            "limit": "Use a new directory. For a lower-resolution pass, also inspect the 600 dpi "
                     "recheck. Stop on ambiguity or conflicting values. A single decode cannot "
                     "prove that the PDF contains only one symbol or grade a printed label.",
        },
        ("stained-glass", "fits"): {
            "runtime": "Python 3.12",
            "dependencies": ["agent-domain-stained-glass 0.1.0a6"],
            "argv": ["python", "-B", "packages/stained-glass/examples/compare-stock-clearance.py",
                     "glass-stock-example"],
            "expected_by_pointer": {
                "/projected_area/valid": True, "/amber_48x35/1/fits": True,
                "/amber_56x30/2/fits": False, "/amber_56x30/2/axis_shortfall_mm": [0, 2],
                "/head_unchanged": True, "/export_retry_identical": True,
            },
            "limit": "Use a fresh project directory. Compare the two sheets at a 1 mm edge inset. "
                     "This example tests fixed positions on rectangular sheets. It does not optimize cuts.",
        },
        ("quilting", "shortfall"): {
            "runtime": "Python 3.12",
            "dependencies": ["Install the quilting package from packages/quilting in this checkout."],
            "argv": ["python", "-B", "packages/quilting/examples/check-symmetric-width.py",
                     "packages/quilting/examples/valid-original.json", "small", "384"],
            "expected_by_pointer": {
                "/status": "within_cap", "/minimum_finished_width": 384,
                "/shortfall": 0, "/minimum_wider_grid/columns": 6,
            },
            "limit": "The maximum width is in eighths of an inch. Changing 384 to 383 returns "
                     "exit 1 and shortfall 1. Keep the panel fixed. No resize is saved.",
        },
        ("publishing", "plan-table-edits"): {
            "runtime": "Python 3.12",
            "argv": python + ["packages/publishing/examples/check-approved-prices.py",
                              "--plan", "price-plan.json", "--approval", "approved-prices.json",
                              "--head", "head.json"],
            "input_files": {
                "price-plan.json": "Saved plan-table-edits response from the trusted workspace.",
                "approved-prices.json": "Independent approval with base_revision_id and ordered prices.",
                "head.json": "Fresh bare inspect response from the same workspace.",
            },
            "inspect": ["/decision", "/reference", "/edits", "/error/code"],
            "limit": "Require exit 0, ok=true and ready_to_stage. Keep price and ID strings unchanged. "
                     "Stop on missing or stale approval. This helper cannot approve or apply an edit.",
        },
        ("quilting", "compare-fabric-widths"): {
            "capability_argv": quilt + ["capabilities"],
            "requires_pointer": "/commands/compare-fabric-widths",
            "argv": quilt + ["compare-fabric-widths", "packages/quilting/examples/valid-original.json",
                             "small", "blocks", "408", "407"],
            "expected_by_pointer": {
                "/scenarios/0/width_ticks": 408, "/scenarios/0/feasible": True,
                "/scenarios/0/consumed_ticks": 104, "/scenarios/0/purchase_ticks": 108,
                "/scenarios/1/width_ticks": 407, "/scenarios/1/feasible": True,
                "/scenarios/1/consumed_ticks": 156, "/scenarios/1/purchase_ticks": 180,
            },
            "limit": "Enter usable widths in eighths of an inch, excluding selvages. "
                     "Only read lengths for scenarios where feasible is true.",
        },
        ("subtitles", "cue_id"): {
            "steps": [
                {"id": "plan", "argv": subs + ["propose", "--request-id", "plan-1",
                 "--video-version", "demo-v1", "--ko", cues + "ko.srt", "--en", cues + "en.srt",
                 "--cuts", cues + "cuts.json"]},
                {"id": "review", "argv": subs + ["review", "--candidate", "{plan.result.candidate_id}"]},
            ],
            "bindings": "Use a new source-numbers.db. Read the candidate ID from /result/candidate_id "
                        "of the successful proposal. Review before deciding any boundary.",
            "expected_by_pointer": {
                "/result/pending": ["ko:7", "en:105"],
                "/result/rows/0/cue_id": "ko:42", "/result/rows/3/cue_id": "en:42",
            },
            "limit": "This example ends at review. Keep each source number with its language. "
                     "Resolve pending cues explicitly before validation and export.",
        },
        ("weaving", "compare-edits"): {
            "argv": cli + ["weaving", "compare-edits", "--original",
                           "packages/weaving/examples/repeat-boundary.wif",
                           "--exported", "weaving-check/selected.wif", "--allowed-edits",
                           json.dumps([{"section": "THREADING", "index": 3, "value": 1},
                                       {"section": "TREADLING", "index": 2, "value": 4}],
                                      separators=(",", ":"))],
            "input_files": {
                "weaving-check/selected.wif": "Native export from the guide's approved two edits.",
            },
            "inspect": ["/result/original_sha256", "/result/exported_sha256", "/result/matches"],
            "limit": "Supply the independent approval and successful export receipt. "
                     "Match both digests to those records. The two edits here apply only to the sample.",
        },
        ("garment", "diagnose-scale"): {
            "runtime": "Node.js 22+",
            "dependencies": ["Use packages/garment/pnpm-lock.yaml. The setup guide uses Node.js 22.13+ "
                             "and pnpm 11.25.0 with registry access or a populated cache."],
            "argv": ["node", "packages/garment/bin/adp-garment.mjs", "diagnose-scale",
                     "--svg", "scale-mixed.svg", "--state", "scale-mm-state.json"],
            "input_files": {
                "scale-mixed.svg": "Mixed-unit copy of the exported Sandy SVG from the guide.",
                "scale-mm-state.json": "Saved state for the original export.",
            },
            "expected_by_pointer": {
                "/result/status": "indeterminate", "/result/reason": "missing_mm_viewport",
                "/result/measured_mm": None, "/result/reference/matches_export": False,
            },
            "limit": "Use matching state and SVG paths. Stop if the viewport cannot be measured. "
                     "The diagnostic does not evaluate available fabric width.",
        },
        ("packaging", "validate"): {
            "runtime": "Python 3.12",
            "dependencies": ["agent-domain-packaging 0.1.0a5 with its pinned dependencies"],
            "argv": ["python", "-B", "packages/packaging/examples/consumer/check_missing_glyph.py",
                     "--out", "label-glyph-trial"],
            "expected_by_pointer": {
                "/complete/status": "pass", "/pdf_only_omission/status": "fail",
                "/pdf_only_omission/issues/0/code": "COPY_MISMATCH",
                "/candidate_commit_rejected": "VALIDATION_FAILED", "/confirmed_artifact_preserved": True,
            },
            "limit": "Use an unused output path. The intentionally missing glyph invalidates the copy "
                     "even though the remaining glyphs meet the minimum size.",
        },
        ("stained-glass", "nominal_range_mm"): {
            "runtime": "Python 3.12",
            "dependencies": ["agent-domain-stained-glass 0.1.0a6 with seam-range support"],
            "argv": ["python", "-B", "packages/stained-glass/examples/compare-seam-options.py",
                     "glass-options-example"],
            "expected_by_pointer": {
                "/fixed_position/valid": False, "/fixed_position_all_blue/valid": False,
                "/keeping_materials/x_mm": 62, "/keeping_materials/valid": True,
                "/head_unchanged": True, "/committed": False,
            },
            "limit": "Use an unused project store. Stop if the nominal interval or tested suggestion "
                     "is null. Comparing alternatives leaves the original revision unchanged.",
        },
        ("quilting", "check-trim --exact"): {
            "capability_argv": quilt + ["capabilities"],
            "requires_pointer": "/commands/check-trim/exact_option",
            "argv": quilt + ["check-trim", "--exact", "packages/quilting/examples/trim-exact.json"],
            "inspect_each_block": ["shortfall", "excess", "exact_match"],
            "expected_exact_match": [True, False, False, False],
            "limit": "Use the intended orientation. No automatic rotation or cutting approval.",
        },
        ("lighting", "explain-overlaps"): {
            "prepare_argv": python + ["packages/lighting/examples/make_overlap_explanation_fixture.py",
                                       "overlap-input"],
            "steps": [
                {"id": "design", "argv": lighting + ["import-mvr", "--with-gdtf",
                 "--file", "overlap-input/design.mvr", "--operation-id", "design"]},
                {"id": "patch", "argv": lighting + ["import-patch",
                 "--file", "overlap-input/field.csv", "--operation-id", "patch"]},
                {"id": "plan", "argv": lighting + ["propose", "--design", "{design.revision}",
                 "--patch", "{patch.revision}", "--operation-id", "plan"]},
                {"id": "check", "argv": lighting + ["validate", "--candidate", "{plan.candidate}",
                 "--operation-id", "check"]},
                {"id": "explain", "argv": lighting + ["explain-overlaps", "--validation",
                 "{check.validation}"]},
            ],
            "bindings": (
                "Start with unused overlap-input and rig.sqlite paths. Replace each {step.field} "
                "argument with the named output from that step. Stop on an error or missing field. "
                "The sample has all UUIDs. Resolve incomplete fixture matches before explanation."
            ),
            "expected": {
                "valid": False, "declared_slots": [3, 4], "gdtf_added_slots": [5, 8],
                "unverified_reason": "unknown_gdtf_mode",
            },
            "limit": "The example intentionally fails validation. Never commit this patch.",
        },
    }


def build(source, repository):
    if hashlib.sha256(source).hexdigest() != INDEX_SHA256:
        raise ValueError("Recheck the index against its published ZIP before changing the source pin")
    rows = json.loads(source)["checks"]
    examples = source_examples()
    for row in rows:
        example = examples.pop((row["domain"], row["look_for"]), None)
        if not example:
            raise ValueError(f"Missing execution details for {row['look_for']}")
        row["source_example"] = {
            "runtime": "Python 3.11+",
            "dependencies": [],
            "input_files": {},
            **example,
        }
        row["guide_url"] = f"{repository}/blob/{COMMIT}/{row['guide']}"
        if "example" in row:
            row["example_url"] = f"{repository}/blob/{COMMIT}/{row['example']}"
    if examples:
        raise ValueError("Missing source workflow in validation index")
    return {
        "schema_version": 1,
        "source_only": True,
        "release_url": f"{repository}/releases/tag/{TAG}",
        "commit": COMMIT,
        "tag": TAG,
        "archive_url": f"{repository}/releases/download/{TAG}/adp-{TAG}-source.zip",
        "archive_sha256": ZIP_SHA256,
        "index_path": f"docs/{FILENAME}",
        "index_sha256": INDEX_SHA256,
        "source_directory": "adp-source",
        "execution": {
            "cwd": "adp-source",
            "preflight": "Check runtime, dependencies and input_files before running. "
                         "An empty input_files object means no additional files are needed.",
            "order": "Run capability_argv when present and check requires_pointer. "
                     "Then run prepare_argv if present, followed by argv or the ordered steps.",
            "arguments": "Pass argv directly without a shell. Replace each {step.field.path} "
                         "with the value at that path in the earlier step's JSON response. "
                         "Stop on an unresolved argument, nonzero exit or ok=false.",
            "results": "expected_by_pointer uses JSON Pointers into the last command's output "
                       "for the documented sample. A completed command may report an invalid result.",
        },
        "usage": (
            "Verify the ZIP and extract it into a fresh directory. Resolve guide and example paths "
            "from adp-source. Follow each package guide for dependencies and preparation. "
            "Check installed capabilities separately before using a packaged release."
        ),
        "checks": rows,
    }


def links(domain, checks):
    items = [
        f'<li><a href="{escape(row["guide_url"])}">{escape(row["task"])}</a></li>'
        for row in checks["checks"] if row["domain"] == domain
    ]
    if not items:
        return ""
    return (
        '<aside><h2>Validation checks in source</h2><ul>' + "".join(items)
        + f'</ul><p><a href="../../{FILENAME}">Requirements, commands and expected results (JSON)</a>'
        + f' · <a href="{escape(checks["release_url"])}">{TAG}</a></p></aside>'
    )
