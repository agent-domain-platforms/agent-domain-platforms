# SPDX-License-Identifier: Apache-2.0
"""Read ApprovalSpec JSON and compare declarations for two different SKUs."""

import json

from .profile import check_spec
from .state import Rejected, canonical, digest


MAX_APPROVAL_BYTES = 64_000


def unique_object(pairs, *, document="approval specification"):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate {document} key: {key}")
        result[key] = value
    return result


def read_approval(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_APPROVAL_BYTES + 1)
    if len(raw) > MAX_APPROVAL_BYTES:
        raise ValueError(f"{path.name} exceeds the {MAX_APPROVAL_BYTES}-byte input limit")
    try:
        spec = json.loads(raw, object_pairs_hook=unique_object)
        canonical(spec)  # Reject nonfinite numbers before recording a request.
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"Invalid approval specification JSON: {exc}") from exc
    if not isinstance(spec, dict):
        raise ValueError("Approval specification must be a JSON object")
    return raw, spec


def audit_sku_ean13(paths):
    if len(paths) != 2:
        raise Rejected("INVALID_ARGUMENT", "Supply exactly two --spec approval files")

    entries = []
    for index, path in enumerate(paths):
        try:
            raw, spec = read_approval(path)
            check_spec(spec)
            if "sku" not in spec:
                raise ValueError("ApprovalSpec must declare a SKU and its approved copy field")
        except OSError as exc:
            raise Rejected("APPROVAL_READ_ERROR", "Cannot read the approval file", input_index=index) from exc
        except ValueError as exc:
            raise Rejected("UNSUPPORTED_INPUT", str(exc), input_index=index) from exc
        entries.append({"index": index, "sku_id": spec["sku"]["id"],
                        "ean13": spec["barcode"]["expected"], "input_sha256": digest(raw)})

    first, second = entries
    if first["sku_id"] == second["sku_id"]:
        raise Rejected("DISTINCT_SKUS_REQUIRED", "Supply approvals for two different SKU IDs",
                       sku_id=first["sku_id"], input_indexes=[0, 1])
    shared = first["ean13"] == second["ean13"]
    status = "review" if shared else "pass"
    issues = [{"code": "EAN13_SHARED_BY_MULTIPLE_SKUS", "ean13": first["ean13"],
               "input_indexes": [0, 1]}] if shared else []
    return {"status": status, "entries": [{**entry, "status": status} for entry in entries],
            "issues": issues}
