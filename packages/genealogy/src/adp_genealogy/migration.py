"""GEDCOM snapshots, evidence-based repair plans, and detached export checks."""

import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .gedcom import Gedcom
from .paths import (
    absolute, check, encode_path, file_path, inventory, overlap, portable_key, stable_file,
)
from .store import canonical, identity, sha256

TREE_NAME = "tree.ged"
PROFILE = "gedcom7-local-media-v1"
HEX = re.compile(r"[0-9a-f]{64}")


def digest_json(value):
    return sha256(canonical(value).encode("ascii"))


def snapshot(ged, media_root):
    source = check(ged)
    raw = source.read_bytes()
    tree = Gedcom(raw)
    files, skipped = inventory(media_root)
    if sha256(raw) != stable_file(source):
        raise ValueError("GEDCOM changed while reading its media")
    return raw, tree, files, skipped


def describe(tree, files):
    rows = []
    for slot, line in tree.slots.items():
        kind, path = file_path(line.value)
        observed = files.get(path)
        reason = kind
        if kind == "local":
            reason = "present" if observed else "missing_or_excluded"
        rows.append({
            "id": slot,
            "line": line.number,
            "payload": line.value,
            "path": path,
            "kind": kind,
            "status": reason,
            "sha256": observed,
            "attachments": tree.attachments(slot),
        })
    return rows


def inspect(ged, media_root):
    raw, tree, files, skipped = snapshot(ged, media_root)
    rows = describe(tree, files)
    return {
        "version": tree.version,
        "source_sha256": sha256(raw),
        "files": rows,
        "counts": dict(Counter(row["status"] for row in rows)),
        "void_links": tree.void_links,
        "dangling_links": tree.dangling_links,
        "excluded_entries": skipped,
    }


def baseline(ged, media_root):
    raw, tree, files, _ = snapshot(ged, media_root)
    rows = describe(tree, files)
    payload = {
        "profile": PROFILE,
        "source_sha256": sha256(raw),
        "structure_sha256": digest_json(tree.skeleton()),
        "references": {
            row["id"]: {key: row[key] for key in ("payload", "sha256", "attachments")}
            for row in rows
        },
    }
    return {"id": identity("baseline", payload), **payload}


