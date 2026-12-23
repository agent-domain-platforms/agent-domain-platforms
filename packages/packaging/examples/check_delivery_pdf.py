# SPDX-License-Identifier: Apache-2.0
"""Compare delivery bytes with an independently retained approved SHA-256 digest."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat


EXIT_CODES = {"match": 0, "mismatch": 1, "invalid_hash": 2, "invalid_arguments": 2,
              "missing": 3, "read_error": 4}


def report(status, expected=None, actual=None, message=None):
    result = {"status": status, "expected_sha256": expected, "actual_sha256": actual}
    if message is not None:
        result["message"] = message
    print(json.dumps(result))
    return EXIT_CODES[status]


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(report("invalid_arguments", message=message))


def fingerprint(metadata):
    # Windows can report different st_ctime values for a pathname and an open handle.
    return metadata.st_dev, metadata.st_ino, metadata.st_size, metadata.st_mtime_ns


def delivery_digest(path):
    initial = path.stat()
    if not stat.S_ISREG(initial.st_mode):
        raise OSError("Delivery path must be a regular file")
    expected = fingerprint(initial)
    with path.open("rb") as stream:
        if fingerprint(os.fstat(stream.fileno())) != expected:
            raise OSError("Delivery file changed while opening")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if fingerprint(os.fstat(stream.fileno())) != expected or fingerprint(path.stat()) != expected:
            raise OSError("Delivery file changed while hashing")
    return digest


def main(argv=None):
    parser = JsonParser(description=__doc__)
    parser.add_argument("--approved-sha256", required=True, help="Digest retained with the approved revision")
    parser.add_argument("--delivery", required=True, type=Path, help="File received at the delivery path")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.approved_sha256):
        return report("invalid_hash", message="Supply exactly 64 hexadecimal digits")
    expected = args.approved_sha256.lower()
    try:
        actual = delivery_digest(args.delivery)
    except FileNotFoundError:
        return report("missing", expected, message="Delivery file is missing")
    except OSError as exc:
        return report("read_error", expected, message=str(exc))
    return report("match" if actual == expected else "mismatch", expected, actual)


if __name__ == "__main__":
    raise SystemExit(main())
