"""Check two resize choices with the matching quilting CLI from this checkout."""

import json
from pathlib import Path
import subprocess
import sys
import tomllib
from tempfile import TemporaryDirectory


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def ceil_div(numerator, denominator):
    return -(-numerator // denominator)


def independently_check(size, evidence, pattern):
    """Check one derived table against the original dimensions and bolt specifications."""
    grid = size["grid"]
    block, panel = pattern["block"], pattern["panel"]
    panel_columns = panel["width"] // block["width"]
    panel_rows = panel["height"] // block["height"]
    columns, rows = grid["columns"], grid["rows"]
    margin_columns, remainder_x = divmod(columns - panel_columns, 2)
    margin_rows, remainder_y = divmod(rows - panel_rows, 2)
    require(not (remainder_x or remainder_y), "The accepted grid must center the panel.")
    blocks = columns * rows - panel_columns * panel_rows
    allowance = pattern["seam_allowance"]
    fabric = pattern["fabrics"][block["fabric_id"]]
    width, length = block["width"] + 2 * allowance, block["height"] + 2 * allowance
    per_strip = fabric["usable_width"] // width
    strips = ceil_div(blocks, per_strip)
    cut_length = strips * length
    increment = fabric["purchase_increment"]
    purchase = ceil_div(cut_length, increment) * increment
    block_cut = next(row for row in evidence["cuts"] if row["piece"] == "block")
    block_strip = next(row for row in evidence["strips"] if row["piece"] == "block")
    block_purchase = next(row for row in evidence["purchases"] if row["fabric_id"] == block["fabric_id"])
    require(evidence["grid"] == grid and evidence["assembly"]["block_count"] == blocks,
            "Grid or assembly count disagrees with the independent calculation.")
    require((block_cut["count"], block_cut["width"], block_cut["length"]) == (blocks, width, length),
            "Cut list disagrees with the independent calculation.")
    require((block_strip["pieces_per_strip"], block_strip["strips"], block_strip["consumed_length"])
            == (per_strip, strips, cut_length), "Strip plan disagrees with the independent calculation.")
    require(block_purchase["length"] == purchase, "Purchase length disagrees with the independent calculation.")
    return {"grid": grid, "margin_blocks_per_side": {"horizontal": margin_columns, "vertical": margin_rows},
            "block_count": blocks, "strips": strips, "unrounded_length_inches": cut_length / 8,
            "purchase_length_inches": purchase / 8, "rounding_added_inches": (purchase - cut_length) / 8}


def run(root):
    launcher = root / "tools/source_cli.py"
    input_path = root / "packages/quilting/examples/valid-original.json"
    fixture = input_path.read_bytes()
    original = json.loads(fixture)
    prefix = [sys.executable, "-I", "-S", "-B", str(launcher), "quilting"]

    with TemporaryDirectory(prefix="quilting-grid-decision-") as directory:
        def cli(*args, exit_code=0):
            call = subprocess.run([*prefix, *map(str, args)], cwd=directory, shell=False, capture_output=True)
            require(call.returncode == exit_code, f"Unexpected exit code {call.returncode}.")
            return json.loads(call.stdout)

        def state(*args, exit_code=0):
            return cli("--store", "quilt.sqlite", *args, exit_code=exit_code)

        capability = cli("capabilities")
        with (root / "packages/quilting/pyproject.toml").open("rb") as source:
            package = tomllib.load(source)["project"]
        require(package["name"] == "agent-domain-quilting" and capability["package"] == package["name"]
                and capability["version"] == package["version"],
                "The quilting CLI and package manifest must agree.")
        base = state("init", input_path, "--operation-id", "init")["revision"]
        initial = state("inspect")
        refused_request = ("propose-grid", base, "small", 5, 4, "--operation-id", "odd-margin")
        refusal = state(*refused_request, exit_code=2)
        error = refusal["error"]
        rejected_grid = {"columns": 5, "rows": 4}
        finding = error["findings"][0]
        require(error["code"] == "grid_invalid" and len(error["findings"]) == 1
                and finding["code"] == "panel_not_centered" and finding["path"] == "/sizes/0/grid"
                and finding["size_id"] == "small" and finding["observed"] == rejected_grid,
                "Expected a proposal-time centering rejection.")
        require(state(*refused_request, exit_code=2) == refusal
                and state("status", "odd-margin")["error"] == error,
                "The same operation ID must replay its saved rejection.")
        require(state("inspect") == initial and initial["selected"] is None,
                "Rejected proposal changed the committed state or selection.")

        proposed = state("propose-grid", base, "small", 6, 4, "--operation-id", "even-margin")
        candidate = proposed["candidate"]
        require(proposed["changed_size"] == "small" and proposed["base"] == base
                and state("inspect") == initial, "Proposal affected the original head.")
        checked = state("validate", candidate, "--operation-id", "validate")
        require(checked["valid"] is True and checked["findings"] == [], "The candidate did not validate.")
        validation = checked["validation"]
        selected = state("select", candidate, validation, "--operation-id", "select")
        require((selected["candidate"], selected["validation"]) == (candidate, validation),
                "The selection did not refer to the candidate and its evidence.")
        commit_args = ("commit", candidate, validation, "--operation-id", "commit")
        committed = state(*commit_args)
        revision = committed["revision"]
        require(committed["parent"] == base and committed["changed_size"] == "small"
                and state(*commit_args) == committed
                and state("status", "commit")["result"] == committed,
                "The commit receipt or its replay differed.")
        kit = state("export", revision, "--operation-id", "export")
        kit_path = Path(directory) / "kit.json"
        kit_path.write_text(json.dumps(kit), encoding="utf-8")
        verified = cli("verify-export", kit_path)
        require(verified["valid"] is True and verified["revision"] == revision
                and verified["artifact"] == kit["artifact"], "The committed export failed its check.")

        final = kit["document"]["pattern"]
        old_small, old_large = original["sizes"]
        new_small, new_large = final["sizes"]
        require(old_large == new_large, "The large size changed.")
        require({k: v for k, v in final.items() if k != "sizes"}
                == {k: v for k, v in original.items() if k != "sizes"}, "Shared pattern fields changed.")
        old_record = state("inspect", base)
        require(old_record["record"]["pattern"] == original and old_record["head"] == revision
                and input_path.read_bytes() == fixture, "The original pattern or prior revision changed.")
        require(proposed["generation"]["after"]["cuts"] == new_small["cuts"],
                "The committed cut list differs from the proposed cut list.")
        before = independently_check(old_small, proposed["generation"]["before"], original)
        after = independently_check(new_small, proposed["generation"]["after"], original)
        require((before["block_count"], after["block_count"]) == (12, 20)
                and (before["purchase_length_inches"], after["purchase_length_inches"]) == (22.5, 36),
                "The fixture no longer demonstrates the reported purchase change.")
        block, panel = original["block"], original["panel"]
        fabric = original["fabrics"][block["fabric_id"]]
        spare = rejected_grid["columns"] - panel["width"] // block["width"]
        require(spare == 3 and spare % 2 == 1, "The rejected grid no longer has an odd margin.")
        return {
            "domain": "quilting",
            "version": capability["version"],
            "rejected": {"command": "propose-grid", "exit": 2, "code": error["code"],
                         "finding": finding["code"], "path": finding["path"], "grid": rejected_grid,
                         "spare_columns": spare, "replayed": True, "head_preserved": True},
            "accepted": {"before": before, "after": after, "validation_passed": True,
                         "commit_replayed": True, "export_verified": True},
            "preserved": {"large_size": True, "fabrics": True, "prior_revision": True, "source_file": True,
                          "center_panel_inches": [panel["width"] / 8, panel["height"] / 8],
                          "seam_allowance_inches": original["seam_allowance"] / 8},
            "block_fabric": {"usable_width_inches": fabric["usable_width"] / 8,
                             "purchase_increment_inches": fabric["purchase_increment"] / 8},
        }


if __name__ == "__main__":
    print(json.dumps(run(Path.cwd()), indent=2, sort_keys=True))
