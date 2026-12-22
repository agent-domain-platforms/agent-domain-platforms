"""Publish task choices bound to the checked installer and released command names."""

from html import escape
import re

from selection_guide import file_extensions


FIELDS = ("intent", "requires", "stop_if", "inspect", "example")
REVIEW_GUIDES = {
    "plan-table-edits": ("price-only", "Check a price-only approval list"),
    "compare-edits": ("approved-file-pair", "Check the original and export hashes"),
    "diagnose-scale": ("sandy-reference", "Interpret a mismatch or indeterminate scale"),
    "compare-font-sizes": ("label-proof", "Check the final copy and decoded barcode"),
    "audit-sku-ean13": ("label-proof", "Check the approved code against the rendered label"),
    "seam-range": ("material-limits", "Check for a seam suggestion and verify sheet dimensions"),
    "compare-fabric-widths": ("usable-width", "Check usable width and purchase rounding"),
}

# Additional entry points verified against the release guides. Keys include the
# complete command label so a new option cannot inherit another task's inputs.
FILE_TASKS = {
    ("publishing", "plan-table-edits"): ("convert_and_prepare_revision", ("csv", "csv")),
    ("weaving", "compare-edits"): ("direct", ("wif", "wif", "json")),
    ("garment", "diagnose-scale"): ("direct", ("svg",)),
    ("packaging", "audit-sku-ean13"): ("direct", ("json", "json")),
    ("quilting", "compare-fabric-widths"): ("direct", ("json",)),
}


def file_index(entries):
    """Point to exact input sets in this document without choosing a workflow."""
    result = {}
    remaining = FILE_TASKS.copy()
    for i, task in enumerate(entries):
        domain = task["domain"]
        required, optional = file_extensions(task["first_check"])
        # Generate unique exact sets for a check with optional inputs.
        variants = {tuple(required)}
        for suffix in optional:
            variants |= {tuple(sorted((*files, suffix))) for files in variants}
        for files in sorted(variants):
            result.setdefault("+".join(files), []).append({
                "domain": domain, "kind": "first_check", "pointer": f"/profiles/{i}/first_check",
            })
        for j, workflow in enumerate(task["workflows"]):
            name = label(workflow)
            route = remaining.pop((domain, name), None)
            if route is None:
                continue
            kind, extensions = route
            result.setdefault("+".join(sorted(extensions)), []).append({
                "domain": domain, "kind": kind, "workflow": name,
                "pointer": f"/profiles/{i}/workflows/{j}",
            })
    if remaining:
        raise ValueError(f"Missing workflow for file lookup: {sorted(remaining)}")
    return dict(sorted(result.items()))


def validate(source, commands, platforms):
    """Reject mismatched releases, duplicate profiles and unreviewed executable text."""
    cards = {card["domain"]: card for card in commands["platforms"]}
    rows = source["domains"]
    if (source["release"] != commands["release"] or len(rows) != len(platforms)
            or set(rows) != set(cards) or set(rows) != {p["domain"] for p in platforms}):
        raise ValueError("Workflow coverage must match the command index and release")
    for platform in platforms:
        domain = platform["domain"]
        card, row = cards[domain], rows[domain]
        installs = [a for a in platform["release_assets"] if a["filename"].endswith((".tgz", ".whl"))]
        if (len(installs) != 1 or row["installer_sha256"] != installs[0]["sha256"]
                or row["version"] != card["version"] or row["version"] != platform["version"]
                or card["package"] != platform["name"]):
            raise ValueError(f"Workflow installer mismatch for {domain}")
        seen = set()
        for item in row["workflows"]:
            command = item["command"]
            option = item.get("option")
            if (set(item) != {"command", "experimental", *FIELDS} | ({"option"} if option else set())
                    or command not in card["commands"] or type(item["experimental"]) is not bool
                    or (option is not None and (not isinstance(option, str)
                                                or not re.fullmatch("--[a-z][a-z0-9-]*", option)))
                    or any(not isinstance(item[k], str) or not item[k].isprintable()
                           or not item[k].strip() or len(item[k]) > 160 for k in FIELDS)):
                raise ValueError(f"Invalid workflow for {domain}")
            key = command, option
            if key in seen:
                raise ValueError(f"Duplicate workflow for {domain}")
            seen.add(key)
        if not seen:
            raise ValueError(f"Missing workflows for {domain}")
    return rows


