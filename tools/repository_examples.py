# SPDX-License-Identifier: Apache-2.0
"""Small reproducible examples from a source commit outside the preview ZIPs."""

from html import escape

REVISION = "c7c7d4186ce2293b91e596517d1d682d16d4516d"
FILES = {
    "quilting": {
        "check-finished-border.py": "d433ed506897703147f37e1bc15d204877156ead87038fa67db12a94fc74a8dc",
        "finished-border.json": "d3f3319bff07f8c655d4bdbd9d6272ea198da4dfc6498afee15ff112e4ce759a",
    },
    "genealogy": {
        "capture_premerge_baselines.py": "143334fee371671922d635a5de824fdc19837719cbc8f555579bb12367b7c8e3",
        "make_demo.py": "4555f81069d51dedde417c51a119db599b56d38b9090140d5a756bda9db9ad29",
    },
}


def build(owner_repo):
    """Return standalone tasks without adding commands to an installed release."""
    records = {
        "quilting": {
            "task": "Calculate equal finished borders around a quilt top",
            "anchor": "check-equal-finished-borders-around-an-existing-top",
            "requires": "Python 3.11+ and finished dimensions in integer eighths of an inch.",
            "argv": ["python", "-I", "-S", "-B", "check-finished-border.py", "finished-border.json"],
            "expected_by_pointer": {
                "/status": "calculated", "/per_side/left": 64, "/per_side/right": 64,
                "/per_side/top": 68, "/per_side/bottom": 68,
            },
            "decision": "For other dimensions keep the units, finished basis and orientation fixed. "
                        "Stop on review_required or a nonzero exit. Zero added width is possible.",
            "limit": "Finished widths only. No seam allowance, cutting plan or fabric estimate.",
        },
        "genealogy": {
            "task": "Record separate GEDCOM 7 media inventories before a merge",
            "anchor": "inventory-separate-trees-before-a-merge",
            "requires": "Python 3.12+, the installed adp-genealogy CLI (tested with 0.1.0a1) "
                        "and an unused demo directory. Keep make_demo.py next to the example.",
            "argv": ["python", "-E", "-s", "-B", "capture_premerge_baselines.py", "demo",
                     "--cli", "{cli_path}"],
            "bindings": {"cli_path": "Absolute path to the trusted installed adp-genealogy executable."},
            "expected_by_pointer": {
                "/status": "complete", "/scope": "independent_media_baselines",
                "/sources/0/status": "captured", "/sources/1/status": "captured",
            },
            "decision": "Use the two generated trees only. Stop on incomplete or a nonzero exit. "
                        "Keep source labels separate and review missing hashes before trusting a baseline.",
            "limit": "Synthetic inventory example. No user tree import, person matching or GEDCOM merge.",
        },
    }
    for domain, entry in records.items():
        folder = f"packages/{domain}"
        base = f"https://raw.githubusercontent.com/{owner_repo}/{REVISION}/{folder}/examples"
        guide = f"https://github.com/{owner_repo}/blob/{REVISION}/{folder}/README.md"
        entry.update(
            source_only=True,
            commit=REVISION,
            guide_url=guide + "#" + entry.pop("anchor"),
            files=[{"name": name, "sha256": digest, "url": f"{base}/{name}"}
                   for name, digest in FILES[domain].items()],
            setup="Use a fresh directory for each example. Save both files there under the listed "
                  "names, verify both SHA-256 digests and use that directory as the working directory. "
                  "Resolve bindings before passing argv without a shell. Check the exit code first.",
        )
    return records


def related(domain, examples, index_url):
    if domain not in examples:
        return ""
    row = examples[domain]
    return (
        '<aside><h2>Separate repository example</h2>'
        f'<p><a href="{escape(row["guide_url"])}">{escape(row["task"])}</a>. '
        f'{escape(row["requires"])} {escape(row["limit"])}</p>'
        f'<p><a href="{escape(index_url)}">Files, SHA-256 and arguments (JSON)</a> '
        f'under <code>repository_examples.{escape(domain)}</code>.</p></aside>'
    )
