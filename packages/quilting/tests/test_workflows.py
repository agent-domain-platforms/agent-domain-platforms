from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path

import pytest

from adp_quilting import QuiltStore, audit, verify_export
from adp_quilting.cli import main
from adp_quilting.contract import QuiltError, digest, ref

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("name", "blocks", "purchase"), [
    ("valid-original", 12, 180),
    ("valid-revised", 20, 288),
])
def test_clean_tables(name, blocks, purchase):
    report = audit(example(name))
    assert report["valid"]
    assert report["findings"] == []
    small, large = report["tables"]
    assert small["assembly"]["block_count"] == blocks
    assert small["cuts"][0] == {
        "size_id": "small", "piece": "block", "fabric_id": "blocks",
        "count": blocks, "width": 68, "length": 52,
    }
    assert small["purchases"][0]["length"] == purchase
    assert large["assembly"]["block_count"] == 32
    assert large["purchases"][0]["length"] == 432


@pytest.mark.parametrize(("name", "code", "path", "expected", "observed"), [
    ("wrong-count", "value_mismatch", "/sizes/0/cuts/0/count", 12, 11),
    ("wrong-yardage", "value_mismatch", "/sizes/0/purchases/0/length", 180, 144),
    ("wrong-size", "size_mismatch", "/sizes/0/cuts/0/size_id", "small", "large"),
])
def test_seeded_errors_point_to_source_rows(name, code, path, expected, observed):
    report = audit(example(name))
    assert not report["valid"]
    assert report["findings"] == [{
        "code": code, "path": path, "size_id": "small",
        "expected": expected, "observed": observed,
    }]


def test_panel_constraints_and_usable_width():
    pattern = example("valid-original")
    pattern["sizes"][0]["grid"]["columns"] = 5
    pattern["fabrics"]["center"]["usable_width"] = 131
    report = audit(pattern)
    assert [item["code"] for item in report["findings"]] == ["panel_not_centered", "cut_exceeds_usable_width"]
    assert report["findings"][0]["size_id"] == "small"
    assert report["findings"][1]["expected"] == 132
    assert report["tables"][0]["size_id"] == "large"
    assert [row["fabric_id"] for row in report["tables"][0]["purchases"]] == ["blocks"]

    pattern["seam_allowance"] = 3
    with pytest.raises(QuiltError) as error:
        audit(pattern)
    assert error.value.record["path"] == "/seam_allowance"


def test_shared_fabric_rounds_after_summing_independent_strips():
    pattern = example("valid-original")
    pattern["panel"]["fabric_id"] = "blocks"
    for size, expected in zip(pattern["sizes"], (288, 540), strict=True):
        size["cuts"][1]["fabric_id"] = "blocks"
        size["purchases"] = [{"size_id": size["id"], "fabric_id": "blocks", "length": expected}]
    report = audit(pattern)
    assert report["valid"]
    assert [entry["consumed_length"] for entry in report["tables"][0]["strips"]] == [156, 100]


def propose_and_validate(store, base, size, label):
    candidate = store.run("propose", f"propose-{label}", base=base, size=size)["candidate"]
    return candidate, store.run("validate", f"audit-{label}", candidate=candidate)


def test_revision_workflow_retry_stale_evidence_and_verified_export(tmp_path):
    store = QuiltStore(tmp_path / "quilt.sqlite")
    original = example("valid-original")
    base = store.run("init", "init", pattern=original)["revision"]
    invalid_candidate, failed = propose_and_validate(store, base, example("wrong-count")["sizes"][0], "bad")
    assert not failed["valid"]
    bad_selection = {"candidate": invalid_candidate, "validation": failed["validation"]}
    for _ in range(2):
        with pytest.raises(QuiltError) as error:
            store.run("select", "select-bad", **bad_selection)
        assert error.value.record["code"] == "validation_failed"
    assert store.status("select-bad")["error"]["code"] == "validation_failed"
    assert store.inspect()["ref"] == base
    assert store.inspect()["selected"] is None

    candidate, good = propose_and_validate(store, base, example("resize-small"), "resize")
    selection = {"candidate": candidate, "validation": good["validation"]}
    with pytest.raises(QuiltError, match="match the candidate"):
        store.run("select", "wrong-evidence", candidate=candidate, validation=failed["validation"])
    with pytest.raises(QuiltError, match="Select this candidate"):
        store.run("commit", "before-selection", **selection)
    store.run("select", "select-resize", **selection)
    committed = store.run("commit", "commit-resize", **selection)
    assert store.run("commit", "commit-resize", **selection) == committed
    assert store.status("commit-resize")["result"] == committed
    with pytest.raises(QuiltError, match="new operation ID"):
        store.run("commit", "commit-resize", **bad_selection)
    with pytest.raises(QuiltError, match="no longer the current head"):
        store.run("select", "select-stale", **selection)

    revision = committed["revision"]
    record = store.inspect(revision)["record"]
    assert record["parent"] == base
    assert record["candidate"] == candidate
    assert record["validation"] == good["validation"]
    assert record["pattern"] == example("valid-revised")
    assert record["pattern"]["sizes"][1] == original["sizes"][1]
    assert record["pattern"]["panel"] == original["panel"]
    assert record["pattern"]["seam_allowance"] == original["seam_allowance"]
    assert store.inspect(base)["record"]["pattern"] == original

    exported = store.run("export", "export", revision=revision)
    assert store.run("export", "export", revision=revision) == exported
    assert store.inspect(exported["artifact"])["record"] == exported
    assert verify_export(exported)["valid"]

    tampered = deepcopy(exported)
    tampered["document"]["tables"][0]["cuts"][0]["count"] += 1
    tampered["artifact"] = ref("artifact", tampered["document"])
    tampered["sha256"] = digest(tampered["document"])
    with pytest.raises(QuiltError, match="differ from the recomputed tables"):
        verify_export(tampered)


def test_concurrent_commit_retries_return_one_revision(tmp_path):
    store = QuiltStore(tmp_path / "quilt.sqlite")
    base = store.run("init", "init", pattern=example("valid-original"))["revision"]
    candidate, good = propose_and_validate(store, base, example("resize-small"), "resize")
    selection = {"candidate": candidate, "validation": good["validation"]}
    store.run("select", "select-resize", **selection)

    def commit():
        return store.run("commit", "commit-once", **selection)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(commit), pool.submit(commit)
        assert first.result() == second.result()
        assert store.inspect()["ref"] == first.result()["revision"]


def test_cli_returns_json_and_rejects_unsupported_input(tmp_path, capsys):
    def call(*args, code=0):
        assert main(list(args)) == code
        return json.loads(capsys.readouterr().out)

    assert call("capabilities") == json.loads((ROOT / "capabilities.json").read_text(encoding="utf-8"))
    assert call("audit", str(EXAMPLES / "wrong-count.json"))["valid"] is False
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"seam_allowance":2,"seam_allowance":3}', encoding="utf-8")
    error = call("audit", str(duplicate), code=2)["error"]
    assert error["code"] == "invalid_input"
    assert "Duplicate JSON field" in error["detail"]
    assert call("audit", code=2)["error"]["code"] == "invalid_arguments"
