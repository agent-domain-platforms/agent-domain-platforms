# SPDX-License-Identifier: Apache-2.0
"""Check a saved capability response before chaining commands. No CLI is run."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1024 * 1024


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def invalid_number(_):
    raise ValueError("nonfinite number")


def document(raw):
    if not raw or len(raw) > LIMIT:
        raise ValueError("empty or oversized input")
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid_number)
    if not isinstance(obj, dict):
        raise ValueError("expected an object")
    return obj


def fingerprint(card):
    canonical = json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def identity(domain, card):
    if domain == "garment":
        return card["package"]["name"], card["package"]["version"]
    name = {"publishing": "distribution", "weaving": "name", "subtitles": "name"}.get(domain, "package")
    return card[name], card["version"]


def names(card):
    commands = card["commands"]
    if isinstance(commands, dict):
        values = list(commands)
    elif isinstance(commands, list):
        values = [entry["name"] for entry in commands]
    else:
        raise ValueError("expected commands")
    if not values or not all(isinstance(v, str) and re.fullmatch(r"[a-z][a-z0-9-]*", v) for v in values):
        raise ValueError("invalid command name")
    if len(values) != len(set(values)):
        raise ValueError("duplicate command")
    return sorted(values)


def make_entry(platform, card):
    domain = platform["domain"]
    if identity(domain, card) != (platform["name"], platform["version"]):
        raise ValueError(f"Package or version mismatch for {domain}")
    return {
        "domain": domain, "package": platform["name"], "version": platform["version"],
        "commands": names(card), "card_sha256": fingerprint(card),
        "capability_argv": platform["capability_argv"],
        "response_pointer": platform["capability_response_pointer"],
        "card_url": platform["released_capability_url"],
    }


def compare(entry, response):
    """Ignore only the documented transport wrapper. Never echo supplied data."""
    if response.get("ok", True) is not True or "error" in response:
        return "invalid_response"
    if entry["response_pointer"] == "/result":
        if response.get("ok") is not True:
            return "invalid_response"
        card = response["result"]
    elif entry["response_pointer"] == "":
        card = dict(response)
        if entry["domain"] == "lighting":
            if card.pop("ok", None) is not True:
                return "invalid_response"
    else:
        raise ValueError("unknown response pointer")
    if not isinstance(card, dict):
        return "invalid_response"
    package, version = identity(entry["domain"], card)
    if package != entry["package"]:
        return "package_mismatch"
    if version != entry["version"]:
        return "version_mismatch"
    if fingerprint(card) != entry["card_sha256"] or names(card) != entry["commands"]:
        return "contract_mismatch"
    return "match"


def resolve(identifier, index):
    names = index.get("identifiers", {})
    if not isinstance(names, dict) or any(not isinstance(v, list) for v in names.values()):
        raise ValueError("Malformed command aliases")
    entry, = (row for row in index["platforms"]
              if row["domain"] == identifier or identifier in names.get(row["domain"], []))
    return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", help="Exact domain, repository, package, CLI or Skill from site/commands.json")
    parser.add_argument("--require", action="append", default=[], metavar="COMMAND",
                        help="Repeat for each required command")
    parser.add_argument("--response", metavar="FILE", help="Saved CLI JSON or - for standard input")
    args = parser.parse_args(argv)
    if any(not re.fullmatch(r"[a-z][a-z0-9-]*", cmd) for cmd in args.require):
        print('{"status":"invalid_request"}')
        return 2
    try:
        index = document((ROOT / "site/commands.json").read_bytes())
        entry = resolve(args.domain, index)
        missing = sorted(set(args.require) - set(entry["commands"]))
        example = index["bundled_examples"][entry["domain"]]
        covered = set(example["commands"])
        if (example["version"] != entry["version"] or not covered
                or sorted(covered) != example["commands"] or not covered <= set(entry["commands"])):
            raise ValueError("Inconsistent example reference")
        declared = set(args.require).intersection(entry["commands"])
        output = {**entry, "release": index["release"], "missing": missing, "response_checked": False}
        output["bundled_example"] = {
            **example, "requested_in_example": sorted(declared & covered),
            "requested_outside_example": sorted(declared - covered),
        }
    except (OSError, TypeError, KeyError, ValueError, RecursionError):
        print('{"status":"reference_unavailable"}')
        return 2
    status = "reference"
    if missing:
        status = "not_declared"
    elif args.response is not None:
        try:
            if args.response == "-":
                raw = sys.stdin.buffer.read(LIMIT + 1)
            else:
                path = Path(args.response)
                if not path.is_file():
                    raise ValueError("expected a file")
                with path.open("rb") as f:
                    raw = f.read(LIMIT + 1)
            status = compare(entry, document(raw))
            output["response_checked"] = status != "invalid_response"
        except (OSError, TypeError, KeyError, ValueError, RecursionError):
            status = "invalid_response"
    print(json.dumps({**output, "status": status}, sort_keys=True))
    if status == "invalid_response":
        return 2
    return 0 if status in ("reference", "match") else 1


if __name__ == "__main__":
    sys.exit(main())
