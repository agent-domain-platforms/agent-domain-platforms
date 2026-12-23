from copy import deepcopy
import json
from pathlib import Path
import runpy

import pytest

from adp_quilting.contract import QuiltError


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
check_width = runpy.run_path(str(EXAMPLES / "check-symmetric-width.py"))["check_width"]


def test_symmetric_growth_at_finished_width_boundary():
    pattern = json.loads((EXAMPLES / "valid-original.json").read_bytes())
    original = deepcopy(pattern)
    over_cap = check_width(pattern, "small", 383)
    exact = check_width(pattern, "small", 384)
    assert over_cap == {
        "status": "over_cap", "units": "eighth-inch", "size_id": "small",
        "max_finished_width": 383, "minimum_finished_width": 384, "shortfall": 1,
        "minimum_wider_grid": {"columns": 6, "rows": 4}, "fixed_panel": original["panel"],
    }
    assert exact == {**over_cap, "status": "within_cap", "max_finished_width": 384, "shortfall": 0}
    assert check_width(pattern, "small", 383) == over_cap
    assert pattern == original


def test_width_cap_requires_an_audited_grid_and_an_integer_limit():
    pattern = json.loads((EXAMPLES / "valid-original.json").read_bytes())
    with pytest.raises(QuiltError) as error:
        check_width(pattern, "small", 383.5)
    assert error.value.record["path"] == "/max_finished_width"
    pattern["sizes"][0]["grid"]["columns"] = 5
    with pytest.raises(QuiltError) as error:
        check_width(pattern, "small", 384)
    assert error.value.record["path"] == "/pattern"
