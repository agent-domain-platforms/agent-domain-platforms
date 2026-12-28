# SPDX-License-Identifier: Apache-2.0
"""Small reproducible examples from a source commit outside the preview ZIPs."""

from html import escape

REVISIONS = {
    "publishing": "3d5dd6c5c16d3e883f6d5f5921ef59da1d2e05e9",
    "archives": "3d5dd6c5c16d3e883f6d5f5921ef59da1d2e05e9",
    "quilting": "c7c7d4186ce2293b91e596517d1d682d16d4516d",
    "genealogy": "c7c7d4186ce2293b91e596517d1d682d16d4516d",
    "photo": "9272367d5bfa1552adfb99363a8581589f9df911",
}
FILES = {
    "photo": {
        "check-delivery-copies.py": "4e5e576afee300fcff3ceb67d7c10250dea60b4af82dc556c9aa7aeff792ff4b",
    },
    "publishing": {
        "check-page-groups.py": "f2c090ad00c27f5a52083aa24f153f60383efd80096e44714ca47125c35042ff",
        "page-groups.json": "8852465ae9be6578f8b048535c7672e1d33b372d17026d6e896b85c115a8bd15"
    },
    "archives": {
        "check-register-order.py": "7f2186cefd9c261c2ccc63fee9c14ea407f13cf749720d8f1f60fde553dfc340",
        "register-order-expected.csv": "26c6ecf7ae51ec0786427cc04808135dbf6c13813395669e037a617958a4956c",
        "register-order-intake.csv": "3f633e534c962162618de351d238c41dff30a54d536d3a3d93a09eca86c433ea"
    },
    "quilting": {
        "check-finished-border.py": "d433ed506897703147f37e1bc15d204877156ead87038fa67db12a94fc74a8dc",
        "finished-border.json": "d3f3319bff07f8c655d4bdbd9d6272ea198da4dfc6498afee15ff112e4ce759a",
    },
    "genealogy": {
        "capture_premerge_baselines.py": "143334fee371671922d635a5de824fdc19837719cbc8f555579bb12367b7c8e3",
        "make_demo.py": "4555f81069d51dedde417c51a119db599b56d38b9090140d5a756bda9db9ad29",
    },
}


