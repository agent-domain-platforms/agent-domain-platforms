#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Produce a local, fixed-vocabulary note for one CLI response. No uploads."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys


# Keep this one file portable. Each rule narrows a single versioned operation.
# Never use the input to select a schema or compose output strings.
RULES = {
    "publishing": {
        "version": "0.1.0a5",
        "operation": "validate",
        "summary": "The exact four-column A4 table candidate passed layout validation with a checked PDF artifact and a row-to-page map.",
        "fields": {
            "/ok": True,
            "/passed": True,
            "/profile": "catalog-table-a4@1",
            "/validation_policy": "catalog-table-ink@1",
            "/diagnostics": []
        },
        "types": {
            "/candidate_id": "id:cand-",
            "/candidate_sha256": "sha256",
            "/validation_id": "id:val-",
            "/artifact_id": "id:pdf-",
            "/metrics/pdf_sha256": "sha256",
            "/pagination/page_count": "positive_integer",
            "/pagination/row_pages": "nonempty_object"
        }
    },
    "weaving": {
        "version": "0.1.0a5",
        "operation": "verify",
        "summary": "The WIF snapshot passed its configured digital float limit.",
        "fields": {
            "/ok": True,
            "/result/kind": "verification",
            "/result/data/passed": True,
            "/result/data/violations": []
        },
        "types": {
            "/operation_id": "nonempty_string",
            "/replayed": "boolean",
            "/result/artifact_id": "id:artifact_",
            "/result/ref": "nonempty_string",
            "/result/sha256": "sha256",
            "/result/data/policy/max_float": "positive_integer",
            "/result/data/runs": "nonempty_list"
        }
    },
    "garment": {
        "version": "0.1.0-alpha.4",
        "operation": "export",
        "summary": "The CLI reported an export of a committed Sandy revision with checksums for the pattern JSON and SVG.",
        "fields": {
            "/ok": True,
            "/command": "export",
            "/result/settings/profile": "sandy-straight-v1",
            "/result/ruleset": "sandy-straight-geometry-v1",
            "/result/engine_version": "4.10.2"
        },
        "types": {
            "/result/revision_id": "id:revision_",
            "/result/artifact_id": "id:artifact_",
            "/result/validation_id": "id:validation_",
            "/result/candidate_hash": "sha256",
            "/result/files/pattern.json": "sha256",
            "/result/files/pattern.svg": "sha256"
        }
    },
    "packaging": {
        "version": "0.1.0a4",
        "operation": "validate",
        "summary": "The exported label PDF passed validation, including the required EAN-13 quiet-zone check.",
        "fields": {
            "/ok": True,
            "/result/status": "pass",
            "/result/validator": "basic-label-v1@0.1.0a4+quiet-zone.1",
            "/result/pdf/observations/barcode_quiet_zone/status": "pass",
            "/result/issues": [],
            "/result/pdf/status": "pass",
            "/result/svg/status": "pass",
            "/result/pdf/issues": [],
            "/result/svg/issues": []
        },
        "types": {
            "/result/pdf/observations/barcode_decoding/decoded": "nonempty_list",
            "/result/revision": "id:rev_",
            "/result/artifact": "id:pdf_",
            "/result/validation": "id:check_",
            "/result/artifact_sha256": "sha256",
            "/result/spec_sha256": "sha256"
        }
    },
    "stained-glass": {
        "version": "0.1.0a5",
        "operation": "validate",
        "summary": "A two-piece candidate passed geometry validation and the supplied material-area checks.",
        "fields": {
            "/ok": True,
            "/result/valid": True,
            "/result/profile": "two-rectilinear-pieces-mm-v1",
            "/result/violations": []
        },
        "types": {
            "/result/candidate": "id:cand_",
            "/result/validation": "id:val_",
            "/result/model_hash": "sha256",
            "/result/material_max_mm2": "nonempty_object"
        }
    },
    "quilting": {
        "version": "0.1.0a2",
        "operation": "verify-export",
        "summary": "The exported quilt kit passed internal checks for its cutting and purchase tables.",
        "fields": {
            "/valid": True
        },
        "types": {
            "/artifact": "id:artifact_",
            "/revision": "id:revision_"
        }
    },
    "subtitles": {
        "version": "0.1.0a3",
        "operation": "verify",
        "summary": "The subtitle ZIP matched the recorded artifact checksum and committed revision.",
        "fields": {
            "/ok": True,
            "/result/verified": True,
            "/result/format": "zip",
            "/result/members": [
                "ko.srt",
                "en.srt",
                "review.json"
            ]
        },
        "types": {
            "/result/artifact_id": "id:artifact-",
            "/result/revision_id": "id:revision-",
            "/result/sha256": "sha256"
        }
    },
    "lighting": {
        "version": "0.1.0a2",
        "operation": "verify-csv",
        "summary": "The handoff CSV rows matched the selected committed revision.",
        "fields": {
            "/ok": True,
            "/version": "0.1.0a2",
            "/schema_version": 1
        },
        "types": {
            "/revision": "id:revision:",
            "/rows": "positive_integer",
            "/sha256": "sha256"
        }
    },
}

