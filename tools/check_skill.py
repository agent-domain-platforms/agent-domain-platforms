"""Compare an untrusted SKILL.md with a trusted local catalog, without loading the Skill."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1024 * 1024


def reference(domain):
    """Only the fixed project catalog supplies expected hashes and locations."""
    rows = json.loads((ROOT / "site/catalog.json").read_bytes())["tasks"]
    task, = (row for row in rows if row["domain"] == domain)
    skill = task["optional_agent_skill"]
    if not re.fullmatch(r"[a-f0-9]{64}", skill["sha256"]):
        raise ValueError("Missing digest")
    return {"domain": domain, "package_version": task["version"], "name": skill["name"],
            "reference": skill["reference"], "sha256": skill["sha256"],
            "source": skill["raw_url"], "guide": task["url"]}


def compare(stream, expected):
    """Require the exact published bytes. No parsing, logging or execution of input."""
    content = stream.read(LIMIT + 1)
    if not content or len(content) > LIMIT:
        return "invalid_input"
    return "match" if hashlib.sha256(content).hexdigest() == expected else "mismatch"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", help="Domain key in the checkout's site/catalog.json")
    parser.add_argument("--file", help="Raw SKILL.md, or - for stdin. Omit to inspect the reference.")
    args = parser.parse_args()
    try:
        result = reference(args.domain)
    except (ValueError, KeyError, TypeError, OSError):
        print('{"status":"reference_unavailable"}')
        return 2
    status = "reference"
    if args.file is not None:
        try:
            if args.file == "-":
                status = compare(sys.stdin.buffer, result["sha256"])
            else:
                path = Path(args.file)
                if not path.is_file():
                    raise ValueError("Expected a file")
                with path.open("rb") as stream:
                    status = compare(stream, result["sha256"])
        except (OSError, ValueError):
            status = "invalid_input"
    print(json.dumps(dict(result, status=status)))
    return {"match": 0, "reference": 0, "mismatch": 1, "invalid_input": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
