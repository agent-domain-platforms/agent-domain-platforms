import csv
import io
import json
import zipfile
from pathlib import Path

import pytest

from adp_lighting import gdtf, workflow
from adp_lighting.inputs import MA3_PROFILE, InputError, parse_ma3_patch
from adp_lighting.store import StateError, open_store

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return (EXAMPLES / name).read_bytes()


def report(store, validation):
    artifact = workflow.export(store, validation, review=True)["artifact"]
    return json.loads(store.get(artifact, "artifact")["content"])["report"]


def modify_archive(data, name, transform):
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(buffer, "w") as target:
        for entry in source.namelist():
            content = source.read(entry)
            target.writestr(entry, transform(content) if entry == name else content)
    return buffer.getvalue()


def test_native_csv_review_provenance_explicit_mapping_and_handoff(tmp_path):
    with open_store(tmp_path / "state.sqlite", create=True) as store:
        design = workflow.import_source(store, "design", example("design-with-gdtf.mvr"),
                                        with_gdtf=True)["revision"]
        patch = workflow.import_source(store, "patch", example("patch2pdf-ok.csv"),
                                       profile=MA3_PROFILE)["revision"]
        mapping = example("patch2pdf-mapping.json")
        candidate = workflow.propose(store, design, patch, None, mapping)["candidate"]
        evidence = workflow.validate(store, candidate)
        assert evidence["valid"] and evidence["counts"]["matched"] == 3
        details = report(store, evidence["validation"])
        assert details["patch_source"]["profile"] == MA3_PROFILE
        assert details["patch_source"]["columns"][1] == "fid"
        first = details["matches"][0]
        assert first["patch"]["source"]["line"] == 2
        assert first["patch"]["source"]["cells"]["fid"] == "0101"
        assert first["patch"]["field_id"] == "101" and first["basis"] == "mapping"
        assert first["footprint_check"]["csv_footprint"] is None
        revision = workflow.commit(store, candidate, evidence["validation"])["revision"]
        export = workflow.export(store, revision, review=False)
        handoff = store.get(export["artifact"], "artifact")["content"]
        assert [(row["field_id"], row["universe"], row["address"], row["footprint"])
                for row in csv.DictReader(io.StringIO(handoff))] == [
            ("101", "1", "1", "8"), ("102", "1", "30", "8"), ("103", "2", "1", "16"),
        ]

        for raw, expected in (
            (example("patch2pdf-ok.csv").replace(b"Fixture,102,", b"Fixture,00101,"),
             "duplicate_field_id"),
            (example("patch2pdf-ok.csv").replace(b"Fixture,102,", b"Fixture,999,"),
             "identity_required"),
            (example("patch2pdf-ok.csv").replace(b",Tour16", b",Tour8"), "gdtf_mode_mismatch"),
            (example("patch2pdf-ok.csv").replace(b",DemoFixture,", b",OtherFixture,"),
             "gdtf_fixture_type_mismatch"),
        ):
            updated = workflow.import_source(store, "patch", raw, profile=MA3_PROFILE)["revision"]
            failed = workflow.propose(store, design, updated, revision, mapping)["candidate"]
            validation = workflow.validate(store, failed)
            assert not validation["valid"]
            assert expected in {issue["code"] for issue in report(store, validation["validation"])["issues"]}
            with pytest.raises(StateError, match="blocking issues"):
                workflow.commit(store, failed, validation["validation"])
            assert store.head() == revision


@pytest.mark.parametrize("needle,replacement,reason", [
    (b",false,", b",true,", "single-patch"),
    (b",1.001,", b",1.002,", "must agree"),
    (b",1,001,", b",1,000,", "integer"),
    (b",0101,", b",-,", "integer"),
    (b",Wash,", b",Wash,spare,", "field count"),
])
def test_native_csv_refuses_ambiguous_rows(needle, replacement, reason):
    with pytest.raises(InputError, match=reason):
        parse_ma3_patch(example("patch2pdf-ok.csv").replace(needle, replacement, 1))


def test_native_csv_requires_gdtf_evidence_and_explicit_mapping(tmp_path):
    with open_store(tmp_path / "state.sqlite", create=True) as store:
        plain = workflow.import_source(store, "design", example("design-with-gdtf.mvr"))["revision"]
        patch = workflow.import_source(store, "patch", example("patch2pdf-ok.csv"),
                                       profile=MA3_PROFILE)["revision"]
        for mapping, expected in ((b"{}", "identity_required"),
                                  (example("patch2pdf-mapping.json"), "gdtf_check_required")):
            candidate = workflow.propose(store, plain, patch, None, mapping)["candidate"]
            evidence = workflow.validate(store, candidate)
            assert not evidence["valid"]
            assert expected in {issue["code"] for issue in report(store, evidence["validation"])["issues"]}
            assert store.head() is None


