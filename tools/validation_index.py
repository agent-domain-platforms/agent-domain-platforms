# SPDX-License-Identifier: Apache-2.0
"""Publish the verified source-only validation index alongside the installer catalog."""
import hashlib
from html import escape
import json


TAG = "preview-20261223.1"
COMMIT = "253a0cd83d523d3c29883bf37ed77fd6234fb797"
ZIP_SHA256 = "e77c33015d54d5fde73a1c0e4c0d2db4ebba30a98cc958016a26333026216814"
INDEX_SHA256 = "4a2cb6ccac7a97691a09c3c0350a82bbebdd74c028b61e2ad3b81ec2c2975eae"
FILENAME = "validation-checks.json"


def source_examples():
    """Argument vectors for the two checks added in this preview."""
    python = ["python", "-I", "-S", "-B"]
    cli = python + ["tools/source_cli.py"]
    quilt = cli + ["quilting"]
    lighting = cli + ["lighting", "--store", "rig.sqlite"]
    return {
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
        if example:
            row["source_example"] = example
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
        + f'</ul><p><a href="../../{FILENAME}">Inputs, decisions and archive digest (JSON)</a>'
        + f' · <a href="{escape(checks["release_url"])}">{TAG}</a></p></aside>'
    )
