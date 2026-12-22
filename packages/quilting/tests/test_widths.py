import json
from pathlib import Path

import pytest

from adp_quilting.cli import main
from adp_quilting.contract import MAX_JSON_INTEGER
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


def test_real_width_example_in_reverse_order():
    pattern = json.loads(FIXTURE.read_bytes())
    scenarios = compare_fabric_widths(pattern, "small", "blocks", 271, 272)["scenarios"]
    assert [(row["width_ticks"], row["purchase_ticks"]) for row in scenarios] == [(271, 396), (272, 288)]


def test_original_cut_list_crosses_six_block_boundary():
    pattern = json.loads(FIXTURE.with_name("valid-original.json").read_bytes())
    report = compare_fabric_widths(pattern, "small", "blocks", 408, 407)
    assert report["units"] == "eighth-inch" and report["purchase_increment_ticks"] == 36
    across_six, across_five = report["scenarios"]
    assert all(row["feasible"] for row in report["scenarios"])
    assert across_six["strip_plan"][0]["pieces_per_strip"] == 6
    assert across_five["strip_plan"][0]["pieces_per_strip"] == 5
    assert [(row["strips"], row["consumed_ticks"], row["purchase_ticks"])
            for row in report["scenarios"]] == [(2, 104, 108), (3, 156, 180)]


@pytest.mark.parametrize("increment", [MAX_JSON_INTEGER - 1, MAX_JSON_INTEGER])
def test_safe_purchase_lengths_at_limit(increment):
    pattern = json.loads(FIXTURE.read_bytes())
    pattern["fabrics"]["blocks"]["purchase_increment"] = increment
    scenarios = compare_fabric_widths(pattern, "small", "blocks", 272, 271)["scenarios"]
    assert all(row["feasible"] and row["purchase_ticks"] == increment for row in scenarios)


def test_narrow_width_with_unsafe_derived_fields_keeps_safe_width():
    pattern = json.loads(FIXTURE.read_bytes())
    pattern["sizes"][0]["grid"]["columns"] = MAX_JSON_INTEGER - 1
    unsafe, safe = compare_fabric_widths(pattern, "small", "blocks", 272, MAX_JSON_INTEGER)["scenarios"]
    assert unsafe == {
        "width_ticks": 272, "feasible": False, "findings": [{
            "code": "derived_integer_out_of_range", "maximum": MAX_JSON_INTEGER,
            "paths": ["/consumed_ticks", "/purchase_ticks", "/strip_plan/0/consumed_length"],
        }],
    }
    assert safe["feasible"] and safe["purchase_ticks"] < MAX_JSON_INTEGER


def test_combined_fabric_purchase_just_exceeds_safe_limit():
    pattern = json.loads(FIXTURE.read_bytes())
    pattern["sizes"][0]["grid"]["columns"] = 60_000_000_000_000
    pattern["panel"]["fabric_id"] = "blocks"
    increment = (MAX_JSON_INTEGER + 1) // 2
    pattern["fabrics"]["blocks"]["purchase_increment"] = increment
    unsafe, safe = compare_fabric_widths(pattern, "small", "blocks", 136, 272)["scenarios"]
    assert unsafe == {"width_ticks": 136, "feasible": False, "findings": [{
        "code": "derived_integer_out_of_range", "maximum": MAX_JSON_INTEGER, "paths": ["/purchase_ticks"],
    }]}
    assert safe["feasible"] and safe["purchase_ticks"] == increment


@pytest.mark.parametrize(("size", "fabric", "width", "code"), [
    ("small", "blocks", "0", "invalid_input"),
    ("small", "blocks", "33.875", "invalid_arguments"),
    ("missing", "blocks", "272", "unknown_size"),
    ("small", "missing", "272", "unknown_fabric"),
])
def test_width_comparison_rejects_bad_inputs(size, fabric, width, code, capsys):
    assert main(["compare-fabric-widths", str(FIXTURE), size, fabric, width, "271"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == code
