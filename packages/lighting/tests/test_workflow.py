import csv
import io
import json
import os
import sqlite3
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from adp_lighting import workflow
from adp_lighting.inputs import InputError, parse_mapping, parse_mvr, parse_patch
from adp_lighting.reconcile import compare
from adp_lighting.store import open_store

PACKAGE = Path(__file__).resolve().parents[1]
EXAMPLES = PACKAGE / "examples"


@pytest.fixture(autouse=True)
def source_on_subprocess_path(monkeypatch):
    sources = [str(PACKAGE / "src")]
    if os.environ.get("PYTHONPATH"):
        sources.append(os.environ["PYTHONPATH"])
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(sources))


@pytest.fixture
def cli(tmp_path):
    def run(command, *flags, code=0):
        result = subprocess.run(
            [sys.executable, "-m", "adp_lighting.cli", "--store", str(tmp_path / "store.sqlite"),
             command, *map(str, flags)],
            check=False, capture_output=True, encoding="utf-8",
        )
        assert result.returncode == code, (result.stdout, result.stderr)
        return json.loads(result.stdout)

    return run


def execute_demo(output):
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "run_demo.py"), str(output)],
        check=False, capture_output=True, encoding="utf-8",
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    return json.loads((output / "receipts.json").read_text(encoding="utf-8"))


def propose(cli, design, patch, operation_id, *flags):
    return cli("propose", "--design", design, "--patch", patch,
               "--operation-id", operation_id, *flags)["candidate"]


def validate(cli, candidate, operation_id):
    return cli("validate", "--candidate", candidate, "--operation-id", operation_id)["validation"]


def test_import_patch_explains_exact_profile_mismatch_without_applying_it(cli, tmp_path):
    design = cli("import-mvr", "--file", EXAMPLES / "design.mvr", "--operation-id", "design")["revision"]
    field = EXAMPLES / "field-ok.csv"
    patch = cli("import-patch", "--file", field, "--operation-id", "field")["revision"]
    candidate = propose(cli, design, patch, "propose", "--mapping", EXAMPLES / "mapping.json")
    validation = cli("validate", "--candidate", candidate, "--operation-id", "validate")["validation"]
    rev = cli("commit", "--candidate", candidate, "--validation", validation, "--operation-id", "commit")["revision"]
    artifact = cli("export-csv", "--revision", rev, "--operation-id", "export")["artifact"]
    handoff = tmp_path / "handoff.csv"
    cli("write-artifact", "--artifact", artifact, "--output", handoff)
    original = handoff.read_bytes()

    native = EXAMPLES / "patch2pdf-ok.csv"
    wrong = ("import-patch", "--file", native, "--operation-id", "wrong")
    rejected = cli(*wrong, code=2)
    assert not rejected["ok"] and not rejected["replayed"]
    assert "--profile ma3-patch2pdf-v1" in rejected["error"]
    assert "FID-to-UUID" in rejected["error"] and "--with-gdtf" in rejected["error"]
    assert cli(*wrong, code=2) == {**rejected, "replayed": True}
    reverse = cli("import-patch", "--file", field, "--profile", "ma3-patch2pdf-v1",
                  "--operation-id", "reverse", code=2)
    assert "--profile field-v1" in reverse["error"]

    unsupported = tmp_path / "unsupported.csv"
    unsupported.write_bytes(native.read_bytes().replace(b"isMultipatch", b"multipatch", 1))
    other = cli("import-patch", "--file", unsupported, "--operation-id", "unknown", code=2)
    assert other["error"].startswith("CSV header must be ")
    assert "--profile" not in other["error"]
    accepted = cli("import-patch", "--file", native, "--profile", "ma3-patch2pdf-v1",
                   "--operation-id", "corrected")
    assert accepted["revision"] != patch
    assert cli("status")["head"] == rev and handoff.read_bytes() == original
    assert cli("verify-csv", "--revision", rev, "--file", handoff)["rows"] == 3


