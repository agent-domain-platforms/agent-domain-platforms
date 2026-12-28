import json
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "examples/check-qst-template.py"


def run(*args):
    return subprocess.run([sys.executable, "-I", "-S", "-B", str(SCRIPT), *args], capture_output=True)


@pytest.fixture(scope="module")
def demo():
    result = run("--demo")
    assert result.returncode == 0
    report = json.loads(result.stdout)
    document = report.pop("input")
    assert report == {"status": "dimensional_candidate", "fits_as_measured": True, "quarter_turn_only": False}
    assert document["finished_block_side"] == 72 and document["finished_cell_side"] == 24
    return document


@pytest.mark.parametrize(("width", "height", "fits", "turn_only"), [
    (32, 28, True, False),
    (28, 32, False, True),
    (31, 28, False, False),
    (32, 27, False, False),
])
def test_fixed_direction_and_exact_boundary(demo, tmp_path, width, height, fits, turn_only):
    path = tmp_path / "measured.json"
    original = json.dumps({**demo, "usable_scrap": {"width": width, "height": height}}).encode()
    path.write_bytes(original)
    result = run(path)
    assert result.returncode == (0 if fits else 2)
    assert json.loads(result.stdout) == {
        "status": "dimensional_candidate" if fits else "review_required",
        "fits_as_measured": fits,
        "quarter_turn_only": turn_only,
    }
    assert run(path).stdout == result.stdout
    assert path.read_bytes() == original


@pytest.mark.parametrize(("key", "value"), [
    ("finished_block_side", 71),
    ("finished_cell_side", 25),
    ("template.seams_included", None),
    ("template.extra_margin_included", False),
    ("template.width", 0),
    ("usable_scrap.height", -1),
    ("usable_scrap.width", True),
    ("finished_cell_side", 24.5),
    ("template.height", 2**53),
    ("orientation", "unknown"),
])
def test_unverified_or_invalid_measurements_give_no_fit_decision(demo, tmp_path, key, value):
    document = json.loads(json.dumps(demo))
    group, _, field = key.rpartition(".")
    target = document[group] if group else document
    if value is None:
        del target[field]
    else:
        target[field] = value
    path = tmp_path / "invalid.json"
    original = json.dumps(document).encode()
    path.write_bytes(original)
    result = run(path)
    assert result.returncode == 2
    report = json.loads(result.stdout)
    assert set(report) == {"status", "reason"} and report["status"] == "review_required"
    assert path.read_bytes() == original