LIMIT = 1024 * 1024
ORIGINS = ("unknown", "agent-search", "suggested", "human-search", "community", "existing")
INPUTS = ("unknown", "own", "synthetic")
CHANNELS = ("unknown", "github-repo", "github-skill", "reddit", "specialist-forum",
            "agent-directory", "agent-community", "project-site", "other")
BLOCKERS = ("discovery", "unsupported-input", "install", "start", "validation", "export")
ISSUE = "https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml"


def reject(*_):
    raise ValueError("Not a supported response")


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        reject()
    return fields


def finite(value):
    n = float(value)
    if not math.isfinite(n):
        reject()
    return n


def read_response(source):
    if source == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        path = Path(source)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
            reject()
        with path.open("rb") as handle:
            raw = handle.read(LIMIT + 1)
    if len(raw) > LIMIT:
        reject()
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields,
                      parse_constant=reject, parse_float=finite)


def field(doc, pointer):
    # The fixed schema uses only simple, unescaped object keys.
    for key in pointer[1:].split("/"):
        if type(doc) is not dict or key not in doc:
            reject()
        doc = doc[key]
    return doc


def matches(value, kind):
    if kind == "nonempty_string":
        return isinstance(value, str) and bool(value.strip())
    if kind == "nonempty_object":
        return isinstance(value, dict) and bool(value)
    if kind == "nonempty_list":
        return isinstance(value, list) and bool(value)
    if kind == "positive_integer":
        return type(value) is int and value > 0
    if kind == "boolean":
        return type(value) is bool
    if kind == "sha256" or kind.startswith("id:"):
        prefix = "" if kind == "sha256" else re.escape(kind[3:])
        return isinstance(value, str) and re.fullmatch(prefix + "[0-9a-f]{64}", value) is not None
    reject()


def check_response(domain, doc):
    rule = RULES[domain]
    if not isinstance(doc, dict):
        reject()
    for part in (doc, doc.get("result", {})):
        if not isinstance(part, dict) or "error" in part or part.get("ok", True) is not True:
            reject()
        if part.get("version", rule["version"]) != rule["version"]:
            reject()
        if part.get("command", rule["operation"]) != rule["operation"]:
            reject()
    for path, expected in rule["fields"].items():
        actual = field(doc, path)
        if type(actual) is not type(expected) or actual != expected:
            reject()
    for path, kind in rule["types"].items():
        if not matches(field(doc, path), kind):
            reject()
    if domain == "publishing":
        if (doc["artifact_id"] != "pdf-" + doc["metrics"]["pdf_sha256"]
                or doc["candidate_id"] != "cand-" + doc["candidate_sha256"]):
            reject()
    if domain == "packaging":
        result = doc["result"]
        codes = result["pdf"]["observations"]["barcode_decoding"]["decoded"]
        if (result.get("pdf_sha256") != result["artifact_sha256"]
                or not any(isinstance(c, dict) and c.get("valid") is True
                           and c.get("format") == "EAN-13" for c in codes)):
            reject()


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '{"status":"invalid_arguments","help":"Use --help"}\n')


def main(argv=None):
    parser = Parser(description=__doc__, prog="workflow_report.py", allow_abbrev=False)
    parser.add_argument("domain", choices=sorted(RULES))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--response", metavar="FILE", help="One JSON response from the listed operation, or - for stdin")
    mode.add_argument("--blocker", choices=BLOCKERS, help="Report a barrier without passing a log or a response")
    mode.add_argument("--describe", action="store_true", help="Show the supported operation and reference version")
    parser.add_argument("--origin", choices=ORIGINS, default="unknown")
    parser.add_argument("--input-kind", choices=INPUTS, default="unknown")
    parser.add_argument("--channel", choices=CHANNELS, default="unknown")
    args = parser.parse_args(argv)
    rule = RULES[args.domain]
    report = {"domain": args.domain, "reference_version": rule["version"]}
    if args.describe:
        report.update(operation=rule["operation"], max_bytes=LIMIT,
                      scope="Use only a trusted CLI response from this operation and version.")
    else:
        if args.blocker:
            step = "blocker/" + args.blocker
            report.update(status="reported_blocker", blocker=args.blocker)
        else:
            try:
                check_response(args.domain, read_response(args.response))
            except (ValueError, OSError, RecursionError, OverflowError):
                print('{"status":"unmatched","help":"Check the response, command and version locally."}',
                      file=sys.stderr)
                return 1
            step = rule["operation"] + " / " + rule["summary"]
            report.update(status="response_match", operation=rule["operation"])
        # This is a self-report. Do not credit an execution or reuse from it.
        report.update(
            origin=args.origin, input_kind=args.input_kind, channel=args.channel, evidence="self_report",
            summary=(f"{args.domain} | reference {rule['version']} | {step} | "
                     f"origin={args.origin} | channel={args.channel} | input={args.input_kind} | self-report"),
            scope="No authentication or file verification. Completion and reuse need separate evidence.",
            sharing="Local only. Review before sharing. Public posting requires explicit user permission.",
            optional_issue_form=ISSUE,
        )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
