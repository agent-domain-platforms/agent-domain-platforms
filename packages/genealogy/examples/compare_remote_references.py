"""Compare FILE/TRAN text before import using two private baseline documents."""

import json
import sys
from collections import Counter

from adp_genealogy.gedcom import Gedcom
from adp_genealogy.migration import load_baseline
from adp_genealogy.paths import check, file_path
from adp_genealogy.store import sha256


def compare(trusted, received, ged):
    raw = check(ged).read_bytes()
    tree = Gedcom(raw)

    def read(path):
        document = json.loads(check(path).read_text(encoding="utf-8-sig"))
        return load_baseline(document, tree)

    before, after = read(trusted), read(received)
    if after["source_sha256"] != sha256(raw):
        raise ValueError("Stale receipt")
    slots = []
    for index, (slot, line) in enumerate(tree.slots.items(), 1):
        original = before["references"][slot]["payload"]
        current = after["references"][slot]["payload"]
        if current != line.value:
            raise ValueError("Receipt payload mismatch")
        pair = (file_path(original)[0], file_path(current)[0])
        if pair == ("local", "local"):
            continue
        if pair == ("remote", "remote"):
            status = "unchanged" if original == current else "changed"
        elif pair == ("remote", "local"):
            status = "remote_to_local"
        elif pair == ("local", "remote"):
            status = "local_to_remote"
        else:
            status = "unsupported_path"
        # Cross-reference IDs can contain private labels. Use positions instead.
        slots.append({"slot": index, "line": line.number, "status": status})
    counts = Counter(row["status"] for row in slots)
    if not slots:
        state = "no_remote_slots"
    elif counts["unchanged"] == len(slots):
        state = "remote_text_matches"
    else:
        state = "review_required"
    return {"status": state, "counts": dict(counts), "slots": slots}


def main(argv):
    if len(argv) != 3:
        report = {"status": "invalid_arguments", "counts": {}, "slots": []}
    else:
        try:
            report = compare(*argv)
        except (ValueError, TypeError, KeyError, OSError, RecursionError):
            report = {"status": "incomparable", "counts": {}, "slots": []}
    print(json.dumps(report))
    if report["status"] in {"invalid_arguments", "incomparable"}:
        return 2
    return 0 if report["status"] == "remote_text_matches" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
