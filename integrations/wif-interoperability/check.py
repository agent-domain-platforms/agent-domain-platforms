"""Exchange a bounded four-shaft draft with Weave Generator 1.0.0."""
import hashlib
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main(output, weavegen_source):
    sys.path.insert(0, str(weavegen_source))
    import weavegen
    from weavegen.io import wif

    output.mkdir()
    bundled = Path(__file__).resolve().parents[2] / "packages/weaving/examples/repeat-boundary.wif"

    def reader_error(contents, expected):
        try:
            wif.loads(contents)
        except wif.WifError as failure:
            require(expected in str(failure), str(failure))
            return str(failure)
        raise ValueError(f"Expected Weave Generator to report {expected}")

    # Stage a separate fixture for the shared profile. The consumer's source is untouched.
    source = output / "reader-compatible-input.wif"
    bundled_text = bundled.read_text(encoding="utf-8")
    bundled_input_error = reader_error(bundled_text, "expected key=value")
    commented = bundled_text.replace("Opaque free-form payload", "; Opaque free-form payload")
    inline_comment_error = reader_error(commented, "is not a whole number")
    source_text = commented.replace("4 = 1  ; keep the spacing and this comment",
                                    "; keep the spacing and this comment\n4 = 1").encode("utf-8")
    source.write_bytes(source_text)
    original = wif.load(source)
    require(not original.warnings, original.warnings)
    original_matrix = original.draft.drawdown().astype(int).tolist()

    def call(command, *args):
        response = subprocess.run(["adp-weaving", "--state", str(output / "state"),
                                   command, *args], capture_output=True, text=True)
        require(response.returncode == 0, response.stdout + response.stderr)
        payload = json.loads(response.stdout)
        require(payload["ok"], payload)
        return payload["result"]

    base = call("import", "--input", str(source), "--operation-id", "import")["ref"]
    native_original = call("derive", "--ref", base, "--operation-id", "drawdown-original")
    require(original_matrix == native_original["data"]["matrix"], "Original drawdowns disagree")
    threaded = call("rethread", "--ref", base, "--end", "3", "--shaft", "1",
                    "--operation-id", "rethread")["ref"]
    first = call("patch", "--ref", threaded, "--edits", '{"2":1}',
                 "--operation-id", "try-treadle-1")["ref"]
    policy = ("--max-float", "3", "--periodic-ends", "--periodic-picks")
    failed = call("verify", "--ref", first, *policy, "--operation-id", "check-treadle-1")
    require(not failed["data"]["passed"], "Treadle 1 unexpectedly passed the float policy")
    final = call("patch", "--ref", threaded, "--edits", '{"2":4}',
                 "--operation-id", "try-treadle-4")["ref"]
    drawdown = call("derive", "--ref", final, "--operation-id", "drawdown-final")
    proof = call("verify", "--ref", final, "--drawdown", drawdown["artifact_id"], *policy,
                 "--operation-id", "check-treadle-4")
    require(proof["data"]["passed"], "Treadle 4 did not pass the float policy")
    saved = call("commit", "--ref", final, "--evidence", proof["artifact_id"],
                 "--operation-id", "commit")["ref"]
    path = output / "accepted.wif"
    export = call("export", "--ref", saved, "--out", str(path), "--operation-id", "export")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == export["sha256"], "WIF differs from its export receipt")
    exact = source_text.replace(b"2=2\n3=3\n4=4", b"2=2\n3=1\n4=4")
    exact = exact.replace(b"[TREADLING]\n1=1\n2=2", b"[TREADLING]\n1=1\n2=4")
    require(raw == exact, "Export changed bytes beyond the two requested numeric tokens")

    accepted = wif.load(path)
    require(not accepted.warnings, accepted.warnings)
    external = accepted.draft.drawdown().astype(int).tolist()
    require(external == drawdown["data"]["matrix"], "Accepted drawdowns disagree")
    require(external != original_matrix, "Edits did not change the drawdown")
    returned_path = output / "weave-generator-export.wif"
    wif.save(accepted.draft, returned_path)
    native_domain = call("inspect", "--input", str(path))["domain"]
    returned_domain = call("inspect", "--input", str(returned_path))["domain"]
    require(returned_domain == native_domain, "The Weave Generator export changed the draft structure")
    return {"status": "pass", "adp_weaving": version("agent-domain-weaving"),
            "weave_generator": weavegen.__version__, "numpy": version("numpy"),
            "bundled_input_error": bundled_input_error, "inline_comment_error": inline_comment_error,
            "compatible_fixture_reader_warnings": accepted.warnings,
            "revision": saved, "verification": proof["artifact_id"], "wif_sha256": digest,
            "rejected_trial_violations": failed["data"]["violations"],
            "external_writer_domain_matches": True,
            "exact_changed_numeric_tokens": 2, "accepted_drawdown_picks_by_ends": external}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
