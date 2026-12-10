"""Independently check the recorded synthetic WIF evidence with Python stdlib.

Run from any directory. Does not import or execute the platform or its checker.
This checks this published fixture, not arbitrary WIF input.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


before = (ROOT / "before.wif").read_bytes()
after = (ROOT / "after.wif").read_bytes()
assert hashlib.sha256(before).hexdigest() == "b7796096347941d3cee3a822dafa930781034577dd68012d9cb34f8b49764d7e"


def patched(treadle):
    data, count = re.subn(rb"(\[THREADING\]\n1=1\n2=2\n3=)3", rb"\g<1>1", before)
    assert count == 1
    data, count = re.subn(rb"(\[TREADLING\]\n1=1\n2=)2", rb"\g<1>" + str(treadle).encode(), data)
    assert count == 1
    return data


def matrix(data):
    sections = {}
    current = None
    for raw in data.decode().splitlines():
        line = raw.split(";", 1)[0].strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections[current] = {}
        elif "=" in line and current:
            key, value = line.split("=", 1)
            sections[current][key.strip()] = value.strip()
    assert sections["WEAVING"]["Rising Shed"] == "yes"
    threading = [int(sections["THREADING"][str(i)]) for i in range(1, 5)]
    picks = [int(sections["TREADLING"][str(i)]) for i in range(1, 5)]
    tie = {int(k): set(map(int, v.split(","))) for k, v in sections["TIEUP"].items()}
    return [[int(shaft in tie[pick]) for shaft in threading] for pick in picks]


def cyclic_maximum(line, value):
    if all(item == value for item in line):
        return None  # unbounded under indefinite repetition
    maximum = run = 0
    for item in line * 3:
        run = run + 1 if item == value else 0
        maximum = max(maximum, run)
    return maximum


assert after == patched(4)
summaries = {}
for label, treadle in [("rejected", 1), ("accepted", 4)]:
    data = patched(treadle)
    actual = matrix(data)
    report = read_json(f"{label}-verification.json")
    assert hashlib.sha256(data).hexdigest() == report["candidate"]["sha256"]
    assert actual == report["drawdown"]["data"]["matrix"]
    verification = report["verification"]["data"]
    assert verification["policy"] == {"max_float": 3, "periodic_ends": True, "periodic_picks": True}
    maxima = {}
    for kind, lines, front in [("warp", list(map(list, zip(*actual))), 1), ("weft", actual, 0)]:
        for side, value in [("face", front), ("back", 1 - front)]:
            values = []
            for i, line in enumerate(lines):
                measured = cyclic_maximum(line, value)
                values.append(measured)
                runs = [r for r in verification["runs"] if (r["kind"], r["side"], r["thread"]) == (kind, side, i)]
                if measured is None:
                    assert any(r["unbound"] for r in runs)
                else:
                    assert not any(r["unbound"] for r in runs)
                    assert max([r["length"] for r in runs] + [0]) == measured
            maxima[f"{kind}_{side}"] = values
    passed = all(value is not None and value <= 3 for values in maxima.values() for value in values)
    assert passed == (label == "accepted") == verification["passed"]
    summaries[label] = {"matrix": actual, "periodic_maxima": maxima, "passes": passed}

receipts = read_json("receipts.json")["commands"]
origin = next(r["response"]["result"]["ref"] for r in receipts if r["argv"][3] == "import")
failed_index = next(i for i, r in enumerate(receipts) if r["argv"][3] == "commit" and "commit-rejected" in r["argv"])
assert receipts[failed_index]["exit"] == 2
assert receipts[failed_index]["response"]["error"]["code"] == "VALIDATION_FAILED"
assert receipts[failed_index + 1]["response"]["result"]["ref"] == origin
exports = [r for r in receipts if r["argv"][3] == "export"]
assert len(exports) == 2 and exports[0]["argv"] == exports[1]["argv"]
assert exports[0]["response"]["operation_id"] == exports[1]["response"]["operation_id"]
assert exports[0]["response"]["result"] == exports[1]["response"]["result"]
assert exports[0]["response"]["replayed"] is False and exports[1]["response"]["replayed"] is True
assert all(r["exit"] == 0 for r in exports)

result = {
    "checker": "Independent stdlib parser and cyclic scans; no platform or consumer checker imported",
    "status": "pass",
    "input_sha256": hashlib.sha256(before).hexdigest(),
    "output_sha256": hashlib.sha256(after).hexdigest(),
    "changed_byte_offsets": [i for i, (a, b) in enumerate(zip(before, after)) if a != b],
    "byte_lengths_equal": len(before) == len(after),
    "only_permitted_two_tokens_changed": True,
    "failed_commit_preserves_original_head": True,
    "identical_export_result_on_retry": True,
    "replayed_flag_changes_as_expected": True,
    "independent_checks": summaries,
}
(ROOT / "coordinator-check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("PASS: preserved bytes, drawdowns, periodic floats, failure preservation and export retry evidence")
