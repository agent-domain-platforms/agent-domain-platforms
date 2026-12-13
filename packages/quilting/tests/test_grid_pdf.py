"""Regression checks with hand-calculated grid values and original synthetic PDFs."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pytest

from adp_quilting import QuiltStore, review_pdf, verify_export
from adp_quilting.cli import main
from adp_quilting.contract import QuiltError

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def pattern():
    return json.loads((EXAMPLES / "valid-original.json").read_bytes())


def test_propose_grid_uses_manual_cutting_oracle_and_existing_workflow(tmp_path, pattern):
    store = QuiltStore(tmp_path / "pattern.sqlite")
    base = store.run("init", "init", pattern=pattern)["revision"]
    request = {"base": base, "size_id": "small", "columns": 6, "rows": 4}
    result = store.run("propose-grid", "resize-small", **request)
    candidate = result["candidate"]
    assert store.inspect(candidate)["record"]["generation"] == result["generation"]
    assert store.run("propose-grid", "resize-small", **request) == result
    with pytest.raises(QuiltError, match="new operation ID"):
        store.run("propose-grid", "resize-small", **(request | {"columns": 8}))

    # A two-by-two panel uses four cells. A 40-inch bolt fits four 8.5-inch
    # cuts across. The 6.5-inch strips round in 4.5-inch purchase increments.
    for key, cells, strips, length, purchase in (
        ("before", 16, 3, 156, 180),
        ("after", 24, 5, 260, 288),
    ):
        evidence = result["generation"][key]
        assert evidence["assembly"]["block_count"] == cells - 4
        assert evidence["cuts"][0]["count"] == cells - 4
        assert evidence["cuts"][0]["width"] == 68
        assert evidence["cuts"][0]["length"] == 52
        assert evidence["strips"][0] == {
            "piece": "block", "fabric_id": "blocks", "pieces_per_strip": 4,
            "strips": strips, "consumed_length": length,
        }
        assert evidence["purchases"][0]["length"] == purchase
    assert store.inspect()["ref"] == base and store.inspect()["selected"] is None
    validation = store.run("validate", "validate-grid", candidate=candidate)
    assert validation["valid"]
    selected = {"candidate": candidate, "validation": validation["validation"]}
    with pytest.raises(QuiltError, match="Select this candidate"):
        store.run("commit", "unselected-grid", **selected)
    store.run("select", "select-grid", **selected)
    revision = store.run("commit", "commit-grid", **selected)["revision"]
    assert store.run("propose-grid", "resize-small", **request) == result
    with pytest.raises(QuiltError, match="no longer the current head"):
        store.run("propose-grid", "stale-grid", **request)
    assert store.inspect(base)["record"]["pattern"] == pattern
    artifact = store.run("export", "export-grid", revision=revision)
    assert verify_export(artifact)["valid"]
    updated = artifact["document"]["pattern"]
    assert updated == json.loads((EXAMPLES / "valid-revised.json").read_bytes())
    assert updated["sizes"][1] == pattern["sizes"][1]
    assert all(updated[key] == pattern[key] for key in pattern if key != "sizes")


@pytest.mark.parametrize(("size_id", "columns", "rows", "code"), [
    ("small", 5, 4, "grid_invalid"),
    ("small", 0, 4, "invalid_input"),
    ("small", 4, 4, "no_change"),
    ("medium", 6, 4, "unknown_size"),
])
def test_bad_grid_preserves_state_and_replays_error(tmp_path, pattern, size_id, columns, rows, code):
    store = QuiltStore(tmp_path / "pattern.sqlite")
    base = store.run("init", "init", pattern=pattern)["revision"]
    for _ in range(2):
        with pytest.raises(QuiltError) as rejected:
            store.run("propose-grid", "reject", base=base, size_id=size_id, columns=columns, rows=rows)
        assert rejected.value.record["code"] == code
    assert store.status("reject")["error"]["code"] == code
    assert store.inspect()["ref"] == base and store.inspect()["selected"] is None


def test_pdf_pipe_review_records_exact_source_and_does_not_write(tmp_path, capsys):
    pytest.importorskip("pypdf")
    pdf = EXAMPLES / "cuts-pipe.pdf"
    db = tmp_path / "unused.sqlite"
    source = pdf.read_bytes()
    args = ["--store", str(db), "review-pdf", str(pdf), str(EXAMPLES / "valid-original.json")]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == report
    assert not db.exists() and pdf.read_bytes() == source
    assert report["pdf_sha256"] == sha256(source).hexdigest()
    assert report["requires_review"] and report["missing_rows"] == []
    assert [row["status"] for row in report["rows"]] == ["match"] * 4
    block = report["rows"][0]
    assert block["source"]["page"] == 1 and block["source"]["line"] > 1
    assert block["source"]["text"].strip() == "small | block | blocks | 12 | 8 1/2 | 6.5"
    assert block["observed"] == {"fabric_id": "blocks", "count": 12, "width": 68, "length": 52}


def test_pdf_columns_with_ambiguous_pages_and_count_mismatch(pattern):
    pytest.importorskip("pypdf")
    report = review_pdf((EXAMPLES / "cuts-columns.pdf").read_bytes(), pattern)
    first = report["rows"][0]
    assert first["status"] == "mismatch"
    assert first["layout"] == "columns" and first["source"]["page"] == 1
    assert first["differences"] == [{"field": "count", "expected": 12, "observed": 11}]
    assert [row["source"]["page"] for row in report["rows"][:4]] == [1, 1, 2, 2]
    held = [row for row in report["rows"] if row["status"] == "held"]
    assert [(row["source"]["page"], row["code"]) for row in held] == [
        (3, "header_or_size_unresolved"), (4, "unit_unresolved"), (5, "header_unresolved"),
    ]
    assert all(row["source"]["text"] and "observed" not in row for row in held)


def test_pdf_without_text_is_held_and_invalid_file_is_rejected(pattern):
    pypdf = pytest.importorskip("pypdf")
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    stream = BytesIO()
    writer.write(stream)
    report = review_pdf(stream.getvalue(), pattern)
    assert report["rows"] == [{"status": "held", "code": "no_text_layer", "source": {"page": 1}}]
    assert len(report["missing_rows"]) == 4
    with pytest.raises(QuiltError) as invalid:
        review_pdf(b"not a PDF", pattern)
    assert invalid.value.record["code"] == "invalid_pdf"


def test_duplicate_pdf_rows_are_held(pattern):
    pypdf = pytest.importorskip("pypdf")
    writer = pypdf.PdfWriter()
    page = pypdf.PdfReader(EXAMPLES / "cuts-pipe.pdf").pages[0]
    writer.add_page(page)
    writer.add_page(page)
    stream = BytesIO()
    writer.write(stream)
    report = review_pdf(stream.getvalue(), pattern)
    assert len(report["rows"]) == 8
    assert all(row["status"] == "held" and row["code"] == "duplicate_row" for row in report["rows"])
    assert len(report["missing_rows"]) == 4
