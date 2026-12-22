"""Copy and independently read back an immutable revision's handoff."""

import os
from pathlib import Path
import shutil
import stat

from .files import (
    PhotoError, digest, directory, file_digest, json_bytes, path_stat, regular, source_file,
)


def inventory(root):
    files = {}
    directories = set()
    for entry in root.iterdir():
        name = entry.name
        info = path_stat(entry)
        if info is None:
            raise PhotoError("artifact_mismatch", f"Missing entry: {entry}")
        if stat.S_ISDIR(info.st_mode):
            nested_files, nested_dirs = inventory(entry)
            directories.add(name)
            directories.update(f"{name}/{part}" for part in nested_dirs)
            files.update({f"{name}/{part}": path for part, path in nested_files.items()})
        elif stat.S_ISREG(info.st_mode):
            files[name] = entry
        else:
            raise PhotoError("unsafe_path", f"Unexpected entry: {entry}")
    return files, directories


def manifest(revision, snapshot):
    files = []
    for item in snapshot["delta"]["added"]:
        for kind, source in item["files"].items():
            if kind == "jpeg":
                continue
            name = Path(item["files"]["raw"]).with_suffix(".xmp").name if kind == "xmp" else Path(source).name
            output = f"media/{item['session_id']}/{item['asset_id']}/{name}"
            files.append({
                "session_id": item["session_id"], "asset_id": item["asset_id"], "kind": kind,
                "source": source, "path": output, "sha256": snapshot["media_sha256"][source],
            })
    return {
        "schema_version": 1, "revision": revision,
        "files": sorted(files, key=lambda record: record["path"]),
        "delta": snapshot["delta"],
    }


def expected_tree(plan):
    expected = {record["path"]: record["sha256"] for record in plan["files"]}
    expected["manifest.json"] = digest(json_bytes(plan))
    directories = {
        parent.as_posix() for path in expected for parent in Path(path).parents if parent != Path(".")
    }
    return expected, directories


def verify(folder, plan):
    expected, directories = expected_tree(plan)
    files, actual_dirs = inventory(directory(folder))
    if set(files) != set(expected) or actual_dirs != directories:
        raise PhotoError("artifact_mismatch", "Handoff files or directories differ from the revision")
    for path, expected_hash in expected.items():
        if file_digest(files[path]) != expected_hash:
            raise PhotoError("artifact_mismatch", f"Handoff bytes differ: {path}")
    return {
        "revision": plan["revision"], "folder": str(folder),
        "manifest_sha256": expected["manifest.json"], "verified_files": len(plan["files"]),
    }


def write_file(path, expected_hash, write):
    directory(path.parent, create=True)
    existing = regular(path, optional=True, writable=True)
    if existing is not None:
        if file_digest(existing) == expected_hash:
            return
        existing.unlink()
    with path.open("xb") as stream:
        write(stream)
        stream.flush()
        os.fsync(stream.fileno())
    if file_digest(path) != expected_hash:
        raise PhotoError("source_changed", f"Bytes changed while staging {path.name}")


def copy_media(source, stream):
    with source.open("rb") as original:
        shutil.copyfileobj(original, stream)


def export(workspace, source_root, plan):
    parent = directory(workspace / "deliveries", create=True)
    folder = parent / plan["revision"]
    if path_stat(folder) is not None:
        return verify(folder, plan)

    staging = directory(parent / f".{plan['revision']}.partial", create=True)
    expected, directories = expected_tree(plan)
    files, actual_dirs = inventory(staging)
    if set(files) - set(expected) or actual_dirs - directories:
        raise PhotoError("artifact_mismatch", "Staging contains entries outside the handoff plan")
    for record in plan["files"]:
        source = source_file(source_root, record["source"])
        write_file(staging / record["path"], record["sha256"],
                   lambda stream: copy_media(source, stream))
    write_file(staging / "manifest.json", expected["manifest.json"],
               lambda stream: stream.write(json_bytes(plan)))
    verify(staging, plan)
    staging.rename(folder)
    return verify(folder, plan)