def build(owner_repo):
    """Return standalone tasks without adding commands to an installed release."""
    records = {
        "publishing": {
            "task": "Check a catalog for mixed category headers before rendering",
            "anchor": "check-predicted-pages-for-mixed-groups",
            "requires": "Python 3.11+. The sample includes a saved preflight-table response, "
                        "an independent row order and a category map.",
            "argv": ["python", "-I", "-S", "-B", "check-page-groups.py", "page-groups.json"],
            "expected_exit": 1,
            "expected_by_pointer": {
                "/ok": False, "/decision": "stop", "/error/code": "MIXED_PAGE_GROUPS",
                "/pages/0/mislabeled_row_ids": ["011"],
            },
            "sample_result": "The first page mixes groups. A first-row header would mislabel row 011.",
            "decision": "Exit 1 stops the workflow. Inspect the error code before changing any input. "
                        "For a new catalog use a trusted preflight and independently approved assignments.",
            "limit": "Fixed 11-row catalog pages only. No automatic header placement or PDF inspection.",
        },
        "archives": {
            "task": "Compare a scan intake CSV with the page register in its original order",
            "anchor": "check-register-row-order",
            "requires": "Python 3.12+ and two UTF-8 CSV files with register and intake headers.",
            "argv": ["python", "-I", "-S", "-B", "check-register-order.py",
                     "register-order-expected.csv", "register-order-intake.csv"],
            "expected_exit": 0,
            "expected_by_pointer": {
                "/ok": True, "/review_required": True, "/order/differs": True,
                "/order/expected_page_ids": ["p1", "p2", "p10"],
                "/order/intake_page_ids": ["p1", "p10", "p2"],
            },
            "sample_result": "The comparison finishes but the intake lists p10 ahead of p2.",
            "decision": "On exit 0 check review_required before proceeding. Compare missing IDs, "
                        "duplicate claims, shared filenames, unknown pages and kind mismatches. "
                        "Stop on invalid input or a nonzero exit.",
            "limit": "CSV only. The row order does not establish capture order or verify images or OCR.",
        },
        "quilting": {
            "expected_exit": 0,
            "sample_result": "The finished borders measure 8 inches on each side and 8½ inches at top and bottom.",
            "task": "Calculate equal finished borders around a quilt top",
            "anchor": "check-equal-finished-borders-around-an-existing-top",
            "requires": "Python 3.11+ and finished dimensions in integer eighths of an inch.",
            "argv": ["python", "-I", "-S", "-B", "check-finished-border.py", "finished-border.json"],
            "expected_by_pointer": {
                "/status": "calculated", "/per_side/left": 64, "/per_side/right": 64,
                "/per_side/top": 68, "/per_side/bottom": 68,
            },
            "decision": "For other dimensions keep the units, finished basis and orientation fixed. "
                        "Stop on review_required or a nonzero exit. Zero added width is possible.",
            "limit": "Finished widths only. No seam allowance, cutting plan or fabric estimate.",
        },
        "genealogy": {
            "expected_exit": 0,
            "sample_result": "Two synthetic trees keep separate inventories with the installed genealogy CLI.",
            "task": "Record separate GEDCOM 7 media inventories before a merge",
            "anchor": "inventory-separate-trees-before-a-merge",
            "requires": "Python 3.12+, the installed adp-genealogy CLI (tested with 0.1.0a1) "
                        "and an unused demo directory. Keep make_demo.py next to the example.",
            "argv": ["python", "-E", "-s", "-B", "capture_premerge_baselines.py", "demo",
                     "--cli", "{cli_path}"],
            "bindings": {"cli_path": "Absolute path to the trusted installed adp-genealogy executable."},
            "expected_by_pointer": {
                "/status": "complete", "/scope": "independent_media_baselines",
                "/sources/0/status": "captured", "/sources/1/status": "captured",
            },
            "decision": "Use the two generated trees only. Stop on incomplete or a nonzero exit. "
                        "Keep source labels separate and review missing hashes before trusting a baseline.",
            "limit": "Synthetic inventory example. No user tree import, person matching or GEDCOM merge.",
        },
        "photo": {
            "task": "Check two delivered photo files against the approved render",
            "anchor": "check-two-rendered-delivery-copies-from-source",
            "requires": "Python 3.12+. The demo creates and removes two synthetic files.",
            "argv": ["python", "-I", "-S", "-B", "check-delivery-copies.py", "--demo"],
            "expected_exit": 1,
            "expected_by_pointer": {
                "/ok": False, "/status": "both_same_wrong", "/equal_to_each_other": True,
                "/copies/first": "hash_mismatch", "/copies/second": "hash_mismatch",
            },
            "sample_result": "Both copies agree with each other, but neither matches the approved render.",
            "input_argv": ["python", "-I", "-S", "-B", "check-delivery-copies.py",
                           "--approved-sha256", "{approved_sha256}", "--first", "{first}", "--second", "{second}"],
            "input_bindings": {
                "approved_sha256": "64 hex digits from an independent record of the approved render.",
                "first": "Absolute path to the first completed delivery file.",
                "second": "Absolute path to a distinct second file. Its filename can match the first.",
            },
            "decision": "For local files resolve input_bindings and use input_argv without a shell. "
                        "Proceed only on exit 0 with status both_match. On exit 1 inspect copies and retry "
                        "with the original approved digest. On exit 2 check arguments and file identity.",
            "limit": "Checks bytes only. No rendering, visual comparison, delivery tracking or proof of backup independence.",
        },
    }
    for domain, entry in records.items():
        revision = REVISIONS[domain]
        folder = f"packages/{domain}"
        base = f"https://raw.githubusercontent.com/{owner_repo}/{revision}/{folder}/examples"
        guide = f"https://github.com/{owner_repo}/blob/{revision}/{folder}/README.md"
        entry.update(
            source_only=True,
            commit=revision,
            guide_url=guide + "#" + entry.pop("anchor"),
            files=[{"name": name, "sha256": digest, "url": f"{base}/{name}"}
                   for name, digest in FILES[domain].items()],
            setup="Use a fresh directory for each example. Save all files there under the listed "
                  "names, verify every SHA-256 digest and use that directory as the working directory. "
                  "Resolve bindings before passing argv without a shell. Compare the sample exit code and all JSON pointers. Respect review or stop decisions.",
        )
    # Keep the two-tree inventory's pinned release and invocation intact.
    revision = "dbaa745718d47d8c91bbb7536c4319f036e4a28b"
    folder = f"{revision}/packages/genealogy"
    script = "audit_media_archive.py"
    command = ["{python_path}", "-E", "-s", "-B", script]
    files = {
        script: "4c18bb2863ca8d1ae852ff3d0a8579084ea34a9c04db8ebd534ba1d762b667e9",
        "make_demo.py": "4555f81069d51dedde417c51a119db599b56d38b9090140d5a756bda9db9ad29",
    }
    records["genealogy"]["archive_audit"] = {
        "task": "Find missing or duplicate GEDCOM media in a separate local archive",
        "source_only": True, "commit": revision,
        "guide_url": f"https://github.com/{owner_repo}/blob/{folder}/README.md"
                     "#compare-referenced-media-with-an-offline-archive",
        "requires": "Install agent-domain-genealogy 0.1.0a1 under Python 3.12 or later.",
        "files": [{"name": filename, "sha256": digest,
                   "url": f"https://raw.githubusercontent.com/{owner_repo}/{folder}/examples/{filename}"}
                  for filename, digest in files.items()],
        "bindings": {"python_path": "Absolute interpreter path in the installed environment.",
                     "cli_path": "Absolute adp-genealogy executable path in the same environment."},
        "setup": "Verify both file hashes in a fresh directory. Resolve bindings and run setup_argv "
                 "there without a shell. On exit 0, run argv in the same directory.",
        "setup_argv": command + ["demo", "demo"],
        "argv": command + ["compare", "--ged", "demo/tree.ged", "--media-root", "demo/source",
                           "--archive-root", "demo/archive", "--cli", "{cli_path}"],
        "expected_exit": 1,
        "expected_by_pointer": {"/status": "findings", "/counts/multiple_copies": 1,
                                "/counts/one_copy": 1, "/counts/not_found_in_scanned_files": 1,
                                "/counts/no_source_digest": 1},
        "sample_result": "One source has two matching copies. One file is missing and one lacks a source digest.",
        "decision": "Review each reference and same-name conflict on exit 1. Stop on exit 2. "
                    "Exit 0 requires one verified copy per slot and no conflicts or exclusions.",
        "limit": "Local GEDCOM 7 and readable files only. No remote access, repair or deduplication.",
    }
    revision = "e6b2389d30fa9761f53ca3247edb9aa312d3e9d2"
    folder = f"{revision}/packages/genealogy"
    script = "compare_remote_references.py"
    ged = ("0 HEAD\n1 GEDC\n2 VERS 7.0\n0 @I1@ INDI\n1 OBJE @M1@\n0 @M1@ OBJE\n"
           "1 FILE https://example.invalid/photo?page={page}\n2 FORM image/png\n0 TRLR\n")
    records["genealogy"]["remote_references"] = {
        "task": "Check whether a GEDCOM media URL changed before import",
        "source_only": True, "commit": revision,
        "guide_url": f"https://github.com/{owner_repo}/blob/{folder}/README.md#compare-remote-references-before-import",
        "requires": "Python 3.12+ with agent-domain-genealogy 0.1.0a1 installed.",
        "files": [{"name": script, "sha256": "aac7f0e70ab36cbd3317ce6a8796d631bf37d8eec279cb56c0c8c8d4c5f87126",
                   "url": f"https://raw.githubusercontent.com/{owner_repo}/{folder}/examples/{script}"}],
        "bindings": records["genealogy"]["archive_audit"]["bindings"].copy(),
        "setup": "Verify the script hash in a fresh private directory. Write sample_inputs there as UTF-8. "
                 "Resolve bindings. Run each setup step without a shell, save stdout to its named file "
                 "and stop on any nonzero exit. Then run argv in that directory.",
        "sample_inputs": {"before.ged": ged.format(page=1), "received.ged": ged.format(page=2)},
        "setup_steps": [
            {"argv": ["{cli_path}", "baseline", "--ged", f"{name}.ged", "--media-root", "."],
             "stdout_file": f"{name}.json"} for name in ("before", "received")
        ],
        "argv": ["{python_path}", "-I", "-B", script, "before.json", "received.json", "received.ged"],
        "expected_exit": 1,
        "expected_by_pointer": {"/status": "review_required", "/counts/changed": 1},
        "sample_result": "A changed page number in one link requires review before import.",
        "decision": "Exit 0 confirms matching remote text only. On exit 1 review the slots or check for "
                    "absent remote references. On exit 2 stop and check the input pair.",
        "limit": "Keep both baselines private. No remote fetch, local media verification or repair.",
    }
    # Keep the row-order fixture (where p10 is a foldout) on its original revision.
    revision = "f67fcba106ec2390cf39857318ef895dcefa2e11"
    folder = f"{revision}/packages/archives"
    files = {
        "check-register-order.py": "2428f72ff1a1c97fd494d55d3e50b85a4dcb4e0fabd5027b4dfa4d898c867c91",
        "register-ocr-expected.csv": "79b3b8a505a0d1d1687155befe5d5938a37566f48a8688536e48677ed2ea47a2",
        "register-ocr-intake.csv": "eeb5d06a5032bb91e27eb2365e721135b6df5eb76ce250db14e84ce83fbc2053",
        "register-order-ocr.csv": "5130d06cffa769de1300555dc725fab71ded0d61a28b0c0d76f70c7e45919a03",
    }
    records["archives"]["ocr_coverage"] = {
        "task": "Find missing OCR submissions after a blank page",
        "source_only": True, "commit": revision,
        "guide_url": f"https://github.com/{owner_repo}/blob/{folder}/README.md#check-required-ocr-submissions",
        "requires": "Python 3.12+ and three UTF-8 CSVs for the register, scans and OCR submissions.",
        "files": [{"name": name, "sha256": sha,
                   "url": f"https://raw.githubusercontent.com/{owner_repo}/{folder}/examples/{name}"}
                  for name, sha in files.items()],
        "setup": "Save these four files in a new directory, verify each digest and run argv there without a shell.",
        "argv": ["python", "-I", "-S", "-B", "check-register-order.py",
                 "register-ocr-expected.csv", "register-ocr-intake.csv", "--ocr", "register-order-ocr.csv"],
        "expected_exit": 0,
        "expected_by_pointer": {
            "/ok": True, "/review_required": True, "/order/differs": False, "/missing_page_ids": [],
            "/ocr/required_page_ids": ["p1", "p10"], "/ocr/submitted_page_ids": ["p1"],
            "/ocr/missing_page_ids": ["p10"],
        },
        "sample_result": "All three scans are present and in order. Page p10 has no OCR submission.",
        "decision": "On exit 0, pause if review_required is true. Check missing_page_ids for missing scans "
                    "and ocr.missing_page_ids for missing transcripts. On exit 2 correct the input and retry.",
        "limit": "CSV rows only. Every ordinary page requires a submission in this check. Blanks and foldouts "
                 "still require scans. Use the installed audit to verify image bindings.",
    }
    revision = "c33ecb80e733ff16ccb445fe4cf8ef0f899284b9"

    def standalone(domain, filename, digest, anchor):
        folder = f"{revision}/packages/{domain}"
        return {
            "source_only": True, "commit": revision,
            "guide_url": f"https://github.com/{owner_repo}/blob/{folder}/README.md#{anchor}",
            "requires": "Python 3.12+ with the standard library. The demo uses synthetic data.",
            "files": [{"name": filename, "sha256": digest,
                       "url": f"https://raw.githubusercontent.com/{owner_repo}/{folder}/examples/{filename}"}],
            "setup": "Save the script in a new directory, verify its SHA-256 and run argv there without a shell.",
            "argv": ["python", "-I", "-S", "-B", filename, "--demo"],
        }

    records["photo"]["renamed_exports"] = {
        **standalone("photo", "review-renamed-exports.py",
                     "fc84b7fcfd04fb89dd6bf27daa46d20a4217934dc510d0c23054676f567210ab",
                     "review-a-renamed-jpeg-list-using-the-export-log"),
        "task": "Match renamed client JPEG selections to RAW references using an export log",
        "expected_exit": 1,
        "expected_by_pointer": {
            "/ok": False, "/counts/unique": 2, "/counts/ambiguous": 1, "/counts/no_evidence": 1,
            "/review_mapping": None,
        },
        "sample_result": "Two matches, one ambiguous JPEG and one missing log entry. The whole mapping is withheld.",
        "decision": "Use --selections names.csv --ledger ledger.csv in place of --demo. On exit 1 review "
                    "rows and candidates. On exit 2 correct the input. On exit 0 verify the proposed mapping "
                    "against the actual media before using it.",
        "limit": "Requires explicit session and export records. It cannot verify image identity or file existence.",
    }
    records["quilting"]["qst_template"] = {
        **standalone("quilting", "check-qst-template.py",
                     "75cc665a4f6d2e099220268072181eed2f64204fc4bd56d43de18f364eb85d58",
                     "check-a-directional-scrap-against-one-measured-qst-template"),
        "task": "Check a directional fabric scrap against a measured quarter-square triangle template",
        "expected_exit": 0,
        "expected_by_pointer": {
            "/status": "dimensional_candidate", "/fits_as_measured": True, "/quarter_turn_only": False,
            "/input/finished_cell_side": 24,
        },
        "sample_result": "The measured 4 × 3½ inch template fits in the fixed direction. Swapping scrap sides needs review.",
        "decision": "Save the input object with your measurements in eighths of an inch. Pass that JSON file "
                    "in place of --demo. On exit 2 stop and check the dimensions, margins and direction.",
        "limit": "One measured rectangle including margins in a 3 × 3 layout. No triangle drafting or cutting approval.",
    }
    return records