def read_baseline(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid baseline document")
    data = data.get("baseline", data)
    if not isinstance(data, dict):
        raise ValueError("Invalid baseline document")
    payload = {key: value for key, value in data.items() if key != "id"}
    if set(payload) != {"profile", "source_sha256", "structure_sha256", "references"}:
        raise ValueError("Invalid baseline fields")
    if (
        payload["profile"] != PROFILE
        or any(not isinstance(payload[key], str) or not HEX.fullmatch(payload[key])
               for key in ("source_sha256", "structure_sha256"))
        or data.get("id") != identity("baseline", payload)
    ):
        raise ValueError("Invalid baseline profile or digest")
    refs = payload["references"]
    if not isinstance(refs, dict):
        raise ValueError("Invalid baseline references")
    for slot, row in refs.items():
        if not isinstance(row, dict) or set(row) != {"payload", "sha256", "attachments"}:
            raise ValueError(f"Invalid baseline fields for {slot}")
        if not isinstance(row["payload"], str) or not isinstance(row["attachments"], list):
            raise ValueError(f"Invalid baseline payload or attachment evidence for {slot}")
        digest = row["sha256"]
        if digest is not None and (
            not isinstance(digest, str) or not HEX.fullmatch(digest)
            or file_path(row["payload"])[0] != "local"
        ):
            raise ValueError(f"Invalid baseline digest for {slot}")
    return data


def load_baseline(data, tree):
    data = read_baseline(data)
    if data["structure_sha256"] != digest_json(tree.skeleton()):
        raise ValueError("Baseline does not match the non-media structure and record IDs")
    refs = data["references"]
    if refs.keys() != tree.slots.keys():
        raise ValueError("Baseline does not cover the same media slots")
    for slot, row in refs.items():
        if row["attachments"] != tree.attachments(slot):
            raise ValueError(f"Invalid baseline payload or attachment evidence for {slot}")
    return data


def receipt_path_status(path, expected, observed, excluded):
    if path is None:
        return "unsupported_path"
    if any(path == entry or path.startswith(entry + "/") for entry in excluded):
        return "excluded"
    if expected is None:
        return "no_baseline_digest"
    if observed is None:
        return "missing"
    return "matches" if observed == expected else "different_bytes"


def preflight(ged, media_root, baseline_file):
    """Compare a received standalone tree and media folder with pre-move evidence."""
    baseline_file = check(baseline_file)
    evidence = read_baseline(json.loads(baseline_file.read_text(encoding="utf-8-sig")))
    raw, tree, files, excluded = snapshot(ged, media_root)
    root = absolute(media_root)
    control_files = {
        portable_key(path.relative_to(root).as_posix())
        for path in (absolute(ged), baseline_file) if path.is_relative_to(root)
    }
    files = {path: digest for path, digest in files.items() if portable_key(path) not in control_files}
    by_digest = defaultdict(list)
    for path, digest in files.items():
        by_digest[digest].append(path)

    refs = evidence["references"]
    same_structure = (
        evidence["structure_sha256"] == digest_json(tree.skeleton())
        and refs.keys() == tree.slots.keys()
        and all(row["attachments"] == tree.attachments(slot) for slot, row in refs.items())
    )
    received = {row["id"]: row for row in describe(tree, files)} if same_structure else {}
    rows = []
    for slot, ref in sorted(refs.items()):
        _, path = file_path(ref["payload"])
        expected = ref["sha256"]
        observed = files.get(path)
        path_status = receipt_path_status(path, expected, observed, excluded)
        matches = sorted(by_digest.get(expected, []))
        if expected is None:
            content_status = "unverifiable"
        elif observed == expected:
            content_status = "at_expected_path"
        elif len(matches) > 1:
            content_status = "multiple_elsewhere"
        elif matches:
            content_status = "elsewhere"
        else:
            content_status = "not_found"
        reference = received.get(slot)
        if reference is not None:
            received_path = reference["path"]
            reference = {
                "payload": reference["payload"], "path": received_path, "sha256": reference["sha256"],
                "matches_baseline_path": path is not None and path == received_path,
                "status": receipt_path_status(received_path, expected, reference["sha256"], excluded),
            }
        rows.append({
            "id": slot, "attachments": ref["attachments"],
            "expected_payload": ref["payload"], "expected_path": path, "expected_sha256": expected,
            "expected_path_sha256": observed, "expected_path_status": path_status,
            "content_status": content_status, "matching_paths": matches,
            "received_reference": reference,
        })
    valid = same_structure and not tree.dangling_links and all(
        row["expected_path_status"] == "matches"
        and row["received_reference"]["matches_baseline_path"]
        for row in rows
    )
    return {
        "baseline": evidence["id"], "source_sha256": sha256(raw), "valid": valid,
        "attachment_check": "matches_baseline" if same_structure else "structure_mismatch",
        "inventory": {"file_count": len(files), "empty": not files, "excluded_entries": excluded},
        "counts": {
            "expected_path": dict(Counter(row["expected_path_status"] for row in rows)),
            "content": dict(Counter(row["content_status"] for row in rows)),
        },
        "files": rows, "dangling_links": tree.dangling_links,
    }


def import_source(store, ged, media_root):
    ged, media_root = absolute(ged), absolute(media_root)
    raw, tree, files, skipped = snapshot(ged, media_root)
    paths = {"ged": str(ged), "media_root": str(media_root)}
    object_ref = store.put("object", paths)
    data = {
        **paths,
        "object": object_ref,
        "source_sha256": sha256(raw),
        "structure_sha256": digest_json(tree.skeleton()),
        "inventory_sha256": digest_json([files, skipped]),
    }
    revision = store.put("source", data)
    store.set_head(object_ref, revision)
    return {
        "object": object_ref, "revision": revision,
        "source_sha256": data["source_sha256"],
        "inventory_sha256": data["inventory_sha256"],
        "files": describe(tree, files),
        "dangling_links": tree.dangling_links,
        "void_links": tree.void_links,
        "excluded_entries": skipped,
    }


def live_source(store, revision, require_head=True):
    source = store.get(revision, "source")
    if require_head:
        store.require_head(source["object"], revision)
    raw, tree, files, skipped = snapshot(source["ged"], source["media_root"])
    if source["source_sha256"] != sha256(raw) or source["inventory_sha256"] != digest_json([files, skipped]):
        raise ValueError("Stale source revision: GEDCOM or media inventory changed")
    return source, raw, tree, files


def propose(store, revision, evidence, selected):
    source, _, tree, files = live_source(store, revision)
    evidence = load_baseline(evidence, tree)
    by_digest = defaultdict(list)
    for path, digest in files.items():
        by_digest[digest].append(path)
    selected = set(selected) if selected is not None else None
    applicable = set()
    plan = []
    for row in describe(tree, files):
        slot = row["id"]
        reference = evidence["references"][slot]
        expected = reference["sha256"]
        _, previous_path = file_path(reference["payload"])
        choices = by_digest.get(expected, [])
        replacement = previous_path if previous_path in choices else (choices[0] if len(choices) == 1 else None)
        after = row["payload"]
        chosen = None
        if expected is None:
            resolution = "remote_unchecked" if row["kind"] == "remote" else "no_baseline_digest"
        elif expected == row["sha256"]:
            resolution, chosen = "preserved", row["path"]
        elif replacement:
            applicable.add(slot)
            if selected is None or slot in selected:
                resolution, chosen = "repair", replacement
                after = encode_path(chosen)
            else:
                resolution = "repair_not_selected"
        else:
            resolution = "ambiguous_digest_match" if choices else "baseline_file_missing"
        plan.append({
            **row,
            "baseline_payload": reference["payload"],
            "expected_sha256": expected,
            "resolution": resolution,
            "matching_paths": sorted(choices),
            "output_payload": after,
            "copy_path": chosen,
        })
    if selected is not None and selected - applicable:
        raise ValueError(f"Requested slots do not have repairs: {', '.join(sorted(selected - applicable))}")
    data = {
        "object": source["object"], "base_revision": revision,
        "baseline": evidence["id"], "plan": plan,
        "dangling_links": tree.dangling_links, "void_links": tree.void_links,
    }
    candidate = store.put("candidate", data)
    return {"candidate": candidate, **data, "counts": dict(Counter(row["resolution"] for row in plan))}


def build_candidate(candidate, source, tree, files):
    plan = candidate["plan"]
    replacements = {row["id"]: row["output_payload"] for row in plan if row["resolution"] == "repair"}
    manifest = {}
    errors = []
    if candidate["dangling_links"]:
        errors.append({"reason": "dangling_multimedia_pointer", "links": candidate["dangling_links"]})
    for row in plan:
        path = row["copy_path"]
        if path is None:
            if row["kind"] == "unsafe_or_unsupported_local":
                errors.append({"id": row["id"], "reason": "unsafe_local_path_unresolved"})
        elif files.get(path) != row["expected_sha256"]:
            errors.append({"id": row["id"], "reason": "media_digest_changed"})
        else:
            manifest[path] = row["expected_sha256"]
    output_paths = {portable_key(path) for path in manifest}
    for row in plan:
        path = row["path"]
        if path and row["copy_path"] is None:
            if portable_key(path) in output_paths or portable_key(path) == portable_key(TREE_NAME):
                errors.append({"id": row["id"], "reason": "unresolved_path_would_resolve_in_bundle"})
    for path in output_paths:
        if path.split("/", 1)[0] == portable_key(TREE_NAME):
            errors.append({"path": path, "reason": "media_path_conflicts_with_gedcom_output"})
    raw = tree.render(replacements)
    reread = Gedcom(raw)
    if (
        digest_json(reread.skeleton()) != source["structure_sha256"]
        or [line.value for line in reread.slots.values()] != [row["output_payload"] for row in plan]
    ):
        errors.append({"reason": "candidate_changed_non_target_content"})
    return raw, manifest, errors


def validate(store, candidate_ref):
    candidate = store.get(candidate_ref, "candidate")
    source, _, tree, files = live_source(store, candidate["base_revision"])
    raw, manifest, errors = build_candidate(candidate, source, tree, files)
    data = {
        "candidate": candidate_ref, "base_revision": source["ref"],
        "source_sha256": source["source_sha256"], "gedcom_sha256": sha256(raw),
        "media": manifest, "valid": not errors, "errors": errors,
    }
    return {"validation": store.put("validation", data), **data}


def commit(store, candidate_ref, validation_ref):
    candidate = store.get(candidate_ref, "candidate")
    validation = store.get(validation_ref, "validation")
    if validation["candidate"] != candidate_ref or not validation["valid"]:
        raise ValueError("Commit requires a passing validation for the exact candidate")
    live_source(store, candidate["base_revision"])
    data = {
        "object": candidate["object"], "base_revision": candidate["base_revision"],
        "candidate": candidate_ref, "validation": validation_ref,
    }
    return {"revision": store.put("commit", data), **data}


def check_bundle(folder, expected):
    root = check(folder, directory=True)
    actual, skipped = inventory(root)
    errors = [{"path": path, "reason": "unsafe_or_excluded_entry"} for path in skipped]
    target = {TREE_NAME: expected["gedcom_sha256"], **expected["media"]}
    for path in sorted(actual.keys() | target.keys()):
        if actual.get(path) != target.get(path):
            errors.append({
                "path": path, "reason": "file_digest_mismatch",
                "expected": target.get(path), "observed": actual.get(path),
            })
    refs = []
    try:
        raw = check(root / TREE_NAME).read_bytes()
        tree = Gedcom(raw)
    except (OSError, ValueError) as error:
        errors.append({"reason": "cannot_read_exported_gedcom", "detail": str(error)})
    else:
        if sha256(raw) != expected["gedcom_sha256"]:
            errors.append({"reason": "reread_gedcom_digest_mismatch"})
        if digest_json(tree.skeleton()) != expected["structure_sha256"]:
            errors.append({"reason": "non_target_structure_changed"})
        observations = {row["id"]: row for row in describe(tree, actual)}
        if observations.keys() != expected["references"].keys():
            errors.append({"reason": "media_slots_changed"})
        for slot, spec in expected["references"].items():
            observed = observations.get(slot)
            if observed is None:
                continue
            if observed["path"] and observed["sha256"] is None:
                # Windows can resolve paths under aliases absent from the directory listing.
                try:
                    local = check(root / observed["path"])
                except (FileNotFoundError, ValueError):
                    pass
                else:
                    observed["sha256"] = stable_file(local)
            result = {
                "id": slot, "resolution": spec["resolution"], "payload": observed["payload"],
                "expected_sha256": spec["sha256"], "observed_sha256": observed["sha256"],
                "attachments": observed["attachments"],
            }
            refs.append(result)
            if (
                observed["payload"] != spec["payload"] or observed["sha256"] != spec["sha256"]
                or observed["attachments"] != spec["attachments"]
            ):
                errors.append({"id": slot, "reason": "media_association_mismatch"})
    return {
        "valid": not errors, "errors": errors, "references": refs,
        "file_count": len(actual), "media_count": len(actual) - (TREE_NAME in actual),
    }


def export(store, revision, output):
    committed = store.get(revision, "commit")
    candidate = store.get(committed["candidate"], "candidate")
    validation = store.get(committed["validation"], "validation")
    source, _, tree, files = live_source(store, committed["base_revision"], require_head=False)
    raw, manifest, errors = build_candidate(candidate, source, tree, files)
    if errors or validation["gedcom_sha256"] != sha256(raw) or validation["media"] != manifest:
        raise ValueError("Validated export evidence changed")
    output = absolute(output)
    if any(overlap(output, path) for path in (source["media_root"], source["ged"], store.path)):
        raise ValueError("Export directory must be separate from source inputs and state store")
    check(output, directory=True, missing=True)
    evidence = {
        "revision": revision, "output": str(output), "candidate": committed["candidate"],
        "validation": committed["validation"], "base_revision": committed["base_revision"],
        "gedcom_sha256": sha256(raw), "structure_sha256": source["structure_sha256"],
        "media": manifest,
        "references": {
            row["id"]: {
                "payload": row["output_payload"], "resolution": row["resolution"],
                "sha256": row["expected_sha256"] if row["copy_path"] is not None else None,
                "attachments": row["attachments"],
            }
            for row in candidate["plan"]
        },
    }
    if not output.exists():
        with TemporaryDirectory(prefix=".adp-genealogy-", dir=output.parent) as staging:
            staged = Path(staging) / "bundle"
            staged.mkdir()
            with (staged / TREE_NAME).open("xb") as target:
                target.write(raw)
                target.flush()
                os.fsync(target.fileno())
            root = Path(source["media_root"])
            for path, digest in manifest.items():
                destination = staged / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                if stable_file(root / path, copy_to=destination) != digest:
                    raise ValueError(f"Media changed during export: {path}")
            report = check_bundle(staged, evidence)
            if not report["valid"]:
                raise ValueError(f"Staged artifact failed independent reread: {report['errors']}")
            if output.exists():
                raise ValueError("Export destination appeared during staging")
            staged.rename(output)
    report = check_bundle(output, evidence)
    if not report["valid"]:
        raise ValueError(f"Destination failed independent reread: {report['errors']}")
    return {"artifact": store.put("artifact", evidence), **evidence, "verified": True}


def verify(store, artifact, folder):
    evidence = store.get(artifact, "artifact")
    root = absolute(folder or evidence["output"])
    return {"artifact": artifact, "output": str(root), **check_bundle(root, evidence)}