def test_suggest_free_slots_is_read_only_and_preserves_handoff(cli, tmp_path):
    path = tmp_path / "store.sqlite"
    with open_store(path, create=True) as store:
        design = workflow.import_source(store, "design", (EXAMPLES / "design-with-gdtf.mvr").read_bytes(),
                                        with_gdtf=True)["revision"]
        field = workflow.import_source(store, "patch", (EXAMPLES / "field-ok.csv").read_bytes())["revision"]
        candidate = workflow.propose(store, design, field, None, (EXAMPLES / "mapping.json").read_bytes())
        checked = workflow.validate(store, candidate["candidate"])
        head = workflow.commit(store, checked["candidate"], checked["validation"])["revision"]
        raw = workflow.import_source(store, "patch", (EXAMPLES / "field-understated.csv").read_bytes())["revision"]
        candidate = workflow.propose(store, design, raw, head, b"{}")
        understated = workflow.validate(store, candidate["candidate"])["validation"]

    artifact = cli("export-csv", "--revision", head, "--operation-id", "handoff")["artifact"]
    handoff = tmp_path / "handoff.csv"
    cli("write-artifact", "--artifact", artifact, "--output", handoff)
    saved = path.read_bytes(), handoff.read_bytes()

    def ask(*source, start=1, width=8, code=0):
        return cli("suggest-free-slots", "--universe", 1, "--start", start, "--width", width,
                   *source, code=code)

    first = ask("--patch", field)
    assert first["candidate"] == [9, 16] and first["reason"] is None
    assert ask("--patch", field) == first
    assert ask("--patch", field, start=505)["candidate"] == [505, 512]
    bounded = ask("--patch", field, start=506)
    assert bounded["candidate"] is None and bounded["reason"] == "universe_boundary"
    full = ask("--patch", field, width=512)
    assert full["candidate"] is None and full["reason"] == "no_contiguous_space"
    assert ask("--patch", raw, width=2)["candidate"] == [5, 6]
    assert ask("--validation", understated, width=2)["candidate"] == [15, 16]
    assert ask("--patch", field, start=0, code=2)["ok"] is False
    assert ask("--patch", field, "--validation", understated, code=2)["ok"] is False
    assert cli("status")["head"] == head
    assert cli("verify-csv", "--revision", head, "--file", handoff)["rows"] == 3
    assert (path.read_bytes(), handoff.read_bytes()) == saved


