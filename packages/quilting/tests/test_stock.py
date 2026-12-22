from io import StringIO
import json
from pathlib import Path

import pytest

from adp_quilting.cli import main
from adp_quilting.contract import MAX_JSON_INTEGER, QuiltError
from adp_quilting.stock import check_cut_stock


@pytest.fixture
def inventory():
    source = Path(__file__).resolve().parents[1] / "examples/cut-stock.json"
    return json.loads(source.read_bytes())


def test_precut_shortfall_and_repeat_cli(inventory, tmp_path, capsys, monkeypatch):
    serialized = json.dumps(inventory)
    fixture = tmp_path / "stock.json"
    fixture.write_text(serialized, encoding="utf-8")
    store = tmp_path / "unused.sqlite"
    assert main(["--store", str(store), "check-cut-stock", str(fixture)]) == 0
    output = capsys.readouterr().out
    result = json.loads(output)
    assert (result["capacity"], result["shortfall"], result["sufficient"]) == (9, 1, False)
    group, = result["stock"]
    assert (group["across"], group["along"], group["sheets_needed_if_only_group"],
            group["extra_sheets_if_covering_shortfall"]) == (3, 3, 2, 1)
    monkeypatch.setattr("sys.stdin", StringIO(serialized))
    assert main(["check-cut-stock", "-"]) == 0
    assert capsys.readouterr().out == output
    assert fixture.read_text(encoding="utf-8") == serialized and not store.exists()


def test_edge_trim_exact_fit_mixed_stock_and_finished_dimensions(inventory):
    inventory["piece"] = {"basis": "finished", "width": 40, "length": 40, "seam_allowance": 2}
    inventory["stock"] = [
        {"id": "exact", "sheets": 1, "width": 136, "length": 136, "edge_trim": 2},
        {"id": "narrower", "sheets": 2, "width": 135, "length": 48, "edge_trim": 2},
        {"id": "too-small", "sheets": 3, "width": 47, "length": 48, "edge_trim": 2},
    ]
    result = check_cut_stock(inventory)
    assert result["cut"] == {"width": 44, "length": 44}
    assert (result["capacity"], result["shortfall"], result["sufficient"]) == (13, 0, True)
    exact, narrower, too_small = result["stock"]
    assert (exact["usable_width"], exact["pieces_per_sheet"]) == (132, 9)
    assert (narrower["usable_width"], narrower["pieces_per_sheet"], narrower["capacity"]) == (131, 2, 4)
    assert exact["extra_sheets_if_covering_shortfall"] == 0
    assert too_small["sheets_needed_if_only_group"] is None
    assert too_small["extra_sheets_if_covering_shortfall"] is None


def test_turn_policy_follows_direction_and_does_not_mix(inventory):
    inventory["piece"] = {"basis": "cut", "width": 32, "length": 56}
    inventory["stock"][0].update(width=56, length=96)
    assert check_cut_stock(inventory)["capacity"] == 1
    inventory["orientation"] = "uniform-quarter-turn"
    turned, = check_cut_stock(inventory)["stock"]
    assert (turned["rotated"], turned["pieces_per_sheet"]) == (True, 3)
    inventory["stock"][0].update(width=96, length=96)
    assert check_cut_stock(inventory)["stock"][0]["rotated"] is False


@pytest.mark.parametrize(("patch", "path"), [
    ({"units": "inch"}, "/units"),
    ({"orientation": "mixed"}, "/orientation"),
    ({"required_count": True}, "/required_count"),
    ({"piece": {"basis": "cut", "width": 44, "length": 44, "seam_allowance": 2}}, "/piece"),
    ({"piece": {"basis": "finished", "width": MAX_JSON_INTEGER, "length": 44, "seam_allowance": 1}}, "/piece/width"),
    ({"stock": []}, "/stock"),
])
def test_rejects_invalid_inventory(inventory, patch, path):
    with pytest.raises(QuiltError) as error:
        check_cut_stock(inventory | patch)
    assert (error.value.record["code"], error.value.record["path"]) == ("invalid_input", path)


def test_rejects_edge_loss_duplicate_ids_and_aggregate_overflow(inventory):
    group = inventory["stock"][0]
    with pytest.raises(QuiltError, match="positive usable"):
        check_cut_stock(inventory | {"stock": [group | {"edge_trim": 72}]})
    with pytest.raises(QuiltError, match="Duplicate"):
        check_cut_stock(inventory | {"stock": [group, group]})
    large = group | {"sheets": MAX_JSON_INTEGER, "width": 44, "length": 44}
    with pytest.raises(QuiltError) as error:
        check_cut_stock(inventory | {"stock": [large, large | {"id": "another"}]})
    assert error.value.record["path"] == "/capacity"
