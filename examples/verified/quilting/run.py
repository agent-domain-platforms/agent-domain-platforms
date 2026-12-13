"""Run the published quilting example with a local binary or source launcher."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib


class WorkflowError(Exception):
    """An input or result failed a workflow check."""


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("expected an absolute path")
    return path


def read_json(path):
    return json.loads(path.read_bytes())


def run(package, out, cli, source_cli=None):
    if source_cli is not None:
        if not source_cli.is_file():
            raise WorkflowError("The source CLI launcher must be a file.")
        cli_prefix = [sys.executable, "-I", "-S", "-B", str(source_cli), "quilting"]
    else:
        if not cli.is_file():
            raise WorkflowError("The installed CLI must be a file.")
        cli_prefix = [str(cli)]
    version = tomllib.loads((package / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    original_file = package / "examples/valid-original.json"
    wrong_file = package / "examples/wrong-yardage.json"
    original = read_json(original_file)
    if not wrong_file.is_file():
        raise WorkflowError("The wrong-yardage fixture is missing.")
    try:
        out.mkdir()
    except FileExistsError as exc:
        raise WorkflowError("The output path already exists.") from exc

    checks = {}
    artifacts = []
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    database = "quilt.sqlite"

    def check(name, condition):
        if not condition:
            raise WorkflowError(f"Result check failed: {name}")
        checks[name] = True

    def invoke(*args, state=False, artifact=None):
        argv = cli_prefix.copy()
        if state:
            argv.extend(("--store", database))
        argv.extend(map(str, args))
        result = subprocess.run(argv, cwd=out, env=env, capture_output=True, shell=False, timeout=60)
        if result.returncode != 0:
            raise WorkflowError(f"{args[0]} returned exit code {result.returncode}.")
        payload = json.loads(result.stdout)
        if not isinstance(payload, dict) or "error" in payload:
            raise WorkflowError(f"{args[0]} did not return a result object.")
        if artifact is not None:
            (out / artifact).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            artifacts.append(artifact)
        return payload

    capabilities = invoke("capabilities")
    check("installed_version_matches_package", capabilities["domain"] == "quilting-patterns"
          and capabilities["version"] == version)
    normal = invoke("audit", original_file, artifact="audit-original.json")
    check("original_audit_passed", normal["valid"] is True and normal["findings"] == [])
    wrong = invoke("audit", wrong_file, artifact="audit-wrong-yardage.json")
    check("wrong_yardage_flagged", wrong["valid"] is False and wrong["findings"] == [{
        "code": "value_mismatch", "size_id": "small", "path": "/sizes/0/purchases/0/length",
        "observed": 144, "expected": 180,
    }])

    base = invoke("init", original_file, "--operation-id", "init", state=True)["revision"]
    candidate = invoke("propose-grid", base, "small", 6, 4, "--operation-id", "resize",
                       state=True, artifact="candidate.json")
    check("only_small_size_proposed", (candidate["base"], candidate["changed_size"]) == (base, "small"))
    rows = candidate["generation"]
    observed = {}
    for stage, columns, blocks, strips, purchase in (
        ("before", 4, 12, 3, 180), ("after", 6, 20, 5, 288),
    ):
        row = rows[stage]
        block_purchase = next(item for item in row["purchases"] if item["fabric_id"] == "blocks")
        block_strip = next(item for item in row["strips"] if item["piece"] == "block")
        check(f"{stage}_matches_cutting_calculation",
              row["grid"] == {"columns": columns, "rows": 4}
              and row["assembly"]["block_count"] == blocks
              and block_strip["strips"] == strips and block_strip["pieces_per_strip"] == 4
              and block_purchase["length"] == purchase)
        observed[stage] = {"size": "small", "grid": row["grid"], "blocks": row["assembly"]["block_count"],
                           "fabric_purchase_inches": block_purchase["length"] / 8}
    observed["before"]["incorrect_purchase_inches"] = wrong["findings"][0]["observed"] / 8

    validated = invoke("validate", candidate["candidate"], "--operation-id", "validate", state=True)
    check("candidate_validated", validated["valid"] is True and validated["findings"] == [])
    selection = (candidate["candidate"], validated["validation"])
    selected = invoke("select", *selection, "--operation-id", "select", state=True)
    check("candidate_selected", (selected["candidate"], selected["validation"]) == selection)
    commit = invoke("commit", *selection, "--operation-id", "commit", state=True)
    check("small_size_committed", (commit["parent"], commit["changed_size"]) == (base, "small"))
    kit = invoke("export", commit["revision"], "--operation-id", "export", state=True, artifact="kit.json")
    checked_kit = invoke("verify-export", "kit.json", artifact="verified-kit.json")
    check("export_verified", checked_kit["valid"] is True and checked_kit["revision"] == commit["revision"]
          and checked_kit["artifact"] == kit["artifact"])

    final = kit["document"]["pattern"]
    old_sizes = {size["id"]: size for size in original["sizes"]}
    new_sizes = {size["id"]: size for size in final["sizes"]}
    check("large_size_unchanged", old_sizes.keys() == new_sizes.keys() and old_sizes["large"] == new_sizes["large"])
    check("shared_pattern_fields_unchanged",
          {k: v for k, v in original.items() if k != "sizes"} == {k: v for k, v in final.items() if k != "sizes"})
    check("committed_small_size_matches_candidate",
          new_sizes["small"] == {k: v for k, v in rows["after"].items() if k != "strips"})
    exported_tables = {table["size_id"]: table for table in kit["document"]["tables"]}
    expected_cut = {"size_id": "small", "piece": "block", "fabric_id": "blocks",
                    "count": 20, "width": 68, "length": 52}
    normal_tables = {table["size_id"]: table for table in normal["tables"]}
    check("committed_cutting_list_checked", expected_cut in exported_tables["small"]["cuts"]
          and exported_tables["small"]["cuts"] == rows["after"]["cuts"]
          and exported_tables["large"] == normal_tables["large"])
    historical = invoke("inspect", base, state=True)
    check("original_revision_preserved", historical["record"]["pattern"] == original
          and historical["head"] == commit["revision"])
    return {"domain": "quilting", "version": version, "ok": True, **observed,
            "checks": checks, "artifacts": artifacts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=absolute_path)
    parser.add_argument("--out", required=True, type=absolute_path)
    cli_mode = parser.add_mutually_exclusive_group(required=True)
    cli_mode.add_argument("--cli", type=absolute_path, help="absolute path to the installed CLI binary")
    cli_mode.add_argument("--source-cli", type=absolute_path, help="absolute path to tools/source_cli.py")
    args = parser.parse_args()
    try:
        outcome = run(args.package, args.out, args.cli, args.source_cli)
    except WorkflowError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration, subprocess.SubprocessError):
        print("Unable to read the inputs, run the CLI, or interpret its results.", file=sys.stderr)
        return 1
    print(json.dumps(outcome, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