def test_compare_validations_preserves_handoff_and_slots(cli, tmp_path):
    path = tmp_path / "store.sqlite"
    design_data = (EXAMPLES / "design-with-gdtf.mvr").read_bytes()
    original = (EXAMPLES / "field-understated.csv").read_bytes()
    width_fixed = original.replace(b"Wash,1,1,4", b"Wash,1,1,8")
    repaired = width_fixed.replace(b"Wash,1,7,8", b"Wash,1,9,8")
    dense = width_fixed.replace(b"Profile,2,1,16", b"Profile,1,8,16")
    head = None
    with open_store(path, create=True) as store:
        design = workflow.import_source(store, "design", design_data, with_gdtf=True)["revision"]
        plain = workflow.import_source(store, "design", design_data)["revision"]

        def check(data, *, against=design, mapping=b"{}"):
            patch = workflow.import_source(store, "patch", data)["revision"]
            proposal = workflow.propose(store, against, patch, head, mapping)
            return workflow.validate(store, proposal["candidate"])

        good = check((EXAMPLES / "field-ok.csv").read_bytes(),
                     mapping=(EXAMPLES / "mapping.json").read_bytes())
        head = workflow.commit(store, good["candidate"], good["validation"])["revision"]
        original_ref, width_ref, repaired_ref, dense_ref = [
            check(csv_bytes)["validation"] for csv_bytes in (original, width_fixed, repaired, dense)
        ]
        header, *rows = dense.splitlines()
        reordered = b"\n".join([header, *reversed(rows)]) + b"\n"
        reordered_ref = check(reordered)["validation"]
        incomplete_ref = check(b"\n".join(original.splitlines()[:-1]) + b"\n")["validation"]
        plain_ref = check(original, against=plain)["validation"]

    artifact = cli("export-csv", "--revision", head, "--operation-id", "handoff")["artifact"]
    handoff = tmp_path / "handoff.csv"
    cli("write-artifact", "--artifact", artifact, "--output", handoff)
    original_csv, original_store = handoff.read_bytes(), path.read_bytes()

    def delta(before, after, *, code=0):
        return cli("compare-validations", "--before", before, "--after", after, code=code)

    widths = delta(original_ref, width_ref)
    assert widths == delta(original_ref, width_ref)
    assert widths["before"]["validation"] == original_ref and not widths["after"]["valid"]
    assert widths["footprint_mismatches"]["resolved"] == [{
        "uuid": "bf5dfb87-4cc4-4416-8d26-e54224670201",
        "before": {"declared": 4, "gdtf": 8}, "after": None,
    }]
    overlap = {"universe": 1, "slots": [7, 8]}
    assert widths["address_conflicts"] == {"resolved": [], "persisted": [overlap], "introduced": []}
    shifted = delta(width_ref, repaired_ref)
    assert shifted["after"]["valid"] and shifted["address_conflicts"]["resolved"] == [overlap]
    assert delta(width_ref, dense_ref)["address_conflicts"]["introduced"] == [
        {"universe": 1, "slots": [9, 14]},
    ]
    assert delta(dense_ref, reordered_ref)["address_conflicts"] == {
        "resolved": [], "persisted": [{"universe": 1, "slots": [7, 14]}], "introduced": [],
    }
    assert "same design revision" in delta(original_ref, plain_ref, code=2)["error"]
    assert "footprint checking" in delta(plain_ref, plain_ref, code=2)["error"]
    assert "incomplete" in delta(original_ref, incomplete_ref, code=2)["error"]
    assert cli("status")["head"] == head
    assert cli("verify-csv", "--revision", head, "--file", handoff)["rows"] == 3
    assert handoff.read_bytes() == original_csv and path.read_bytes() == original_store