def extra_checks(row):
    for key in ("archive_audit", "remote_references", "ocr_coverage", "renamed_exports", "qst_template"):
        if key in row:
            yield key, row[key]


def links(examples, *, korean=False):
    """Show the decision as well as the file count for each example."""
    labels = {
        "photo": ("사진 납품 파일 두 개를 승인본과 대조", "두 사본이 서로 일치해도 둘 다 승인본과 다르면 중단합니다."),
        "publishing": ("상품 목록의 분류 제목 점검", "첫 페이지에 다른 분류가 섞여 있어 011번 행에서 멈춥니다."),
        "archives": ("스캔 대장과 입고 CSV 대조", "비교가 끝나도 p10이 p2보다 먼저 나온 이유를 검토해야 합니다."),
        "quilting": ("퀼트 테두리 완성 폭 계산", "Python만으로 각 변에 더할 폭을 계산합니다."),
        "genealogy": ("병합 전 두 가계도의 미디어 목록 확인", "설치한 가족사 CLI와 합성 자료를 사용합니다."),
    }
    items = []
    for domain, row in examples.items():
        label, result = labels[domain] if korean else (row["task"], row["sample_result"])
        n = len(row["files"])
        count = f"파일 {n}개" if korean else ("1 file" if n == 1 else f"{n} files")
        items.append(f'<li><a href="{escape(row["guide_url"])}">{escape(label)}</a> '
                     f'({count}) · {escape(result)}</li>')
        for key, audit in extra_checks(row):
            title, note = audit["task"], audit["sample_result"]
            if korean and key == "archive_audit":
                title, note = "가계도 미디어와 별도 보관소 대조", "동일 사본, 누락, 원본을 확인할 수 없는 항목을 구분합니다."
            elif korean and key == "remote_references":
                title, note = "가계도 이관 전 미디어 URL 대조", "링크 하나에서 쪽 번호가 바뀌어 가져오기 전에 검토해야 합니다."
            elif korean and key == "renamed_exports":
                title, note = "이름이 바뀐 고객 JPEG와 RAW 대조", "내보내기 기록에서 한 건은 후보가 여럿이고 한 건은 누락돼 대응표를 보류합니다."
            elif korean and key == "qst_template":
                title, note = "QST 종이 템플릿과 방향이 정해진 자투리 대조", "가로와 세로를 바꿔야 들어가면 재단 전에 멈춥니다."
            elif korean:
                title, note = "빈 쪽 뒤의 OCR 제출 누락 확인", "스캔은 세 쪽 모두 있지만 p10의 OCR 제출 기록이 없습니다."
            count = len(audit["files"])
            size = f"파일 {count}개" if korean else ("1 file" if count == 1 else f"{count} files")
            items.append(f'<li><a href="{escape(audit["guide_url"])}">{escape(title)}</a> '
                         f'({size}) · {escape(note)}</li>')
    return "<ul>" + "".join(items) + "</ul>"


def related(domain, examples, index_url):
    if domain not in examples:
        return ""
    row = examples[domain]
    alternate = ""
    for key, audit in extra_checks(row):
        alternate += (f'<p><a href="{escape(audit["guide_url"])}">{escape(audit["task"])}</a>. '
                      f'{escape(audit["sample_result"])} See <code>repository_examples.{escape(domain)}.'
                      f'{key}</code> in the same index.</p>')
    return (
        '<aside><h2>Separate repository example</h2>'
        f'<p><a href="{escape(row["guide_url"])}">{escape(row["task"])}</a>. '
        f'{escape(row["requires"])} {escape(row["limit"])}</p>'
        f'<p>Sample exit {row["expected_exit"]}. {escape(row["sample_result"])}</p>'
        f'<p><a href="{escape(index_url)}">Files, SHA-256 and arguments (JSON)</a> '
        f'under <code>repository_examples.{escape(domain)}</code>.</p>{alternate}</aside>'
    )