def test_gdtf_hidden_overlap_unknown_mode_and_receipt_replay(tmp_path):
    source = example("design-with-gdtf.mvr")
    unknown = modify_archive(source, "GeneralSceneDescription.xml",
                             lambda xml: xml.replace(b">Tour16<", b">Unknown<"))
    with open_store(tmp_path / "state.sqlite", create=True) as store:
        plain = workflow.import_source(store, "design", source)["revision"]
        checked = workflow.import_source(store, "design", source, with_gdtf=True)["revision"]
        assert plain != checked
        patch = workflow.import_source(store, "patch", example("field-understated.csv"))["revision"]
        old_candidate = workflow.propose(store, plain, patch, None, b"{}")["candidate"]
        assert workflow.validate(store, old_candidate)["valid"]
        ok_patch = workflow.import_source(store, "patch", example("field-ok.csv"))["revision"]
        ok_candidate = workflow.propose(store, checked, ok_patch, None,
                                        example("mapping.json"))["candidate"]
        accepted = workflow.validate(store, ok_candidate)["validation"]
        current = workflow.commit(store, ok_candidate, accepted)["revision"]
        old_csv = workflow.export(store, current, review=False)

        failed = workflow.propose(store, checked, patch, current, b"{}")["candidate"]
        checked_report = workflow.validate(store, failed)
        details = report(store, checked_report["validation"])
        assert not checked_report["valid"]
        conflict = next(issue for issue in details["issues"] if issue["code"] == "address_conflict")
        assert conflict["overlap"] == [7, 8] and conflict["patch_records"] == [2, 3]
        mismatch = next(issue for issue in details["issues"] if issue["code"] == "gdtf_footprint_mismatch")
        assert (mismatch["declared"], mismatch["derived"]) == (4, 8)
        request = {"candidate": failed, "validation": checked_report["validation"]}
        rejected = store.mutate("bad", "commit", request, lambda state: workflow.commit(
            state, failed, checked_report["validation"]
        ))
        assert not rejected["ok"]
        assert store.mutate("bad", "commit", request, None)["replayed"]
        assert store.head() == current and workflow.export(store, current, review=False) == old_csv

        unknown_design = workflow.import_source(store, "design", unknown, with_gdtf=True)["revision"]
        failed = workflow.propose(store, unknown_design, ok_patch, current,
                                  example("mapping.json"))["candidate"]
        evidence = workflow.validate(store, failed)
        issues = report(store, evidence["validation"])["issues"]
        assert not evidence["valid"] and any(issue["code"] == "unknown_gdtf_mode" for issue in issues)


def test_gdtf_archive_single_break_sparse_and_fine_offsets():
    data = example("ADP@DemoFixture.gdtf")
    assert gdtf.inspect(data, "Tour8")["offsets"] == [1, 2, 8]
    assert gdtf.inspect(data, "Tour8")["footprint"] == 8
    assert gdtf.inspect(data, "Tour16")["offsets"] == [1, 15, 16]
    with pytest.raises(InputError, match="Unknown GDTF mode"):
        gdtf.inspect(data, "Made up")


@pytest.mark.parametrize("needle,replacement,reason", [
    (b'Offset="8"', b'DMXBreak="2" Offset="8"', "DMXBreak"),
    (b'Offset="8"', b'DMXBreak="Overwrite" Offset="8"', "DMXBreak"),
    (b'Offset="8"', b'Offset="2"', "duplicate physical"),
    (b'Offset="8"', b'Offset="513"', "integer"),
    (b'</Geometry>', b'<GeometryReference Name="Pixel" /></Geometry>', "geometry references"),
])
def test_gdtf_refuses_unsupported_address_topology(needle, replacement, reason):
    if reason == "geometry references":
        needle = b'<Geometry Name="Base" />'
        replacement = b'<Geometry Name="Base"><GeometryReference Name="Pixel" /></Geometry>'
    data = modify_archive(example("ADP@DemoFixture.gdtf"), "description.xml",
                          lambda xml: xml.replace(needle, replacement, 1))
    with pytest.raises(InputError, match=reason):
        gdtf.inspect(data, "Tour8")
