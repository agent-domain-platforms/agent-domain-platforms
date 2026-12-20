"""Compare a guide or a displayed installer digest with a trusted local catalog offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1024 * 1024


def validate_history(history, tasks):
    """Allow only distinct archived installers belonging to a catalog package."""
    available = {t["domain"]: t for t in tasks}
    seen = {t["first_check"]["release_install"]["sha256"] for t in tasks}
    if not isinstance(history, list) or not history or len(seen) != len(tasks):
        raise ValueError("Invalid installer list")
    for item in history:
        if not isinstance(item, dict) or set(item) != {
                "domain", "tag", "filename", "sha256", "package_version"}:
            raise ValueError("Unexpected installer record")
        if not all(isinstance(v, str) for v in item.values()):
            raise ValueError("Expected string fields")
        task = available.get(item["domain"])
        version, digest = item["package_version"], item["sha256"]
        if (task is None or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+", item["tag"])
                or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:a|-alpha\.)[0-9]+", version)
                or not re.fullmatch("[a-f0-9]{64}", digest) or digest in seen):
            raise ValueError("Invalid or duplicate archived installer")
        name = task["name"]
        expected = (f"{name}-{version}.tgz" if item["domain"] == "garment"
                    else f"{name.replace('-', '_')}-{version}-py3-none-any.whl")
        if item["filename"] != expected or item["tag"] == task["first_check"]["release_tag"]:
            raise ValueError("Archived installer does not match its package")
        seen.add(digest)


def compare_installer(task, supplied, history, tasks=()):
    """Classify a digest from a listing. A match says nothing about downloaded bytes."""
    value = supplied.lower().removeprefix("sha256:")
    if not re.fullmatch("[a-f0-9]{64}", value):
        return {"status": "invalid_input"}
    if value == task["first_check"]["release_install"]["sha256"]:
        return {"status": "installer_current"}
    if any(t["first_check"]["release_install"]["sha256"] == value for t in tasks):
        return {"status": "installer_other_domain"}
    for row in history:
        if row["sha256"] == value:
            if row["domain"] != task["domain"]:
                return {"status": "installer_other_domain"}
            return {"status": "installer_historical", "observed_release": row["tag"],
                    "observed_package_version": row["package_version"]}
    return {"status": "installer_unknown"}


def identity(task):
    """Keep repository, distribution and command names distinct."""
    source = task["source_distribution"]
    url = source["url"]
    if source.get("kind") == "monorepo":
        domain = task["domain"]
        tag = task["first_check"]["release_tag"]
        expected = f"https://github.com/agent-domain-platforms/agent-domain-platforms/tree/{tag}/packages/{domain}"
        if (source.get("domain") != domain or not re.fullmatch(r"v[0-9][A-Za-z0-9.-]*", tag)
                or not re.fullmatch(r"[a-z0-9-]+", domain) or url != expected):
            raise ValueError("Unexpected tagged package source")
        return {"repository": None, "repository_url": url, "package": task["name"], "cli": task["cli"]}
    match = re.fullmatch(r"https://github\.com/agent-domain-platforms/([a-z0-9-]+)", url)
    if not match:
        raise ValueError("Unexpected source repository")
    return {"repository": match[1], "repository_url": url,
            "package": task["name"], "cli": task["cli"]}


def identifiers(task):
    names = identity(task)
    result = {task["domain"], task["optional_agent_skill"]["name"], names["package"],
              names["cli"], names["repository_url"]}
    if names["repository"]:
        result.update((names["repository"], names["repository_url"].removeprefix("https://github.com/")))
    return result


def identifier_index(tasks):
    """Do not let a repository or Skill alias shadow another domain."""
    result = {}
    seen = set()
    for task in tasks:
        names = identifiers(task)
        if seen.intersection(names):
            raise ValueError("Ambiguous package identifier")
        seen.update(names)
        result[task["domain"]] = sorted(names)
    return result


def lookup(identifier, catalog):
    # Match one catalog row exactly, including for URLs. Never fetch user input.
    task, = (row for row in catalog["tasks"] if identifier in identifiers(row))
    return task


def describe(task):
    """Only the fixed project catalog supplies expected hashes and locations."""
    skill = task["optional_agent_skill"]
    check = task["first_check"]
    installer = check["release_install"]
    if (check["version_check"]["expected"] != task["version"]
            or check["setup_url"] != task["readme_url"]
            or not all(re.fullmatch(r"[a-f0-9]{64}", item["sha256"]) for item in (skill, installer))):
        raise ValueError("Invalid catalog reference")
    return {**identity(task), "domain": task["domain"], "package_version": task["version"], "name": skill["name"],
            "reference": skill["reference"], "sha256": skill["sha256"],
            "source": skill["raw_url"], "guide": task["url"], "setup": task["readme_url"],
            "release_tag": check["release_tag"], "version_check": check["version_check"],
            "installer": {k: installer[k] for k in ("filename", "sha256", "url", "size_bytes")}}


def reference(domain):
    return describe(lookup(domain, json.loads((ROOT / "site/catalog.json").read_bytes())))


def compare(stream, expected):
    """Require the exact published bytes. No parsing, logging or execution of input."""
    content = stream.read(LIMIT + 1)
    if not content or len(content) > LIMIT:
        return "invalid_input"
    return "match" if hashlib.sha256(content).hexdigest() == expected else "mismatch"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("identifier", help="Exact domain, Skill, package, CLI or source repository name, owner/name or URL")
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--file", help="Raw SKILL.md, or - for stdin. Omit to inspect the reference.")
    inputs.add_argument("--installer-sha256", help="SHA-256 shown for the wheel or npm archive")
    args = parser.parse_args()
    try:
        catalog = json.loads((ROOT / "site/catalog.json").read_bytes())
        task = lookup(args.identifier, catalog)
        result = describe(task)
        if args.installer_sha256 is not None:
            history = catalog["skill_check"]["installer_history"]
            validate_history(history, catalog["tasks"])
            outcome = compare_installer(task, args.installer_sha256, history, catalog["tasks"])
            print(json.dumps({**result, **outcome}))
            return {"installer_current": 0, "invalid_input": 2}.get(outcome["status"], 1)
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