def test_patch_identity_audit_distinguishes_reuse_swaps_and_address_moves(cli, tmp_path):
    db = tmp_path / "store.sqlite"
    raw = (EXAMPLES / "field-ok.csv").read_bytes()
    swapped = (EXAMPLES / "field-identity-swapped.csv").read_bytes()
    mapping = (EXAMPLES / "mapping.json").read_bytes()
    with open_store(db, create=True) as store:
        design = workflow.import_source(store, "design", (EXAMPLES / "design-with-gdtf.mvr").read_bytes(),
                                        with_gdtf=True)["revision"]
        other_design = workflow.import_source(store, "design", (EXAMPLES / "design.mvr").read_bytes())["revision"]

        def check(data, mapping=b"{}", *, design_ref=design, profile="field-v1"):
            patch = workflow.import_source(store, "patch", data, profile=profile)["revision"]
            candidate = workflow.propose(store, design_ref, patch, store.head(), mapping)["candidate"]
            return workflow.validate(store, candidate)

        baseline = check(raw, mapping)
        revision = workflow.commit(store, baseline["candidate"], baseline["validation"])["revision"]
        exchanged = check(swapped)
        reuse = check(swapped.replace(b"front-02,", b"front-new,"))
        header, *rows = raw.replace(b"Wash,1,30,8", b"Wash,1,31,8").splitlines()
        reordered = check(b"\n".join([header, *reversed(rows)]) + b"\n", mapping)
        invalid = check(raw.replace(b"front-03,", b"front-01,"), mapping)
        other = check(raw, mapping, design_ref=other_design)
        native = check((EXAMPLES / "patch2pdf-ok.csv").read_bytes(),
                       (EXAMPLES / "patch2pdf-mapping.json").read_bytes(), profile="ma3-patch2pdf-v1")

    artifact = cli("export-csv", "--revision", revision, "--operation-id", "identity-export")["artifact"]
    handoff = tmp_path / "identity-handoff.csv"
    cli("write-artifact", "--artifact", artifact, "--output", handoff)
    original_store, original_csv = db.read_bytes(), handoff.read_bytes()
    assert all(report["valid"] for report in (baseline, exchanged, reuse, reordered, other, native))
    assert not invalid["valid"]

    def audit(after, *, code=0, before=baseline):
        return cli("audit-patch-identity", "--before", before["validation"], "--after", after["validation"], code=code)

    findings = audit(exchanged)
    assert audit(exchanged) == findings
    assert findings["design"] == design and findings["profile"] == "field-v1"
    assert findings["before"]["validation"] == baseline["validation"]
    assert findings["after"]["validation"] == exchanged["validation"]
    assert findings["reciprocal_swaps"] == [["front-01", "front-02"]]
    first, second = findings["reassigned"]
    assert [first["field_id"], second["field_id"]] == ["front-01", "front-02"]
    assert first["before"]["fixture_uuid"] == second["after"]["fixture_uuid"]
    assert first["after"]["fixture_uuid"] == second["before"]["fixture_uuid"]
    assert second["before"]["basis"] == "mapping" and first["after"]["basis"] == "uuid"
    assert first["before"]["position_uuid"] and first["before"]["layer_uuid"]
    assert not findings["added_field_ids"] and not findings["removed_field_ids"]
    partial = audit(reuse)
    assert [row["field_id"] for row in partial["reassigned"]] == ["front-01"]
    assert partial["added_field_ids"] == ["front-new"] and partial["removed_field_ids"] == ["front-02"]
    assert not partial["reciprocal_swaps"]
    for same in (audit(reordered), audit(baseline), audit(native, before=native)):
        assert not any(same[key] for key in ("reassigned", "reciprocal_swaps", "added_field_ids", "removed_field_ids"))
    assert "valid reports" in audit(invalid, code=2)["error"]
    assert "same design revision" in audit(other, code=2)["error"]
    assert "same patch profile" in audit(native, code=2)["error"]
    assert "Unknown validation reference" in audit({"validation": "validation:" + "0" * 64}, code=2)["error"]
    assert cli("status")["head"] == revision
    assert cli("verify-csv", "--revision", revision, "--file", handoff)["rows"] == 3
    assert db.read_bytes() == original_store and handoff.read_bytes() == original_csv


