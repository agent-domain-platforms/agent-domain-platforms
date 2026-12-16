import json
from pathlib import Path

import pytest

from adp_quilting.cli import main
from adp_quilting.widths import compare_fabric_widths

FIXTURE = Path(__file__).resolve().parents[1] / "examples/valid-revised.json"


def test_width_comparison_is_repeatable_and_read_only(tmp_path, capsys):
    source = tmp_path / "pattern.json"
    original = FIXTURE.read_bytes()
    source.write_bytes(original)
    store = tmp_path / "unused.sqlite"
    args = ["--store", str(store), "compare-fabric-widths", str(source), "small", "blocks", "272", "271"]
    assert main(args) == 0
    first = capsys.readouterr()
    report = json.loads(first.out)
    assert report["purchase_increment_ticks"] == 36
    assert [(s["width_ticks"], s["strips"], s["consumed_ticks"], s["purchase_ticks"])
            for s in report["scenarios"]] == [(272, 5, 260, 288), (271, 7, 364, 396)]
    assert main(args) == 0 and capsys.readouterr().out == first.out
    assert source.read_bytes() == original and not store.exists()


def test_infeasible_width_preserves_the_other_scenario():
    pattern = json.loads(FIXTURE.read_bytes())
    exact, narrow = compare_fabric_widths(pattern, "small", "blocks", 68, 67)["scenarios"]
    assert (exact["feasible"], exact["strips"], exact["purchase_ticks"]) == (True, 20, 1044)
    assert narrow["feasible"] is False and "purchase_ticks" not in narrow
    assert narrow["findings"][0]["code"] == "cut_exceeds_usable_width"


def test_two_cut_groups_on_one_fabric_are_rounded_after_summing():
    pattern = json.loads(FIXTURE.read_bytes())
    pattern["panel"]["fabric_id"] = "blocks"
    scenario = compare_fabric_widths(pattern, "small", "blocks", 272, 271)["scenarios"][0]
    assert [strip["piece"] for strip in scenario["strip_plan"]] == ["block", "panel"]
    assert (scenario["strips"], scenario["consumed_ticks"], scenario["purchase_ticks"]) == (6, 360, 360)


@pytest.mark.parametrize(("size", "fabric", "width", "code"), [
    ("small", "blocks", "0", "invalid_input"),
    ("small", "blocks", "33.875", "invalid_arguments"),
    ("missing", "blocks", "272", "unknown_size"),
    ("small", "missing", "272", "unknown_fabric"),
])
def test_width_comparison_rejects_bad_inputs(size, fabric, width, code, capsys):
    assert main(["compare-fabric-widths", str(FIXTURE), size, fabric, width, "271"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == code
