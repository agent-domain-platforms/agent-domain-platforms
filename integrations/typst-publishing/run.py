# SPDX-License-Identifier: Apache-2.0
"""Generate a catalog edition and insert it into a separate Typst document."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
from importlib.metadata import version

from PIL import ImageChops, ImageStat
import pypdfium2


HERE = Path(__file__).resolve().parent
TASK = HERE.parents[1] / "packages/publishing/examples/slot-swap-task.json"
FONT_HASH = "194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def readback(source, publication, revision):
    with pypdfium2.PdfDocument(source) as original, pypdfium2.PdfDocument(publication) as combined:
        require(len(original) == 1 and len(combined) == 2, "Unexpected page count")
        cover = combined[0].get_textpage()
        normalized = "".join(cover.get_text_range().split())
        require(revision in normalized, "Typst cover does not identify the edition")
        source_page, insert_page = original[0], combined[1]
        size = list(insert_page.get_size())
        require(all(abs(x - y) < 0.05 for x, y in zip(source_page.get_size(), size)),
                "Typst insert changed page size")
        source_bitmap = source_page.render(scale=2)
        insert_bitmap = insert_page.render(scale=2)
        try:
            a, b = (bitmap.to_pil().convert("RGB") for bitmap in (source_bitmap, insert_bitmap))
            rmse = max(ImageStat.Stat(ImageChops.difference(a, b)).rms)
            require(rmse < 3, f"Catalog page changed during Typst composition (RMSE {rmse})")
        finally:
            source_bitmap.close()
            insert_bitmap.close()
    return {"pages": 2, "insert_page": 2, "insert_size_pt": size,
            "pdfium_render_scale": 2, "max_rgb_channel_rmse": round(rmse, 6)}


def run(out):
    cli = shutil.which("adp-publishing")
    typst = os.environ.get("ADP_TYPST") or shutil.which("typst")
    fonts = Path(os.environ["ADP_FONT_DIR"]).resolve()
    require(cli and typst, "Put the installed adp-publishing and Typst executables on PATH")
    require(json.loads(subprocess.check_output([cli, "--version"]))["version"] == "0.1.0a6",
            "This recipe requires agent-domain-publishing 0.1.0a6")
    typst_version = subprocess.check_output([typst, "--version"], text=True).strip()
    require(typst_version.split()[1] == "0.15.1", f"Unsupported runtime: {typst_version}")
    require(sha256(fonts / "NotoSansKR.ttf") == FONT_HASH, "Font does not match the approved hash")
    task = json.loads(TASK.read_text(encoding="utf-8"))["input"]["approved_sku_a"]
    out.mkdir()
    state = out / "state"

    def command(name, error=None, **request):
        result = subprocess.run([cli, "--state", str(state), name, "--request", "-"],
                                input=json.dumps(request).encode("utf-8"), capture_output=True)
        response = json.loads(result.stdout)
        if error:
            require(result.returncode == 1 and response.get("error", {}).get("code") == error,
                    f"Expected {error} from {name}: {response}")
        else:
            require(result.returncode == 0 and response.get("ok") is True, f"{name}: {response}")
        return response

    initial = command("init", operation_id="init", example=True)
    preferred = command("patch", operation_id="preferred", base_revision_id=initial["revision_id"],
                        changes=[{"sku": "SKU-A", "field": field, "value": value} for field, value in (
                            ("name", task["name"]), ("description", task["description"]["preferred"]),
                            ("image", task["image"]))])
    swapped = command("swap-slots", operation_id="swap", base_candidate_id=preferred["candidate_id"],
                      slot_ids=["card-A", "card-B"])
    rejected = command("validate", operation_id="preferred-fit", candidate_id=swapped["candidate_id"])
    require(rejected["passed"] is False and any(
        item["code"] == "DESCRIPTION_OVERFLOW" and item["sku"] == "SKU-A"
        and item["slot_id"] == "card-B" for item in rejected["diagnostics"]
    ), "Expected preferred description to overflow in card-B")
    command("commit", "VALIDATION_FAILED", operation_id="reject-preferred",
            candidate_id=swapped["candidate_id"], validation_id=rejected["validation_id"])
    head = command("inspect")
    require((head["head_revision_id"], head["artifact_id"]) ==
            (initial["revision_id"], initial["artifact_id"]), "Rejection changed the head")

    fallback = task["description"]["fallback_if_preferred_does_not_fit"]
    final = command("patch", operation_id="fallback", base_candidate_id=swapped["candidate_id"],
                    changes=[{"sku": "SKU-A", "field": "description", "value": fallback}])
    validation = command("validate", operation_id="fallback-fit", candidate_id=final["candidate_id"])
    require(validation["passed"], f"Approved fallback failed checks: {validation['diagnostics']}")
    commit_request = {"operation_id": "commit", "candidate_id": final["candidate_id"],
                      "validation_id": validation["validation_id"]}
    edition = command("commit", **commit_request)
    require(command("status", operation_id="commit")["receipt"] == edition
            and command("commit", **commit_request) == edition
            and command("inspect")["head_revision_id"] == edition["revision_id"],
            "Commit recovery changed the head or receipt")

    expected_a = {**initial["data"]["products"][0], "name": task["name"],
                  "image": task["image"], "description": fallback}
    require(edition["data"]["products"] == [expected_a, initial["data"]["products"][1]]
            and edition["slot_assignments"] == {"card-A": "SKU-B", "card-B": "SKU-A"},
            "Unexpected field or slot changes")
    export = command("export", operation_id="export", revision_id=edition["revision_id"])
    catalog = out / "catalog.pdf"
    shutil.copyfile(export["path"], catalog)
    require(edition["artifact_id"] == validation["artifact_id"] == export["artifact_id"]
            and sha256(catalog) == export["sha256"], "Published artifact does not match validation")

    refs = {key: edition[key] for key in ("revision_id", "artifact_id", "validation_id")}
    manifest = {**refs, "sha256": export["sha256"]}
    write_json(out / "edition.json", manifest)
    package_path = out / "typst-packages"
    shutil.copytree(HERE / "typst-package", package_path / "local/adp-catalog-insert/0.1.0")
    shutil.copyfile(HERE / "publication.typ", out / "publication.typ")
    publication = out / "publication.pdf"
    subprocess.run([typst, "compile", "--package-path", str(package_path),
                    "--font-path", str(fonts), "--ignore-system-fonts", "--ignore-embedded-fonts",
                    "--creation-timestamp", "0", str(out / "publication.typ"), str(publication)], check=True)
    checks = readback(catalog, publication, edition["revision_id"])
    evidence = {
        "publishing_version": "0.1.0a6", "typst_version": typst_version,
        "python": platform.python_version(), "pypdfium2": version("pypdfium2"),
        "pillow": version("Pillow"), "font_sha256": FONT_HASH,
        "rejected_commit": "VALIDATION_FAILED", "rejection_preserved_head": True,
        "exact_commit_retry_matched": True, "slot_assignments": edition["slot_assignments"],
        "edition": manifest, "typst_publication_sha256": sha256(publication), "readback": checks,
    }
    write_json(out / "evidence.json", evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A fresh directory with an existing parent")
    run(parser.parse_args().output.resolve())
