"""Check two files against an independently approved SHA-256 digest."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse errors can contain user-supplied paths.
        raise ValueError("invalid_arguments")


def inspect(path):
    """Return a read status, digest and file identity without exposing the path."""
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return "not_regular_file", None, None
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            identity = os.fstat(stream.fileno())
            if not stat.S_ISREG(identity.st_mode):
                return "not_regular_file", None, None
            return "read", hashlib.file_digest(stream, "sha256").hexdigest(), identity
    except FileNotFoundError:
        return "missing", None, None
    except OSError:
        return "unreadable", None, None


def compare(approved, first, second):
    if not re.fullmatch(r"[0-9A-Fa-f]{64}", approved):
        return 2, {"ok": False, "status": "invalid_hash"}

    approved = approved.lower()
    first_state, first_digest, first_id = inspect(first)
    second_state, second_digest, second_id = inspect(second)
    if first_id is not None and second_id is not None and os.path.samestat(first_id, second_id):
        return 2, {"ok": False, "status": "same_file"}

    states = {}
    for label, state, digest in (
        ("first", first_state, first_digest), ("second", second_state, second_digest)
    ):
        states[label] = state if state != "read" else "match" if digest == approved else "hash_mismatch"
    equal = first_digest == second_digest if first_digest and second_digest else None
    ok = all(state == "match" for state in states.values())
    status = "both_match" if ok else "both_same_wrong" if equal else "delivery_mismatch"
    return (0 if ok else 1), {
        "ok": ok, "status": status, "equal_to_each_other": equal, "copies": states,
    }


def demo():
    approved = hashlib.sha256(b"Approved synthetic render\n").hexdigest()
    with tempfile.TemporaryDirectory(prefix="delivery-copies-demo-") as temp:
        root = Path(temp)
        first, second = root / "first.bin", root / "second.bin"
        for file in (first, second):
            file.write_bytes(b"Different synthetic render\n")
        return compare(approved, first, second)


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("--approved-sha256")
    parser.add_argument("--first", type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--demo", action="store_true")
    try:
        args = parser.parse_args(argv)
        fields = (args.approved_sha256, args.first, args.second)
        if args.demo and all(field is None for field in fields):
            exit_code, result = demo()
        elif not args.demo and all(field is not None for field in fields):
            exit_code, result = compare(*fields)
        else:
            raise ValueError("invalid_arguments")
    except ValueError:
        exit_code, result = 2, {"ok": False, "status": "invalid_arguments"}
    except OSError:
        exit_code, result = 2, {"ok": False, "status": "demo_io_error"}
    print(json.dumps(result, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
