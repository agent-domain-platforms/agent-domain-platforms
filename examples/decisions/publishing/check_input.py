# SPDX-License-Identifier: Apache-2.0
"""Check local input for publishing's Alpha 9 fixed-card profile."""

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile
import unicodedata
import warnings


SKU_ORDER = ("SKU-A", "SKU-B")
FIELDS = {"sku", "name", "price", "spec", "description", "image"}
PNG_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,59}\.png")
DIGEST = re.compile(r"[0-9a-f]{64}")
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{i}" for prefix in ("COM", "LPT") for i in range(1, 10)}
JSON_LIMIT = 1024 * 1024
PNG_LIMIT = 8 * 1024 * 1024
REQUEST_LIMIT = 48 * 1024 * 1024
SAFE_READ_FLAGS = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)


class Blocked(Exception):
    def __init__(self, code, field):
        self.reason = {"code": code, "field": field}


def require(condition, code, field):
    if not condition:
        raise Blocked(code, field)


def reparse(info):
    return bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def regular(info):
    return stat.S_ISREG(info.st_mode) and not reparse(info) and info.st_nlink == 1


class InputFolder:
    """Read only fixed leaves or previously checked asset basenames."""

    def __init__(self, path):
        try:
            info = path.lstat()
            require(stat.S_ISDIR(info.st_mode) and not reparse(info), "UNSAFE_INPUT_DIRECTORY", "input")
            self.root = path.resolve(strict=True)
            self.identity = info
        except OSError:
            raise Blocked("INPUT_DIRECTORY_UNAVAILABLE", "input") from None

    def check_root(self):
        info = self.root.lstat()
        require(stat.S_ISDIR(info.st_mode) and not reparse(info) and
                os.path.samestat(info, self.identity), "INPUT_DIRECTORY_CHANGED", "input")

    def read(self, leaf, limit, field):
        # The caller supplies only fixed JSON names or a validated PNG basename.
        require(Path(leaf).name == leaf, "UNSAFE_INPUT_FILE", field)
        path = self.root / leaf
        try:
            self.check_root()
            prior = path.lstat()
            require(regular(prior), "UNSAFE_INPUT_FILE", field)
            require(prior.st_size <= limit, "INPUT_FILE_TOO_LARGE", field)
            with os.fdopen(os.open(path, SAFE_READ_FLAGS), "rb") as stream:
                opened = os.fstat(stream.fileno())
                self.check_root()
                require(regular(opened) and os.path.samestat(prior, opened), "INPUT_FILE_CHANGED", field)
                require(opened.st_size <= limit, "INPUT_FILE_TOO_LARGE", field)
                data = stream.read(limit + 1)
                current = os.fstat(stream.fileno())
            require(len(data) <= limit, "INPUT_FILE_TOO_LARGE", field)
            require(len(data) == opened.st_size == current.st_size and
                    opened.st_mtime_ns == current.st_mtime_ns, "INPUT_FILE_CHANGED", field)
            return data
        except FileNotFoundError:
            raise Blocked("MISSING_INPUT_FILE", field) from None
        except OSError:
            raise Blocked("INPUT_FILE_UNAVAILABLE", field) from None


def object_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def nonfinite(_):
    raise ValueError("nonfinite number")


def read_json(folder, name, field):
    raw = folder.read(name, JSON_LIMIT, field)
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=object_pairs, parse_constant=nonfinite)
    except (ValueError, RecursionError):
        raise Blocked("INVALID_JSON", field) from None


def asset_name(value):
    return isinstance(value, str) and PNG_NAME.fullmatch(value) is not None and value[:-4].upper() not in RESERVED


