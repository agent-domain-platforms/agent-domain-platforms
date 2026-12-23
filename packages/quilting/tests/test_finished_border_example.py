import json
from pathlib import Path
import subprocess
import sys

import pytest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def run_example(path):
    return subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(EXAMPLES / "check-finished-border.py"), str(path)],
        capture_output=True, check=False,
    )


def test_finished_border_keeps_original_and_reports_equal_sides(tmp_path):
    fixture = tmp_path / "finished.json"
    original = (EXAMPLES / "finished-border.json").read_bytes()
    fixture.write_bytes(original)
    result = run_example(fixture)
    assert result.returncode == 0
    assert json.loads(result.stdout) == {
        "status": "calculated",
        "units": "eighth-inch",
        "basis": "finished",
        "added": {"width": 128, "height": 136},
        "per_side": {"left": 64, "right": 64, "top": 68, "bottom": 68},
    }
    assert run_example(fixture).stdout == result.stdout
    assert fixture.read_bytes() == original
    assert list(tmp_path.iterdir()) == [fixture]


@pytest.mark.parametrize(("override", "reason"), [
    ({"target": {"width": 479, "height": 712}}, "require reducing the top"),
    ({"target": {"width": 608, "height": 711}}, "cannot split equally"),
    ({"basis": "cut"}, "explicit finished dimensions"),
    ({"units": None}, "integer eighth-inches"),
    ({"orientation": "rotate"}, "same fixed orientation"),
    ({"top": {"width": 480}}, "both finished width and height"),
])
def test_finished_border_holds_ambiguous_or_impossible_requests(tmp_path, override, reason):
    fixture = tmp_path / "finished.json"
    document = json.loads((EXAMPLES / "finished-border.json").read_bytes())
    original = json.dumps(document | override).encode()
    fixture.write_bytes(original)
    result = run_example(fixture)
    assert result.returncode == 2
    error = json.loads(result.stdout)
    assert set(error) == {"status", "reason"} and error["status"] == "review_required"
    assert reason in error["reason"]
    assert fixture.read_bytes() == original
