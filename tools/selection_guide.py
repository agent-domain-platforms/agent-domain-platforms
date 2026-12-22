"""Build a small, read-only comparison of supported profiles and example evidence."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "docs" / "selection"
TEXT = ("use_when", "choose_another_when", "check_before_accepting", "observed")


def check_value(document, pointer, expected):
    """Resolve a JSON Pointer to a scalar, never coercing strings or booleans."""
    if (not isinstance(pointer, str) or not pointer.startswith("/")
            or re.search(r"~(?![01])", pointer) or type(expected) not in (str, bool, int, float)):
        raise ValueError("Expected a scalar and a nonempty JSON Pointer")
    current = document
    for raw in pointer[1:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif (isinstance(current, list) and re.fullmatch(r"0|[1-9][0-9]*", part)
              and int(part) < len(current)):
            current = current[int(part)]
        else:
            raise ValueError(f"Missing evidence at {pointer}")
    if type(current) is not type(expected) or current != expected:
        raise ValueError(f"Value or type changed at {pointer}")


def file_extensions(setup):
    """Keep repeated extensions. An SRT pair is different from a single track."""
    required, optional = [], []
    for item in setup["sample_inputs"]["files"]:
        suffix = Path(item["target"]).suffix.lower().lstrip(".")
        if not re.fullmatch("[a-z0-9]+", suffix) or type(item["required"]) is not bool:
            raise ValueError(f"Invalid first-check file for {setup['domain']}")
        (required if item["required"] else optional).append(suffix)
    if not required:
        raise ValueError(f"No required first-check files for {setup['domain']}")
    return sorted(required), sorted(optional)


def build(entries, outputs, base):
    """Use only files produced by this build. Do not resolve remote links."""
    domains = [task["domain"] for task in entries]
    if len(set(domains)) != len(domains) or set(domains) != {p.stem for p in SOURCE.glob("*.json")}:
        raise ValueError("Each task needs exactly one selection guide")
    profiles = []
    for task in entries:
        domain = task["domain"]
        row = json.loads((SOURCE / f"{domain}.json").read_bytes())
        if (set(row) != {"domain", "example", "pointer", "expected", *TEXT}
                or row["domain"] != domain or not re.fullmatch(r"[a-z0-9-]+", row["example"])
                or any(not isinstance(row[k], str) or not row[k].isprintable()
                       or not row[k].strip() or len(row[k]) > 160 for k in TEXT)):
            raise ValueError(f"Invalid selection guide for {domain}")
        prefix = f"tasks/{domain}/"
        example = prefix + row["example"] + "/"
        proof = example + "verification.json"
        matches = [n for n in task["additional_checks"]
                   if n["url"] == base + example and n["evidence_url"] == base + proof]
        if len(matches) != 1:
            raise ValueError(f"Example outside the {domain} guide")
        replays = []
        for note in task["additional_checks"]:
            if "replay" not in note:
                continue
            replay = note["replay"]
            url = replay["evidence_url"]
            if not url.startswith(base + prefix) or url != note["url"] + "replay.json":
                raise ValueError(f"Replay outside the {domain} guide")
            raw = outputs[url.removeprefix(base)]
            version = replay["evidence_version"]["recorded"]
            if sha256(raw).hexdigest() != replay["sha256"] or json.loads(raw)["package_version"] != version:
                raise ValueError(f"Replay digest or version mismatch for {domain}")
            replays.append({"url": url, "sha256": replay["sha256"], "version": version})
        evidence = outputs[proof]
        check_value(json.loads(evidence), row["pointer"], row["expected"])
        first = prefix + "first-check.json"
        setup = json.loads(outputs[first])
        if (setup["domain"] != domain or setup["version"] != task["version"]
                or setup["version_check"]["expected"] != task["version"]
                or setup["json_url"] != base + first):
            raise ValueError(f"First check mismatch for {domain}")
        required, optional = file_extensions(setup)
        first_check = {"url": base + first, "sha256": sha256(outputs[first]).hexdigest(),
                       "required_extensions": required}
        if optional:
            first_check["optional_extensions"] = optional
        profiles.append({
            "domain": domain, "package": task["name"], "version": task["version"],
            **{k: row[k] for k in TEXT[:3]},
            "guide": task["url"],
            "skill_url": task["optional_agent_skill"]["url"],
            "skill_sha256": task["optional_agent_skill"]["sha256"],
            "integration": {k: task["integration_example"][k] for k in ("url", "mode")},
            "first_check": first_check,
            "replays": replays,
            "example": {
                "recorded_version": matches[0]["evidence_version"]["recorded"],
                "guide": base + example, "observed": row["observed"],
                "evidence": base + proof, "sha256": sha256(evidence).hexdigest(),
                "pointer": row["pointer"], "expected": row["expected"],
            },
        })
    return {
        "schema_version": "1", "status": "experimental-alpha",
        "scope": "One use case per package. Check the full guide for other profiles. "
                 "The first check covers setup and may use a different sample. "
                 "Extensions count files in that sample only. Repeats mean multiple files. Check the input requirements before choosing. "
                 "Each pointer refers only to its linked synthetic evidence file. "
                 "Replays may cover another case. Compare their versions with the package version. "
                 "An integration runs the package CLI (package_workflow) or reads existing files "
                 "(sample_readback). Review the optional Skill before using it. "
                 "Validate your own candidate separately before committing.",
        "profiles": profiles,
    }


def render(profile, checks):
    case = profile["example"]
    recorded = case["recorded_version"]
    label = f"Recorded with {escape(recorded)}" if recorded else "Version absent from the result"
    links = "".join(
        f'<p><a href="{escape(note["url"])}">{escape(note["title"])}</a> · '
        f'<a href="{escape(note["replay"]["evidence_url"])}">Replay with '
        f'{escape(note["replay"]["evidence_version"]["recorded"])} (JSON)</a></p>'
        for note in checks if "replay" in note
    )
    return (
        '<details class="fit"><summary>When to use this tool</summary>'
        f'<p>{escape(profile["use_when"])}</p>'
        f'<p>{escape(profile["choose_another_when"])}</p>'
        f'<p><strong>Before accepting a result.</strong> {escape(profile["check_before_accepting"])}</p>'
        f'<p><a href="{escape(case["guide"])}">Synthetic example</a> · {escape(case["observed"])} '
        f'<a href="{escape(case["evidence"])}">Check the evidence (JSON)</a> · {label}</p>'
        f'{links}</details>'
    )