def check_document(document):
    require(isinstance(document, dict) and set(document) == {"schema_version", "products"} and
            type(document["schema_version"]) is int and document["schema_version"] == 1,
            "UNSUPPORTED_DOCUMENT", "/document")
    rows = document["products"]
    require(isinstance(rows, list) and len(rows) == 2, "EXPECTED_TWO_PRODUCTS", "/document/products")
    for index, (sku, row) in enumerate(zip(SKU_ORDER, rows)):
        field = f"/document/products/{index}"
        require(isinstance(row, dict) and set(row) == FIELDS, "INVALID_PRODUCT_FIELDS", field)
        require(row["sku"] == sku, "UNSUPPORTED_LITERAL_SKU", field + "/sku")
        require(asset_name(row["image"]), "INVALID_ASSET_NAME", field + "/image")
        require(isinstance(row["price"], str) and re.fullmatch(r"[0-9]{1,10000}", row["price"]) is not None,
                "INVALID_PRICE", field + "/price")
        for label in ("name", "spec", "description"):
            value = row[label]
            require(isinstance(value, str) and bool(value.strip()) and len(value) <= 10000 and
                    all(ch == "\n" or unicodedata.category(ch) not in {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in value),
                    "INVALID_TEXT", f"{field}/{label}")
    return rows


def check_approvals(raw, rows):
    require(isinstance(raw, dict) and set(raw) == set(SKU_ORDER), "APPROVAL_LIST_REQUIRED", "/approved_assets")
    approval = {}
    for sku, row in zip(SKU_ORDER, rows):
        field = f"/approved_assets/{sku}"
        approved = raw[sku]
        require(isinstance(approved, (list, dict)) and 1 <= len(approved) <= 16, "APPROVAL_LIST_REQUIRED", field)
        require(all(asset_name(name) for name in approved), "INVALID_ASSET_NAME", field)
        if isinstance(approved, list):
            require(len(set(approved)) == len(approved), "DUPLICATE_APPROVAL", field)
            approved = dict.fromkeys(approved)
        else:
            require(all(isinstance(value, str) and DIGEST.fullmatch(value) for value in approved.values()),
                    "INVALID_APPROVAL_HASH", field)
        require(row["image"] in approved, "SELECTED_IMAGE_NOT_APPROVED", field)
        approval[sku] = approved
    names = sorted(set().union(*approval.values()))
    require(2 <= len(names) <= 16, "EXPECTED_2_TO_16_ASSETS", "/assets")
    return approval, names


def verify_png(data, field):
    from PIL import Image

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=("PNG",)) as image:
                require(image.mode == "RGB" and image.size == (700, 300) and getattr(image, "n_frames", 1) == 1,
                        "UNSUPPORTED_PNG_PROFILE", field)
                image.verify()
            with Image.open(io.BytesIO(data), formats=("PNG",)) as image:
                image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise Blocked("INVALID_PNG", field) from None


def encode(request):
    return json.dumps(request, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def prepare(folder, produce_request):
    document = read_json(folder, "document.json", "/document")
    rows = check_document(document)
    approvals, names = check_approvals(read_json(folder, "approved-assets.json", "/approved_assets"), rows)
    hashes = {name: "0" * 64 for name in names}
    assets = {name: {"sha256": hashes[name], "base64": ""} for name in names}
    normalized = {sku: {name: hashes[name] for name in allowed} for sku, allowed in approvals.items()}
    request = {"operation_id": "card-fit-init", "data": document, "assets": assets, "approved_assets": normalized}
    remaining = REQUEST_LIMIT - len(encode(request))
    for index, name in enumerate(names):
        field = f"/assets/{index}"
        data = folder.read(name, PNG_LIMIT, field)
        remaining -= 4 * ((len(data) + 2) // 3)
        require(remaining >= 0, "REQUEST_TOO_LARGE", "/assets")
        actual = hashlib.sha256(data).hexdigest()
        for sku, allowed in approvals.items():
            if name in allowed:
                require(allowed[name] is None or allowed[name] == actual, "APPROVAL_HASH_MISMATCH", field)
                normalized[sku][name] = actual
        verify_png(data, field)
        if produce_request:
            assets[name] = {"sha256": actual, "base64": base64.b64encode(data).decode("ascii")}
    return encode(request) if produce_request else None


def write_new(path, data):
    staged = None
    try:
        if path.exists() or path.is_symlink():
            raise Blocked("REQUEST_ALREADY_EXISTS", "emit_request")
        with NamedTemporaryFile(dir=path.parent, prefix=".card-init-", delete=False) as dest:
            staged = Path(dest.name)
            dest.write(data)
            dest.flush()
            os.fsync(dest.fileno())
        # A same-directory link publishes the complete request without replacing
        # an existing destination, even if it appeared after the first check.
        os.link(staged, path)
    except FileExistsError:
        raise Blocked("REQUEST_ALREADY_EXISTS", "emit_request") from None
    except OSError:
        raise Blocked("REQUEST_WRITE_FAILED", "emit_request") from None
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def outcome(reason=None, written=False):
    return {"decision": "blocked" if reason else "eligible_for_init",
            "reasons": [reason] if reason else [], "request_written": written}


class JsonParser(argparse.ArgumentParser):
    def error(self, _):
        print(json.dumps(outcome({"code": "INVALID_ARGUMENTS", "field": "arguments"})))
        self.exit(2)


def main(argv=None):
    parser = JsonParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--emit-request", type=Path, help="optional new private init JSON path")
    args = parser.parse_args(argv)
    try:
        request = prepare(InputFolder(args.input_dir), args.emit_request is not None)
        if args.emit_request is not None:
            write_new(args.emit_request, request)
    except Blocked as error:
        print(json.dumps(outcome(error.reason)))
        return 1
    except ImportError:
        print(json.dumps(outcome({"code": "PILLOW_UNAVAILABLE", "field": "runtime"})))
        return 1
    except Exception:
        print(json.dumps(outcome({"code": "INPUT_CHECK_FAILED", "field": "input"})))
        return 1
    print(json.dumps(outcome(written=args.emit_request is not None)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
