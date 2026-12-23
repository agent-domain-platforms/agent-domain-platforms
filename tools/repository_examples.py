# SPDX-License-Identifier: Apache-2.0
"""Small reproducible examples from a source commit outside the preview ZIPs."""

from html import escape

REVISION = "c7c7d4186ce2293b91e596517d1d682d16d4516d"
ADDITIONAL_REVISION = "3d5dd6c5c16d3e883f6d5f5921ef59da1d2e05e9"
FILES = {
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
    }
    for domain, entry in records.items():
        revision = ADDITIONAL_REVISION if domain in ("publishing", "archives") else REVISION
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
    return records


def links(examples, *, korean=False):
    """Show the decision as well as the file count for each example."""
    labels = {
        "publishing": ("상품 목록의 분류 제목 점검", "첫 페이지에 다른 분류가 섞여 있어 011번 행에서 멈춥니다."),
        "archives": ("스캔 대장과 입고 CSV 대조", "비교가 끝나도 p10이 p2보다 먼저 나온 이유를 검토해야 합니다."),
        "quilting": ("퀼트 테두리 완성 폭 계산", "Python만으로 각 변에 더할 폭을 계산합니다."),
        "genealogy": ("병합 전 두 가계도의 미디어 목록 확인", "설치한 가족사 CLI와 합성 자료를 사용합니다."),
    }
    items = []
    for domain, row in examples.items():
        label, result = labels[domain] if korean else (row["task"], row["sample_result"])
        count = f"파일 {len(row['files'])}개" if korean else f"{len(row['files'])} files"
        items.append(f'<li><a href="{escape(row["guide_url"])}">{escape(label)}</a> '
                     f'({count}) · {escape(result)}</li>')
    return "<ul>" + "".join(items) + "</ul>"


def related(domain, examples, index_url):
    if domain not in examples:
        return ""
    row = examples[domain]
    return (
        '<aside><h2>Separate repository example</h2>'
        f'<p><a href="{escape(row["guide_url"])}">{escape(row["task"])}</a>. '
        f'{escape(row["requires"])} {escape(row["limit"])}</p>'
        f'<p>Sample exit {row["expected_exit"]}. {escape(row["sample_result"])}</p>'
        f'<p><a href="{escape(index_url)}">Files, SHA-256 and arguments (JSON)</a> '
        f'under <code>repository_examples.{escape(domain)}</code>.</p></aside>'
    )
