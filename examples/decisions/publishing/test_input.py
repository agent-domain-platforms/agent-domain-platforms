# SPDX-License-Identifier: Apache-2.0
"""Exercise the input check and installed Alpha 9 CLI with synthetic data."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image


HERE = Path(__file__).resolve().parent
MARKER = "PRIVATE-VALUE-DO-NOT-PRINT"


def need(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def json_dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test(package, out, cli, keep_private):
    resources = package / "src/agent_domain_publishing/resources"
    source = (resources / "example.json").read_bytes()
    names = ("sku-a.png", "sku-a-alt.png", "sku-b.png")
    pngs = {name: (resources / "assets" / name).read_bytes() for name in names}
    approved = {"SKU-A": [names[0], names[1]], "SKU-B": {names[2]: sha(pngs[names[2]])}}
    trace, results = [], {}
    temp = out / "tmp"
    temp.mkdir()
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONHOME", "PYTHONPATH"}}
    env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")

    def command(label, argv, expected):
        argv = [str(arg) for arg in argv]
        completed = subprocess.run(argv, cwd=out, env=env, capture_output=True, timeout=120,
                                   encoding="utf-8", shell=False)
        trace.append({"case": label, "argv": argv, "exit_code": completed.returncode,
                      "stdout": completed.stdout, "stderr": completed.stderr})
        need(completed.returncode == expected and not completed.stderr, label + ": unexpected process result")
        return json.loads(completed.stdout)

    def fixture(label, *, edit=None, omit=(), override=None, approval=approved):
        directory = out / label
        directory.mkdir()
        document = json.loads(source)
        if edit:
            edit(document)
        json_dump(directory / "document.json", document)
        if approval is not None:
            json_dump(directory / "approved-assets.json", approval)
        for name, data in pngs.items():
            if name not in omit:
                (directory / name).write_bytes(data)
        if override:
            override(directory)
        return directory

    def edit_row(key, value):
        def edit(document):
            document["products"][0][key] = value
        return edit

    def checker(label, directory, *, code=None, emit=None):
        argv = [sys.executable, "-I", "-B", "-O", HERE / "check_input.py", "--input-dir", directory]
        if emit:
            argv += ["--emit-request", emit]
        answer = command(label, argv, 1 if code else 0)
        need(set(answer) == {"decision", "reasons", "request_written"}, label + ": wrong result schema")
        report = json.dumps(answer)
        need(MARKER not in report and json.dumps(str(directory))[1:-1] not in report, label + ": leaked input")
        if code:
            need(answer["decision"] == "blocked" and answer["request_written"] is False
                 and [item["code"] for item in answer["reasons"]] == [code], label + ": wrong refusal")
        else:
            need(answer == {"decision": "eligible_for_init", "reasons": [], "request_written": bool(emit)},
                 label + ": wrong readiness result")
        results[label] = answer
        return answer

    def cli_init(label, request, expected=0):
        state = out / (label + "-state")
        value = command(label, [cli, "--state", state, "init", "--request", request], expected)
        return state, value

    try:
        need(command("version", [cli, "--version"], 0)["version"] == "0.1.0a5", "wrong installed version")
        good = fixture("approved")
        original = {f.name: f.read_bytes() for f in good.iterdir()}
        checker("read_only", good)
        request_path = out / "private-init.json"
        checker("emit", good, emit=request_path)
        payload_bytes = request_path.read_bytes()
        request = json.loads(payload_bytes)
        need(request["data"] == json.loads(source), "request changed product values")
        for name in names:
            need(base64.b64decode(request["assets"][name]["base64"], validate=True) == pngs[name] and
                 request["assets"][name]["sha256"] == sha(pngs[name]), "request changed PNG bytes")
        need(request["approved_assets"] == {"SKU-A": {name: sha(pngs[name]) for name in names[:2]},
                                             "SKU-B": {names[2]: sha(pngs[names[2]])}}, "wrong approval binding")
        checker("existing_request", good, emit=request_path, code="REQUEST_ALREADY_EXISTS")
        need(request_path.read_bytes() == payload_bytes and
             {f.name: f.read_bytes() for f in good.iterdir()} == original, "an original file changed")

        state, accepted = cli_init("render-checked", request_path)
        view = command("inspect-checked", [cli, "--state", state, "inspect"], 0)
        need(accepted["ok"] is True and accepted["revision"] == 0 and
             view["head_revision_id"] == accepted["revision_id"] and view["data"] == request["data"] and
             view["approved_assets"] == request["approved_assets"] and view["artifact_id"].startswith("pdf-"),
             "Alpha 9 did not preserve the checked input and approvals")
        results["released_cli"] = {"ok": True, "revision": 0, "product_rows": 2, "approved_pngs": 3}

        checker("missing_approval_file", fixture("no-approval", approval=None), code="MISSING_INPUT_FILE")
        checker("image_not_approved", fixture("not-approved", approval={"SKU-A": [names[1]], "SKU-B": [names[2]]}),
                code="SELECTED_IMAGE_NOT_APPROVED")
        checker("approval_hash_mismatch", fixture("wrong-hash", approval={"SKU-A": {names[0]: "0" * 64},
                "SKU-B": [names[2]]}), code="APPROVAL_HASH_MISMATCH")
        checker("sku_no_remap", fixture("custom-sku", edit=edit_row("sku", MARKER)), code="UNSUPPORTED_LITERAL_SKU")
        checker("number_price", fixture("bad-price", edit=edit_row("price", 1234)), code="INVALID_PRICE")
        checker("traversal_basename", fixture("traversal", edit=edit_row("image", f"../{MARKER}.png")), code="INVALID_ASSET_NAME")

        def replacement(mode, size, format_="PNG"):
            return lambda directory: Image.new(mode, size).save(directory / names[0], format=format_)

        checker("rgba_png", fixture("rgba", override=replacement("RGBA", (700, 300))), code="UNSUPPORTED_PNG_PROFILE")
        checker("wrong_size", fixture("wrong-size", override=replacement("RGB", (701, 300))), code="UNSUPPORTED_PNG_PROFILE")
        checker("wrong_format", fixture("jpeg-masquerade", override=replacement("RGB", (700, 300), "JPEG")), code="INVALID_PNG")

        def oversized(directory):
            with (directory / names[0]).open("wb") as image:
                image.truncate(8 * 1024 * 1024 + 1)

        checker("oversized", fixture("oversized", override=oversized), code="INPUT_FILE_TOO_LARGE")
        checker("missing_png", fixture("missing-png", omit=(names[0],)), code="MISSING_INPUT_FILE")
        linked = fixture("linked", omit=(names[0],))
        try:
            os.link(good / names[0], linked / names[0])
        except OSError:
            results["hardlink"] = {"skipped": "filesystem does not support hard links"}
        else:
            checker("hardlink", linked, code="UNSAFE_INPUT_FILE")
        symlinked = fixture("symlinked", omit=(names[0],))
        try:
            (symlinked / names[0]).symlink_to(good / names[0])
        except OSError:
            results["symlink"] = {"skipped": "local OS did not allow creation of a file symlink"}
        else:
            checker("symlink", symlinked, code="UNSAFE_INPUT_FILE")

        long = fixture("render-boundary", edit=edit_row("description", "W" * 100))
        long_request = out / "private-overflow-init.json"
        checker("overflow_input_is_structurally_valid", long, emit=long_request)
        failed_state, rejected = cli_init("render-overflow", long_request, 1)
        need(rejected["error"]["code"] == "INITIAL_VALIDATION_FAILED" and any(
            item["code"] == "DESCRIPTION_OVERFLOW" for item in rejected["error"]["diagnostics"]),
            "Alpha 9 did not apply the layout validation gate")
        failed_view = command("inspect-overflow", [cli, "--state", failed_state, "inspect"], 1)
        need(failed_view["error"]["code"] == "NOT_INITIALIZED", "a failed initialization exposed a revision")
        results["released_cli_overflow"] = {"error": "INITIAL_VALIDATION_FAILED", "diagnostic": "DESCRIPTION_OVERFLOW",
                                           "state": "NOT_INITIALIZED"}
    finally:
        if keep_private:
            json_dump(out / "private-trace.json", trace)
    return {"ok": True, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cli", default="adp-publishing")
    parser.add_argument("--private-trace", action="store_true")
    args = parser.parse_args()
    package = args.package.resolve(strict=True)
    out = args.out.resolve()
    cli = shutil.which(args.cli)
    need(cli is not None and not out.is_relative_to(package), "provide an installed CLI and an output outside the package")
    out.mkdir(exist_ok=False)
    print(json.dumps(test(package, out, str(Path(cli).resolve()), args.private_trace)))


if __name__ == "__main__":
    main()
