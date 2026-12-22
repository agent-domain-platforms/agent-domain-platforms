"""Portable local media paths and checked filesystem reads."""

import hashlib
import os
import re
import stat
import unicodedata
from pathlib import Path
from urllib.parse import quote, unquote

BAD_SEGMENT = re.compile(r'[/\\<>:"|?*\x00-\x1f\x7f-\x9f]')
BAD_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")
REMOTE = re.compile(r"(?:https?|ftp)://[^/\\\s?#]+", re.IGNORECASE)
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & REPARSE)


def absolute(path):
    return Path(os.path.abspath(path))


def check(path, *, directory=False, missing=False):
    """Check each component before following the path."""
    path = absolute(path)
    chain = [*reversed(path.parents), path]
    for part in chain:
        try:
            info = part.lstat()
        except FileNotFoundError:
            if part == path and missing:
                return path
            raise
        if linked(info):
            raise ValueError(f"Symbolic link or reparse point refused: {part}")
        expected = stat.S_ISDIR if part != path or directory else stat.S_ISREG
        if not expected(info.st_mode):
            raise ValueError(f"Unexpected filesystem entry type: {part}")
    return path


def overlap(left, right):
    left, right = absolute(left), absolute(right)
    return left == right or left in right.parents or right in left.parents


def portable(parts):
    return bool(parts) and all(
        part and part not in {".", ".."}
        and part == part.strip() and not part.endswith(".")
        and not BAD_SEGMENT.search(part)
        and not re.fullmatch(r"(?i:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[0-9¹²³]|LPT[0-9¹²³])",
                             part.split(".", 1)[0].rstrip())
        for part in parts
    )


def file_path(value):
    """Return a classification and the decoded local relative path, if any."""
    if REMOTE.match(value) and "\\" not in value and not any(char.isspace() for char in value):
        return "remote", None
    if value.startswith("@@"):
        value = value[1:]
    if not any(char in value for char in "?#\\") and not BAD_ESCAPE.search(value):
        try:
            parts = [unquote(part, errors="strict") for part in value.split("/")]
            # A single dot denotes the current directory in a relative URL.
            # A terminal dot names a directory, and parent segments stay invalid.
            if parts[-1] != ".":
                relative = [part for part in parts if part != "."]
                if portable(relative):
                    return "local", "/".join(relative)
        except UnicodeDecodeError:
            pass
    return "unsafe_or_unsupported_local", None


def encode_path(value):
    return quote(value, safe="/")


def portable_key(value):
    return unicodedata.normalize("NFC", value).casefold()


def stable_file(path, *, copy_to=None):
    """Hash actual bytes and optionally copy them to a fresh staging file."""
    path = check(path)
    digest = hashlib.sha256()
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if copy_to is None:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        else:
            with copy_to.open("xb") as target:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
        after = os.fstat(source.fileno())
        # Use file-descriptor stats for identity. Windows lstat may omit the inode.
        with check(path).open("rb") as current_file:
            current = os.fstat(current_file.fileno())
        if file_state(before) != file_state(after) or file_state(after) != file_state(current):
            raise ValueError(f"File changed while reading: {path}")
    return digest.hexdigest()


def file_state(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inventory(root):
    root = check(root, directory=True)
    files, skipped = {}, []
    seen = set()

    def walk(directory):
        check(directory, directory=True)
        for child in sorted(directory.iterdir()):
            relative = child.relative_to(root)
            label = relative.as_posix()
            info = child.lstat()
            if linked(info) or not portable(relative.parts):
                skipped.append(label)
                continue
            key = portable_key(label)
            if key in seen:
                raise ValueError(f"Case or Unicode alias in media tree: {label}")
            seen.add(key)
            if stat.S_ISDIR(info.st_mode):
                walk(child)
            elif stat.S_ISREG(info.st_mode):
                files[label] = stable_file(child)
            else:
                skipped.append(label)

    walk(root)
    return files, skipped
