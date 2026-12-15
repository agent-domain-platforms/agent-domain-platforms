"""Cross-check the identity columns of a synthetic MVR and a field handoff."""
import csv
import json
from pathlib import Path

from pymvr import GeneralSceneDescription


ROOT = Path(__file__).resolve().parents[2]
MVR = ROOT / "packages/lighting/examples/design.mvr"
HANDOFF = ROOT / "examples/verified/lighting/sample/handoff.csv"


def fixtures(children):
    yield from children.fixtures
    for group in children.group_objects:
        yield from fixtures(group.child_list)


def identities(design):
    result = {}
    for layer in design.scene.layers.layers:
        for fixture in fixtures(layer.child_list):
            if not fixture.uuid or fixture.uuid in result:
                raise ValueError("Missing or duplicate MVR fixture ID")
            result[fixture.uuid] = (fixture.name, layer.uuid, layer.name, fixture.position)
    if not result:
        raise ValueError("No fixtures in the example")
    return result


def match(expected, rows):
    remaining = dict(expected)
    for row in rows:
        context = (row["design_name"], row["layer_uuid"], row["layer"], row["position_uuid"])
        if remaining.pop(row["fixture_uuid"], None) != context:
            raise ValueError("Unknown, repeated or mismatched fixture")
    if remaining:
        raise ValueError("Incomplete handoff")


def main():
    expected = identities(GeneralSceneDescription(str(MVR)))
    with HANDOFF.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    match(expected, rows[::-1])
    repeated = dict(rows[1], fixture_uuid=rows[0]["fixture_uuid"])
    moved = dict(rows[0], layer_uuid="different-layer")
    for bad in (rows[:-1], [rows[0], repeated, *rows[2:]], [moved, *rows[1:]]):
        try:
            match(expected, bad)
        except ValueError:
            continue
        raise RuntimeError("Invalid handoff was accepted")
    print(json.dumps({"matched": len(rows), "names": [r["design_name"] for r in rows],
                      "invalid_handoffs_rejected": 3}))


if __name__ == "__main__":
    main()