def test_explain_overlaps_separates_declared_added_and_unverified_widths(cli, tmp_path):
    inputs = tmp_path / "mixed"
    subprocess.run([sys.executable, str(EXAMPLES / "make_overlap_explanation_fixture.py"), str(inputs)],
                   check=True)
    database = tmp_path / "store.sqlite"
    with open_store(database, create=True) as store:
        def import_file(kind, path, **options):
            return workflow.import_source(store, kind, path.read_bytes(), **options)["revision"]

        def validate_pair(design, patch, mapping=b"{}"):
            candidate = workflow.propose(store, design, patch, store.head(), mapping)["candidate"]
            return workflow.validate(store, candidate)

        clean_design = import_file("design", EXAMPLES / "design-with-gdtf.mvr", with_gdtf=True)
        good_patch = import_file("patch", EXAMPLES / "field-ok.csv")
        good = validate_pair(clean_design, good_patch, (EXAMPLES / "mapping.json").read_bytes())
        head = workflow.commit(store, good["candidate"], good["validation"])["revision"]
        mixed_design = import_file("design", inputs / "design.mvr", with_gdtf=True)
        patch = import_file("patch", inputs / "field.csv")
        mixed = validate_pair(mixed_design, patch)
        plain = validate_pair(import_file("design", inputs / "design.mvr"), patch)
        # Put the unresolved fixture on the witness pair instead of a separate universe.
        changed = (inputs / "field.csv").read_bytes().replace(b"Profile,2,1,16", b"Profile,1,7,16")
        uncertain_patch = workflow.import_source(store, "patch", changed)["revision"]
        uncertain = validate_pair(mixed_design, uncertain_patch)

    artifact = cli("export-csv", "--revision", head, "--operation-id", "prior")["artifact"]
    handoff = tmp_path / "handoff.csv"
    cli("write-artifact", "--artifact", artifact, "--output", handoff)
    saved = handoff.read_bytes()

    def explain(item, *, code=0):
        return cli("explain-overlaps", "--validation", item["validation"], code=code)

    before = database.read_bytes()
    answer = explain(mixed)
    assert answer == explain(mixed)
    assert answer["ok"] and not answer["valid"]
    assert answer["validation"] == mixed["validation"] and answer["design"] == mixed_design and answer["patch"] == patch
    assert answer["conflicts"] == [{
        "universe": 1, "patch_records": [2, 3], "overlap": [3, 8],
        "declared_slots": [3, 4], "gdtf_added_slots": [5, 8], "both_footprints_verified": True,
        "widths": [{"patch_record": 2, "declared": 4, "gdtf": 8}, {"patch_record": 3, "declared": 8, "gdtf": 8}],
    }]
    unknown, = answer["unverified_footprints"]
    assert (unknown["patch_record"], unknown["universe"], unknown["reason"]) == (4, 2, "unknown_gdtf_mode")
    extra = next(item for item in explain(uncertain)["conflicts"] if 4 in item["patch_records"])
    assert extra["declared_slots"] == [7, 10]
    assert extra["gdtf_added_slots"] is None and not extra["both_footprints_verified"]
    assert explain(good)["valid"] and not explain(good)["conflicts"]
    assert "GDTF-checked" in explain(plain, code=2)["error"]
    assert database.read_bytes() == before
    blocked = ("commit", "--candidate", mixed["candidate"], "--validation", mixed["validation"],
               "--operation-id", "blocked-overlap-explanation")
    failure = cli(*blocked, code=2)
    assert cli(*blocked, code=2) == {**failure, "replayed": True}
    assert cli("status")["head"] == head
    assert cli("verify-csv", "--revision", head, "--file", handoff)["rows"] == 3
    assert handoff.read_bytes() == saved


def test_compare_rejects_corrupt_validation_without_writing(cli, tmp_path):
    path = tmp_path / "store.sqlite"
    with open_store(path, create=True) as store:
        design = workflow.import_source(store, "design", (EXAMPLES / "design-with-gdtf.mvr").read_bytes(),
                                        with_gdtf=True)["revision"]
        data = (EXAMPLES / "field-understated.csv").read_bytes()
        validations = []
        for raw in (data, data.replace(b"Wash,1,1,4", b"Wash,1,1,8")):
            patch = workflow.import_source(store, "patch", raw)["revision"]
            candidate = workflow.propose(store, design, patch, None, b"{}")["candidate"]
            validations.append(workflow.validate(store, candidate)["validation"])
        before, after = validations
        body = store.get(after, "validation")
        body["report"]["valid"] = True
        rehashed = store.put("validation", body)

    def compare_refs(right, code=0):
        saved = path.read_bytes()
        result = cli("compare-validations", "--before", before, "--after", right, code=code)
        assert path.read_bytes() == saved
        return result

    control = compare_refs(after)
    assert control["after"]["valid"] is False
    assert control["address_conflicts"]["persisted"] == [{"universe": 1, "slots": [7, 8]}]
    assert "differs from its candidate and inputs" in compare_refs(rehashed, code=2)["error"]
    with sqlite3.connect(path) as db:
        original = db.execute("SELECT body FROM objects WHERE ref=?", (after,)).fetchone()[0]
    missing = json.loads(original)
    del missing["report"]["matches"]
    for payload in (json.dumps(body), json.dumps(missing), "{"):
        with sqlite3.connect(path) as db:
            db.execute("UPDATE objects SET body=? WHERE ref=?", (payload, after))
        assert "does not match its reference" in compare_refs(after, code=2)["error"]
    with sqlite3.connect(path) as db:
        db.execute("UPDATE objects SET body=? WHERE ref=?", (original, after))
    assert compare_refs(after) == control


