"""Path checks for local, operator-controlled batch directories."""

import os
import re
import stat
from pathlib import Path

MAX_FILE = 64 * 1024 * 1024


class ArchiveError(ValueError):
    """Unsupported input or invalid workflow state."""


def token(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ArchiveError(f"Invalid identifier: {value!r}")
    if re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", value):
        raise ArchiveError(f"Reserved path identifier: {value!r}")
    return value


def safe_path(value):
    path = Path(value)
    if ".." in path.parts:
        raise ArchiveError(f"Parent traversal in path: {path}")
    if os.name == "nt" and path.drive and not path.root:
        raise ArchiveError(f"Drive-relative paths are unsupported: {path}")
    path = path.absolute()
    if os.name == "nt" and (path.anchor.startswith("\\\\") or any(":" in part for part in path.parts[1:])):
        raise ArchiveError(f"Only normal local paths are supported: {path}")
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ArchiveError(f"Links and reparse points are unsupported: {component}")
    return path.resolve()


def separate(first, second):
    if first.is_relative_to(second) or second.is_relative_to(first):
        raise ArchiveError(f"Paths must be disjoint: {first} and {second}")


def read_file(path):
    path = safe_path(path)
    if not path.is_file():
        raise ArchiveError(f"Expected regular file: {path}")
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ArchiveError(f"File exceeds {MAX_FILE} bytes: {path}")
    return data


def entries(directory):
    directory = safe_path(directory)
    if not directory.is_dir():
        raise ArchiveError(f"Expected directory: {directory}")
    return {child.name: safe_path(child) for child in directory.iterdir()}