def label(item):
    return " ".join(item[k] for k in ("command", "option") if k in item)


def comparisons(notes, workflows):
    """Match both parts of a workflow, including the absence of an option."""
    found = {}
    for note in notes:
        record = note.get("comparison")
        if record is None:
            continue
        matches = [row for row in workflows
                   if row["command"] == record["command"]
                   and row.get("option") == record.get("option")]
        if len(matches) != 1 or "option" in record and not isinstance(record["option"], str):
            raise ValueError(f"Comparison requires a unique workflow for {record['command']}")
        key = label(matches[0])
        if key in found:
            raise ValueError(f"Duplicate comparison for {key}")
        found[key] = record
    return found


def build(entries, commands):
    profiles = []
    for task in entries:
        check = task["first_check"]
        profiles.append({
            "domain": task["domain"], "package": task["name"], "version": task["version"],
            "cli": task["cli"], "guide": task["url"] + "#workflows",
            "setup_url": task["readme_url"], "first_check": check["json_url"],
            "version_check": check["version_check"],
            "installer_sha256": check["release_install"]["sha256"],
            "integration": task["integration_example"],
            "workflows": task["workflows"],
        })
        evidence = comparisons(task["additional_checks"], task["workflows"])
        if evidence:
            profiles[-1]["comparisons"] = evidence
        guides = {label(row): task["url"] + "#" + REVIEW_GUIDES[label(row)][0]
                  for row in task["workflows"] if label(row) in REVIEW_GUIDES}
        if guides:
            profiles[-1]["review_guides"] = guides
    return {
        "schema_version": "1", "release": commands["release"],
        "scope": "Match the inputs and exclusions before choosing a CLI. Command and option names "
                 "are identifiers only. Get arguments and prerequisites from setup_url. "
                 "Check the installed version. Synthetic observations describe one run. "
                 "Inspect your own result before committing or exporting. "
                 "Each integration has its own limits. In sample_readback mode the script "
                 "reads saved files. Check new outputs separately with fresh_export_check.",
        "file_lookup": "Sort lowercase extensions without dots and join with +. Keep duplicates. "
                       "Resolve each pointer in this document. first_check points to a sample URL. "
                       "direct accepts those files plus the listed arguments. convert_and_prepare_revision "
                       "requires conversion and local state. Read requires and stop_if before use. "
                       "Coverage is partial. Never infer compatibility from suffixes alone.",
        "by_file_set": file_index(entries),
        "profiles": profiles,
    }


def render(items, notes=()):
    evidence = comparisons(notes, items)
    parts = ['<section id="workflows"><h2>Choose a workflow</h2>',
             '<p><a href="../../workflows.json">Compare inputs and stop conditions (JSON)</a> '
             '· <a href="#your-files">Check the installed version</a></p>']
    for row in items:
        marker = " · Experimental" if row["experimental"] else ""
        record = evidence.get(label(row))
        link = (f'<p><a href="{escape(record["guide"])}">{escape(record["title"])}</a> · '
                f'<a href="{escape(record["evidence_url"])}">Comparison data (JSON)</a></p>'
                if record else "")
        if label(row) in REVIEW_GUIDES:
            anchor, title = REVIEW_GUIDES[label(row)]
            link += f'<p><a href="#{anchor}">{escape(title)}</a></p>'
        parts.append(
            f'<details class="fit"><summary>{escape(row["intent"])}</summary>'
            f'<p><code>{escape(label(row))}</code>{marker}</p>'
            f'<p><strong>Input</strong> · {escape(row["requires"])}</p>'
            f'<p><strong>When to stop</strong> · {escape(row["stop_if"])}</p>'
            f'<p><strong>Check</strong> · {escape(row["inspect"])}</p>'
            f'<p><strong>Synthetic example</strong> · {escape(row["example"])}</p>{link}</details>'
        )
    return "".join(parts) + "</section>"