def test_demo_preserves_head_and_verifies_committed_csv(tmp_path):
    output = tmp_path / "demo"
    receipts = execute_demo(output)
    good = json.loads((output / "review-ok.json").read_text(encoding="utf-8"))["report"]
    blocked = json.loads((output / "review-rejected.json").read_text(encoding="utf-8"))["report"]
    assert good["counts"] == {"design": 3, "patch": 3, "matched": 3}
    assert [(issue["previous"], issue["proposed"]) for issue in good["issues"]
            if issue["code"] == "address_changed"] == [([1, 25], [1, 30])]
    assert {match["basis"] for match in good["matches"]} == {"uuid", "mapping"}
    assert {issue["code"] for issue in blocked["issues"]} >= {
        "duplicate_field_id", "identity_required", "same_design_name",
        "unknown_design_uuid", "address_conflict", "design_fixture_unpaired",
    }
    identity_issue = next(item for item in blocked["issues"] if item["code"] == "identity_required")
    assert identity_issue["candidate_count"] == 2
    assert len(blocked["matches"]) == 1
    assert receipts["retry-commit-ok"]["replayed"] is True
    assert receipts["retry-commit-rejected"]["replayed"] is True
    assert receipts["status"]["head"] == receipts["commit-ok"]["revision"]
    assert receipts["verify-csv"]["rows"] == 3
    with (output / "handoff.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert [(row["position"], row["universe"], row["address"]) for row in rows] == [
        ("Front truss", "1", "1"), ("Front truss", "1", "30"), ("Front truss", "2", "1"),
    ]
    wrong = output / "wrong.csv"
    wrong.write_bytes((output / "handoff.csv").read_bytes().replace(b"front-02", b"front-99"))
    result = subprocess.run(
        [sys.executable, "-m", "adp_lighting.cli", "--store", str(output / "rig.sqlite"),
         "verify-csv", "--revision", receipts["commit-ok"]["revision"], "--file", str(wrong)],
        check=False, capture_output=True, encoding="utf-8",
    )
    assert result.returncode == 2
    assert "record 3 differs" in json.loads(result.stdout)["error"]


def test_stale_and_mismatched_validation_and_id_reuse(cli, tmp_path):
    design = cli("import-mvr", "--file", EXAMPLES / "design.mvr", "--operation-id", "d")["revision"]
    patch = cli("import-patch", "--file", EXAMPLES / "field-ok.csv", "--operation-id", "p")["revision"]
    other = tmp_path / "moved.csv"
    other.write_bytes((EXAMPLES / "field-ok.csv").read_bytes().replace(b",30,8", b",40,8"))
    moved = cli("import-patch", "--file", other, "--operation-id", "p2")["revision"]
    options = ("--mapping", EXAMPLES / "mapping.json")
    first = propose(cli, design, patch, "first", *options)
    second = propose(cli, design, moved, "second", *options)
    first_check = validate(cli, first, "check-1")
    second_check = validate(cli, second, "check-2")
    refused = cli("commit", "--candidate", first, "--validation", second_check,
                  "--operation-id", "unequal", code=2)
    assert "different candidate" in refused["error"]
    assert cli("status", "--operation-id", "unequal")["receipt"]["ok"] is False
    commit = cli("commit", "--candidate", first, "--validation", first_check,
                 "--operation-id", "commit-1")
    stale = cli("commit", "--candidate", second, "--validation", second_check,
                "--operation-id", "stale", code=2)
    assert "Stale" in stale["error"]
    conflict = cli("commit", "--candidate", second, "--validation", second_check,
                   "--operation-id", "commit-1", code=2)
    assert "different request" in conflict["error"]
    assert cli("status")["head"] == commit["revision"]
    rebase = propose(cli, design, moved, "rebase", "--base", commit["revision"], *options)
    recheck = validate(cli, rebase, "new-check")
    new_commit = cli("commit", "--candidate", rebase, "--validation", recheck,
                     "--operation-id", "new-commit")
    assert new_commit["revision"] != commit["revision"]
    old = cli("export-csv", "--revision", commit["revision"], "--operation-id", "old-artifact")
    target = tmp_path / "old.csv"
    for _ in range(2):
        cli("write-artifact", "--artifact", old["artifact"], "--output", target)
    cli("verify-csv", "--revision", commit["revision"], "--file", target)
    previous_bytes = target.read_bytes()
    newer = cli("export-csv", "--revision", new_commit["revision"], "--operation-id", "new-artifact")
    cli("write-artifact", "--artifact", newer["artifact"], "--output", target, code=2)
    assert target.read_bytes() == previous_bytes


