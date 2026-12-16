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
