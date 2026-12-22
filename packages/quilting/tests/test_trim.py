from copy import deepcopy
from io import StringIO
import json
from pathlib import Path

import pytest

from adp_quilting.cli import main
from adp_quilting.contract import QuiltError
from adp_quilting.trim import check_trim

FIXTURE = Path(__file__).resolve().parents[1] / "examples/trim-measurements.json"


def test_mixed_measurements_and_equivalent_trim_target(tmp_path, capsys):
    original = FIXTURE.read_bytes()
    store = tmp_path / "unused.sqlite"
    args = ["--store", str(store), "check-trim", str(FIXTURE)]
    assert main(args) == 0
    stdout = capsys.readouterr().out
    result = json.loads(stdout)
    assert result["trim_target"] == {"width": 100, "height": 100}
    assert [row["shortfall"] for row in result["blocks"]] == [
        {"width": 16, "height": 12}, {"width": 12, "height": 0}, {"width": 0, "height": 0},
    ]
    trim_only = json.loads(original)
    trim_only["target"] = {"basis": "trim", "width": 100, "height": 100}
    assert check_trim(trim_only) == {**result, "target_basis": "trim"}
    assert main(args) == 0 and capsys.readouterr().out == stdout
    assert FIXTURE.read_bytes() == original and not store.exists()


@pytest.mark.parametrize(("patch", "path"), [
    ({"units": "inch"}, "/units"),
    ({"target": {"width": 100, "height": 100}}, "/target/basis"),
    ({"target": {"basis": "trim", "width": 100, "height": 100, "seam_allowance": 2}}, "/target"),
    ({"blocks": [{"id": "a", "width": 100}]}, "/blocks/0"),
    ({"blocks": [{"id": "a", "width": True, "height": 100}]}, "/blocks/0/width"),
    ({"blocks": []}, "/blocks"),
])
def test_rejects_ambiguous_or_invalid_input(patch, path):
    sample = json.loads(FIXTURE.read_bytes())
    with pytest.raises(QuiltError) as caught:
        check_trim(deepcopy(sample) | patch)
    assert caught.value.record["path"] == path


def test_documented_stdin_examples_are_executable(monkeypatch, capsys):
    assert main(["capabilities"]) == 0
    command = json.loads(capsys.readouterr().out)["commands"]["check-trim"]
    for example in command["examples"]:
        monkeypatch.setattr("sys.stdin", StringIO(json.dumps(example["input"])))
        assert main(["check-trim", example["measurements"]]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["trim_target"] == {"width": 42, "height": 50}
        assert result["blocks"][0]["shortfall"] == {"width": 0, "height": 1}


@pytest.mark.parametrize(("patch", "path", "message"), [
    ({"target": {"basis": "finished", "width": 96, "height": 96}},
     "/target", "explicit per-edge seam_allowance"),
    ({"target": {"basis": "trim", "width": 100, "height": 100, "seam_allowance": 0}},
     "/target", "Omit seam_allowance"),
    ({"blocks": [{"id": "a", "width": 100}]},
     "/blocks/0", "both width and height"),
])
def test_cli_explains_how_to_correct_ambiguous_measurements(patch, path, message, monkeypatch, capsys):
    sample = json.loads(FIXTURE.read_bytes())
    monkeypatch.setattr("sys.stdin", StringIO(json.dumps(sample | patch)))
    assert main(["check-trim", "-"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "invalid_input"
    assert error["path"] == path
    assert message in error["detail"]


def test_exact_mode_keeps_default_fields_and_compares_both_axes(capsys):
    fixture = FIXTURE.with_name("trim-exact.json")
    original = fixture.read_bytes()
    document = json.loads(original)
    assert main(["check-trim", "--exact", str(fixture)]) == 0
    exact = json.loads(capsys.readouterr().out)
    assert exact["trim_target"] == {"width": 132, "height": 100}
    observed = [
        (tuple(block["shortfall"][axis] for axis in ("width", "height")),
         tuple(block["excess"][axis] for axis in ("width", "height")),
         block["exact_match"])
        for block in exact["blocks"]
    ]
    assert observed == [
        ((0, 0), (0, 0), True),
        ((1, 1), (0, 0), False),
        ((0, 0), (1, 1), False),
        ((1, 0), (0, 1), False),
    ]
    default = check_trim(document)
    assert default == {**exact, "blocks": [
        {key: value for key, value in block.items() if key not in ("excess", "exact_match")}
        for block in exact["blocks"]
    ]}
    document["target"] = {"basis": "trim", "width": 132, "height": 100}
    assert check_trim(document, exact=True) == {**exact, "target_basis": "trim"}
    document["blocks"] = [{"id": "swapped", "width": 100, "height": 132}]
    assert check_trim(document, exact=True)["blocks"][0]["exact_match"] is False
    assert fixture.read_bytes() == original


@pytest.mark.parametrize(("patch", "path"), [
    ({"target": {"basis": "finished", "width": 128, "height": 96}}, "/target"),
    ({"target": {"basis": "trim", "width": 132, "height": 100, "seam_allowance": 2}}, "/target"),
    ({"blocks": [{"id": "partial", "width": 132}]}, "/blocks/0"),
])
def test_exact_mode_keeps_rejection_and_store_preservation(patch, path, tmp_path, capsys):
    fixture = tmp_path / "invalid.json"
    payload = json.dumps(json.loads(FIXTURE.read_bytes()) | patch).encode()
    fixture.write_bytes(payload)
    store = tmp_path / "unused.sqlite"
    args = ["--store", str(store), "check-trim", str(fixture)]
    assert main(args) == 2
    default = capsys.readouterr().out
    assert main([*args, "--exact"]) == 2
    assert capsys.readouterr().out == default
    assert json.loads(default)["error"]["path"] == path
    assert fixture.read_bytes() == payload and not store.exists()