def test_concurrent_identical_update_has_one_effect(cli):
    def run(_):
        return cli("import-mvr", "--file", EXAMPLES / "design.mvr", "--operation-id", "same")

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(run, range(2))
    assert a["revision"] == b["revision"]
    assert {a["replayed"], b["replayed"]} == {False, True}


def test_explicit_mapping_cannot_override_uuid_or_create_a_duplicate():
    fixtures = parse_mvr((EXAMPLES / "design.mvr").read_bytes())["fixtures"]
    patch = parse_patch((EXAMPLES / "field-ok.csv").read_bytes())
    report = compare(fixtures, patch, {
        "front-01": fixtures[1]["uuid"], "front-02": fixtures[2]["uuid"],
    })
    assert not report["valid"]
    assert not report["matches"]
    assert {issue["code"] for issue in report["issues"]} >= {
        "conflicting_identity", "multiple_fields_for_fixture",
    }


def test_simple_address_formats_and_unpatched_fixture():
    original = read_scene()
    data = mvr(original.replace(b"<Address break=\"0\">513</Address>", b"", 1))
    fixtures = parse_mvr(data)["fixtures"]
    assert [(row["universe"], row["address"]) for row in fixtures] == [(1, 1), (1, 25), (None, None)]


def read_scene():
    with zipfile.ZipFile(EXAMPLES / "design.mvr") as archive:
        return archive.read("GeneralSceneDescription.xml")


def mvr(xml, extra=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("GeneralSceneDescription.xml", xml)
        if extra:
            archive.writestr(extra, b"unused")
    return stream.getvalue()


@pytest.mark.parametrize("mutation,error", [
    (lambda xml: mvr(xml, "../outside"), "unsafe"),
    (lambda xml: mvr(xml, "generalscenedescription.xml"), "unsafe"),
    (lambda xml: mvr(xml.replace(b"?>", b"?>\n<!DOCTYPE GeneralSceneDescription []>")), "DTD"),
    (lambda xml: mvr(xml.decode().encode("utf-16")), "UTF-8"),
    (lambda xml: mvr(xml.replace(b'verMinor="6"', b'verMinor="5"')), "1.6"),
    (lambda xml: mvr(xml.replace(b"</Address>", b"</Address><Address>2</Address>", 1)), "breaks"),
])
def test_unsupported_or_unsafe_mvr(mutation, error):
    with pytest.raises(InputError, match=error):
        parse_mvr(mutation(read_scene()))


def test_rejects_out_of_bounds_and_formula_cells_and_duplicate_mapping():
    source = (EXAMPLES / "field-ok.csv").read_bytes()
    with pytest.raises(InputError, match="universe boundary"):
        parse_patch(source.replace(b",30,8", b",511,8"))
    with pytest.raises(InputError, match="formula"):
        parse_patch(source.replace(b",Wash,", b",  =1,", 1))
    with pytest.raises(InputError, match="Duplicate mapping"):
        parse_mapping(b'{"front-02":"old","front-02":"new"}')


def test_capability_card_matches_packaged_copy():
    assert (PACKAGE / "capabilities.json").read_bytes() == (
        PACKAGE / "src" / "adp_lighting" / "capabilities.json"
    ).read_bytes()
