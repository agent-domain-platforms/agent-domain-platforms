"""File access rules shared by inputs, working state and deliveries."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat


class PhotoError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def token(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value) or reserved(value):
        raise PhotoError("invalid_identifier", f"Unsupported identifier: {value!r}")
    return value


def reserved(value):
    stem = value.split(".", 1)[0].upper()
    return stem in {"CON", "PRN", "AUX", "NUL"} or bool(re.fullmatch(r"(COM|LPT)[0-9]", stem))


def relative(value):
    parts = value.split("/")
    if any(
        not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}", part)
        or part.endswith(".") or reserved(part)
        for part in parts
    ):
        raise PhotoError("unsafe_path", f"Unsupported relative path: {value!r}")
    return Path(*parts)


def path_stat(path):
    try:
        information = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(information.st_mode) or (
        getattr(information, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise PhotoError("unsafe_path", f"Links and reparse points are unsupported: {path}")
    return information


def directory(path, *, create=False):
    path = Path(os.path.abspath(path))
    for component in (*reversed(path.parents), path):
        information = path_stat(component)
        if information is None and create:
            component.mkdir(exist_ok=True)
            information = path_stat(component)
        if information is None or not stat.S_ISDIR(information.st_mode):
            raise PhotoError("unsafe_path", f"Expected directory: {component}")
    return path


def regular(path, *, optional=False, writable=False):
    directory(path.parent)
    information = path_stat(path)
    if information is None and optional:
        return None
    if information is None or not stat.S_ISREG(information.st_mode):
        raise PhotoError("unsafe_path", f"Expected regular file: {path}")
    if writable and information.st_nlink != 1:
        raise PhotoError("unsafe_path", f"Cannot modify a hard-linked file: {path}")
    return path


def source_file(root, value, *, optional=False):
    path = root / relative(value)
    for parent in reversed(path.relative_to(root).parents):
        location = root / parent
        information = path_stat(location)
        if information is None and optional:
            return None
        if information is None or not stat.S_ISDIR(information.st_mode):
            raise PhotoError("unsafe_path", f"Expected source directory: {location}")
    return regular(path, optional=optional)
