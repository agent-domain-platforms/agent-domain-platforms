"""Check accepted synthetic label PDF bytes with PyMuPDF and ZXing-C++."""
import hashlib
import json
import math
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pymupdf
import zxingcpp
from PIL import Image

PT_PER_MM = 72 / 25.4


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_pdf(path, spec):
    with pymupdf.open(path) as document:
        require(len(document) == 1, "Expected a single PDF page")
        page = document[0]
        require(all(math.isclose(observed / PT_PER_MM, expected, abs_tol=0.01)
                    for observed, expected in zip((page.rect.width, page.rect.height), spec["canvas_mm"])),
                "PDF page size differs from the approved canvas")
        spans = [span for block in page.get_text("dict")["blocks"] if block["type"] == 0
                 for line in block["lines"] for span in line["spans"]]
        x0, y0, x1, y1 = spec["cut"]["expected_bbox_mm"]
        inset = spec["safe_inset_mm"]
        safe = pymupdf.Rect(*(value * PT_PER_MM for value in
                              (x0 + inset, y0 + inset, x1 - inset, y1 - inset)))
        text_results = {}
        for expected in spec["copy"]:
            matches = [span for span in spans if span["text"] == expected["expected"]]
            require(len(matches) == 1, f"Expected one PDF text span for {expected['id']}")
            span = matches[0]
            require(safe.contains(pymupdf.Rect(span["bbox"])), f"Unsafe span {expected['id']}")
            require(span["font"] == "Helvetica", f"Unexpected font on {expected['id']}")
            size_mm = span["size"] / PT_PER_MM
            require(size_mm + 0.001 >= expected.get("min_font_size_mm", 0),
                    f"Font below approved floor for {expected['id']}")
            text_results[expected["id"]] = {
                "text": span["text"], "size_mm": round(size_mm, 3),
                "origin_mm": [round(value / PT_PER_MM, 3) for value in span["origin"]],
                "span_bbox_mm": [round(value / PT_PER_MM, 3) for value in span["bbox"]],
            }
        require(text_results["product"]["origin_mm"] == [33.0, 28.0],
                "Product name moved away from its approved anchor")
        barcode = spec["barcode"]
        clip = pymupdf.Rect(*(value * PT_PER_MM for value in barcode["region_mm"]))
        pixmap = page.get_pixmap(dpi=spec["render_dpi"], clip=clip, colorspace=pymupdf.csGRAY)
        image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)
        symbols = [(str(symbol.format), symbol.text) for symbol in zxingcpp.read_barcodes(image)]
        require(symbols == [("EAN-13", barcode["expected"])], f"Unexpected decoded symbols {symbols}")
        return {"text_fields": text_results, "ean13": symbols[0][1], "dpi": spec["render_dpi"]}


def main(output):
    output.mkdir()
    fixture = Path(__file__).resolve().parents[2] / "packages/packaging/examples/consumer"
    spec = json.loads((fixture / "approval.json").read_text(encoding="utf-8"))
    spec["copy"][0]["min_font_size_mm"] = 4.25
    local_spec = output / "approval-with-font-floor.json"
    local_spec.write_text(json.dumps(spec), encoding="utf-8")

    def call(command, *args):
        response = subprocess.run(["adp-packaging", "--state", str(output / "state"),
                                   command, *args], capture_output=True, text=True)
        require(response.returncode == 0, response.stdout + response.stderr)
        payload = json.loads(response.stdout)
        require(payload["ok"], payload)
        return payload["result"]

    base = call("init", "--svg", str(fixture / "input-label.svg"), "--spec", str(local_spec),
                "--operation-id", "init")["revision"]
    changed = call("patch", "--base-revision", base, "--field", "product",
                   "--text", spec["copy"][0]["expected"], "--operation-id", "approved-copy")["revision"]
    trial = call("export", "--revision", changed, "--operation-id", "render-trial")
    failed = call("validate", "--revision", changed, "--artifact", trial["artifact"],
                  "--operation-id", "check-trial")
    require(failed["status"] == "fail" and any(
        (issue["code"], issue["element_id"], issue["origin"]) == ("TEXT_UNSAFE", "product", "pdf")
        for issue in failed["issues"]
    ), "Unresized product copy should fail the PDF safe area")
    final = call("patch", "--base-revision", changed, "--field", "product",
                 "--font-size-mm", "4.25", "--operation-id", "fit-approved-copy")["revision"]
    export = call("export", "--revision", final, "--operation-id", "render-final")
    passed = call("validate", "--revision", final, "--artifact", export["artifact"],
                  "--operation-id", "check-final")
    require(passed["status"] == "pass", passed)
    path = Path(export["path"])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    require(digest == export["artifact_sha256"], "PDF differs from its export receipt")
    observed = check_pdf(path, spec)
    saved = call("commit", "--revision", final, "--validation", passed["validation"],
                 "--operation-id", "commit")
    return {"status": "pass", "adp_packaging": version("agent-domain-packaging"),
            "pymupdf": version("PyMuPDF"), "zxing_cpp": version("zxing-cpp"),
            "revision": saved["revision"], "validation": passed["validation"],
            "artifact": export["artifact"], "pdf_sha256": digest,
            "unresized_candidate_status": failed["status"], "unresized_pdf_issue": "TEXT_UNSAFE",
            **observed}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve()), indent=2))
