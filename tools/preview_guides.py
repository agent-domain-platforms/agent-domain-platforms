"""Build one searchable input check per verified source workflow."""
from html import escape
import json
import re


# These examples were checked against one specific source archive.
EXAMPLE_DIGEST = "9284d55acc0ce8da9727df066d127f4ca1eb99e914866b5717901db0928c3afe"
# Title, Korean index label, prerequisite, input preparation, sample observation.
CASES = {
    "publishing": (
        "Check row order and page count in a Typst A4 catalog table",
        "A4 카탈로그 표의 행 순서와 페이지 수 검사", "prepare_request",
        "Create preflight.json with max_pages, expected_row_ids and data. For the test use "
        "data.schema_version 1 and 12 rows. Set id to 000 through 011 as strings, name to Tray, "
        "price to the string 000790 and spec to 250 ml. Keep the same order in expected_row_ids.",
        "With max_pages 1, error.code is TABLE_PREFLIGHT_BLOCKED. With 2, prediction.page_count "
        "is 2 and the last page contains row 011. This is a prediction before rendering.",
    ),
    "weaving": (
        "Check simultaneous treadles and floats in a direct-tie WIF draft",
        "직결 WIF에서 동시 답목과 반복 경계의 뜬실 검사", "included_file",
        "Use the four-shaft WIF in examples. Pass the expected lifts as one JSON argument.",
        "The four picks match the expected lifts. Inspect result.liftplan_comparison.matches "
        "and result.float_audit. Manufacturing validation was not performed.",
    ),
    "garment": (
        "Check a FreeSewing Sandy SVG against the usable projector area",
        "FreeSewing Sandy 치마 SVG와 실측 투사 영역 대조", "saved_revision",
        "Initialize project.json from examples/sandy.json and export that revision to plot. "
        "Use area.json with unit mm, width_mm 1600, height_mm 800, margin_mm 10 and origin_mm [10,10].",
        "The reference export returned result.status pass. Reducing width_mm to 350 returned "
        "mismatch with reason outside_projection_area. Treat indeterminate as unresolved.",
    ),
    "packaging": (
        "Measure label sheet clipping and the nearest printable offset",
        "라벨 시트의 인쇄 영역 이탈과 보정 이동량 검사", "included_file",
        "Use examples/sheet-layout.json and retain the specified coordinate system.",
        "Two slots are clipped. result.correction.nearest_delta_mm is [-4, 0]. "
        "The check succeeded but the layout failed. Verify the shift on the printer separately.",
    ),
    "stained-glass": (
        "Find duplicate lines, crossings and gaps in a stained glass PDF pattern",
        "스테인드글라스 PDF의 중복 선·교차·열린 끝점 검사", "generate_fixture",
        "In a fresh working copy, run python examples/linework-pdf.py glass-linework.pdf. "
        "Inspect the 60 by 44 mm region on page 1 with a 0.5 mm threshold.",
        "The sample has one DUPLICATE_SEGMENT, one INTERIOR_CROSSING and two NEAR_MISS findings. "
        "Check whether openings are intentional before changing the design.",
    ),
    "quilting": (
        "Count precut quilt squares and check stock before cutting",
        "퀼트 조각 크기와 원단 장수로 재단 부족분 계산", "included_file",
        "Use examples/cut-stock.json. Check whether piece dimensions already include seam allowances.",
        "The sample has capacity 9 and required_count 10. The shortfall is one piece. "
        "Review the sheet count separately.",
    ),
    "subtitles": (
        "Find nested and overlapping SRT subtitle cues without editing timings",
        "SRT의 겹친 자막과 긴 대사 안에 포함된 대사 찾기", "included_file",
        "Use the UTF-8 example and pass the track identifier separately. Adjacent endpoints may touch.",
        "The six cues contain four overlapping pairs. Only one pair has a trim_candidate. "
        "The report leaves the SRT unchanged.",
    ),
    "lighting": (
        "Detect fixture swaps between two MVR and CSV patch validations",
        "MVR·CSV 패치 검증 두 건에서 조명 기구 바뀜 확인", "saved_revision",
        "Import examples/design.mvr into rig.sqlite once. Import field-ok.csv and field-identity-swapped.csv "
        "from examples separately. Propose both against that design, using examples/mapping.json for "
        "the first. Validate each and replace BEFORE_VALIDATION and AFTER_VALIDATION with their validation IDs.",
        "Both validations passed. The audit still lists front-01 and front-02 in reciprocal_swaps. "
        "Review the physical fixture assignments before accepting a change.",
    ),
    "archives": (
        "Review OCR text corrections while preserving scan image bytes",
        "원본 스캔을 유지한 채 OCR 교정 후보 검증", "saved_revision",
        "Run python examples/run_ocr_demo.py for a complete synthetic example in a temporary store. "
        "For your own batch, use status to confirm the current head. Substitute it for BASE_REVISION "
        "and check both the image and prior OCR digests. The command below only proposes the edit. "
        "Stop on a stale revision or valid=false, even if validation exited successfully.",
        "The full demo verifies two unchanged images and a correction for p01. "
        "Validation and explicit approval precede export. Check the delivered files independently.",
    ),
    "genealogy": (
        "Check missing and replaced GEDCOM media files after a migration",
        "GEDCOM 이전 후 미디어 누락·교체·경로 변경 검사", "trusted_baseline",
        "Run python examples/make_demo.py demo in a fresh copy. Save the UTF-8 JSON output of "
        "adp-genealogy baseline --ged demo/before/family.ged --media-root demo/before "
        "as demo/baseline.json. A baseline made from the received folder can silently accept wrong files. "
        "Use a trusted pre-move baseline. Stop on attachment_check=structure_mismatch even when paths match.",
        "The sample returns exit 1 with ok true and valid false. Two files have different bytes at "
        "the expected path. The content check finds two elsewhere and one missing. Review both axes.",
    ),
    "photo": (
        "Match client JPEG selection lists to RAW files across cameras",
        "여러 카메라의 RAW 파일과 고객이 고른 JPEG 목록 대조", "generate_fixture",
        "In a fresh working copy, run python examples/make_fixture.py case --filenames-only. "
        "Provide each selection CSV separately and keep camera scopes distinct.",
        "The sample has three matched rows across both lists. Inspect each list for ambiguous "
        "and missing names. A name omitted from a later list is not a withdrawal. Review ambiguous "
        "rows with match=null. Confirm the final selection and file identities separately before copying.",
    ),
}


# A saved preview URL cannot supply these new diagnostics. Keep the required
# build and expected outcome with each alternative to the preview command.
GUIDE_COMMIT = "95f114aca3f6bc7a51cc708fdcfbe822031019d4"
GUIDE_ROOT = f"https://github.com/agent-domain-platforms/agent-domain-platforms/blob/{GUIDE_COMMIT}/packages"
PREFLIGHT_COMMIT = "e39c32244fcbbb5cb530e6cf5a1aaa542cba7366"
PREFLIGHT_ROOT = f"https://github.com/agent-domain-platforms/agent-domain-platforms/blob/{PREFLIGHT_COMMIT}/packages"


def related_check(domain):
    if domain == "subtitles":
        return {
            "title": "Find short SRT cues before retiming, even when nothing overlaps",
            "title_ko": "편집 전에 다른 대사와 겹치지 않는 짧은 자막까지 찾기",
            "guide_url": f"{PREFLIGHT_ROOT}/subtitles/README.md#find-short-cues-on-the-original-timeline",
            "channel": "source-checkout",
            "required_commit": PREFLIGHT_COMMIT,
            "cwd": ".",
            "requires": "Use Python 3.11 or later at the root of the linked source checkout. "
                        "The preview archive lacks this duration option. Choose a threshold for your project.",
            "argv": ["python", "-I", "-S", "-B", "tools/source_cli.py", "subtitles", "preflight-srt",
                     "--srt", "packages/subtitles/examples/overlap-preflight.srt", "--track", "en",
                     "--min-duration-ms", "501"],
            "sample_exit": 0,
            "sample_by_pointer": {"/result/min_duration_ms": 501, "/result/short_cues/0/cue_number": 31,
                                  "/result/short_cues/0/duration_ms": 500},
            "decision": "Review result.short_cues separately from result.overlaps. Cue 31 lasts 500 ms, "
                        "so the sample flags it at 501 ms and excludes it at 500 ms. An absent short_cues "
                        "field gives no duration verdict. Invalid SRT input needs review before retrying. "
                        "This check leaves the original timing unchanged.",
        }
    if domain == "packaging":
        return {
            "title": "Does a delivered label PDF still match the approved file for this SKU?",
            "title_ko": "납품받은 라벨 PDF가 해당 품목의 승인 파일과 일치하는지 확인하기",
            "guide_url": f"{PREFLIGHT_ROOT}/packaging/README.md#compare-a-delivered-pdf-with-the-approved-bytes",
            "channel": "source-checkout",
            "required_commit": PREFLIGHT_COMMIT,
            "cwd": "packages/packaging",
            "requires": "Use Python 3.12 or 3.13 in packages/packaging at the linked commit. "
                        "This standalone example is separate from the installed package. Replace APPROVED_SHA256 "
                        "with the digest retained after successful validation of the intended SKU and revision. "
                        "Set the delivery path to the received file.",
            "argv": ["python", "-I", "-S", "-B", "examples/check_delivery_pdf.py",
                     "--approved-sha256", "APPROVED_SHA256", "--delivery", "delivery/print.pdf"],
            "decision": "Only exit 0 with status match confirms identical bytes against that approval. "
                        "Hold a mismatch, invalid reference or unreadable delivery. Repeat the check on a "
                        "restored copy. Replaying validation can return an old receipt. The comparison "
                        "cannot verify the printed label or the authenticity of the reference.",
        }
    if domain == "garment":
        return {
            "title": "Does one pattern piece exceed the projector area, or is the layout clipped?",
            "title_ko": "재단 조각 자체가 큰지, 현재 배치가 잘리는지 구별하기",
            "guide_url": f"{GUIDE_ROOT}/garment/README.md#check-whether-an-export-fits-a-projection-area-at-11",
            "channel": "source-checkout",
            "required_commit": GUIDE_COMMIT,
            "cwd": "packages/garment",
            "requires": "Use a fresh checkout at the linked commit and Node.js 24. In packages/garment "
                        "run pnpm install --frozen-lockfile. The earlier preview ZIP lacks cut_fit.",
            "prepare_argv": [
                ["node", "./bin/adp-garment.mjs", "init", "--state", "project.json",
                 "--input", "examples/sandy.json", "--operation-id", "sample-init"],
                ["node", "./bin/adp-garment.mjs", "export", "--state", "project.json",
                 "--out", "plot", "--operation-id", "sample-export"],
            ],
            "sample_files": {
                "area.json": {"unit": "mm", "width_mm": 900, "height_mm": 800,
                              "margin_mm": 10, "origin_mm": [10, 10]},
            },
            "argv": ["node", "./bin/adp-garment.mjs", "check-projection", "--state", "project.json",
                     "--svg", "plot/pattern.svg", "--area", "area.json"],
            "sample_exit": 0,
            "sample_by_pointer": {"/result/status": "mismatch", "/result/reason": "outside_projection_area",
                                  "/result/cut_fit/all_pieces_fit": True},
            "decision": "With this sample, both pieces fit individually but the layout clips. "
                        "Only result.status=pass confirms the stated placement. When cut_fit is present, "
                        "inspect each piece's excess_mm for a size problem. A missing or null cut_fit "
                        "leaves individual fit unknown. Keep orientation fixed. No optical check.",
        }
    if domain == "genealogy":
        return {
            "title": "Why does a GEDCOM photo appear missing when the filename looks right?",
            "title_ko": "파일명이 같아 보여도 GEDCOM 사진이 누락되는 이유 확인하기",
            "guide_url": f"{GUIDE_ROOT}/genealogy/README.md#diagnose-accented-filenames-after-a-move",
            "channel": "installed-release",
            "library_id": "genealogy-media",
            "tag": "v0.1.0a1",
            "requires": "Use adp-genealogy from the genealogy-media v0.1.0a1 release and a received "
                        "GEDCOM 7 tree with its own local media folder. Use the actual two paths.",
            "argv": ["adp-genealogy", "inspect", "--ged", "received/family.ged", "--media-root", "received"],
            "decision": "Even on exit 0 inspect every files entry. A missing_or_excluded status and null "
                        "sha256 leave that reference unverified. Compare the stored filename with the "
                        "actual directory entry, including Unicode spelling. Require a trusted original "
                        "digest and one match before considering a repair. Preserve the originals.",
        }
    return None


def related_links(items, korean=False):
    title = "title_ko" if korean else "title"
    return "<ul>" + "".join(
        f'<li><a href="{escape(item["url"])}#related-check">{escape(check[title])}</a></li>'
        for item in items if (check := item.get("related_check"))
    ) + "</ul>"


def render_related(item):
    check = item.get("related_check")
    if not check:
        return ""
    command = escape(json.dumps(check["argv"], ensure_ascii=False))
    setup = ""
    if "prepare_argv" in check:
        steps = escape(json.dumps(check["prepare_argv"], indent=2))
        area = escape(json.dumps(check["sample_files"]["area.json"]))
        setup = (
            '<p>In the fresh checkout, run these two argument lists in order. Stop if either fails.</p>'
            f'<pre><code>{steps}</code></pre><p>Save the following as <code>area.json</code>.</p>'
            f'<pre><code>{area}</code></pre>'
        )
    return (
        f'<aside id="related-check"><h2>{escape(check["title"])}</h2>'
        f'<p>{escape(check["requires"])}</p>'
        f'<p><a href="{escape(check["guide_url"])}">Instructions</a> · '
        '<a href="check.json">Command and decision in JSON</a> under <code>related_check</code></p>'
        f'{setup}<pre><code>{command}</code></pre><p>{escape(check["decision"])}</p></aside>'
    )


def guides(preview, routes, base):
    """Require fresh evidence before reusing the sample results with another ZIP."""
    if preview["archive_sha256"] != EXAMPLE_DIGEST or set(preview["profiles"]) != set(CASES):
        raise ValueError("Recheck example results for this source archive")
    result = []
    for route in routes["workflows"]:
        domain = route["domain"]
        title, ko, setup, prepare, observation = CASES[domain]
        argv = route["argv"]
        prefix = (["node", "./bin/adp-garment.mjs"] if domain == "garment"
                  else [f"adp-{domain}"])
        if not isinstance(argv, list) or not all(isinstance(a, str) and a for a in argv):
            raise ValueError(f"Invalid source arguments for {domain}")
        if argv[:len(prefix)] != prefix or not re.fullmatch("[a-z][a-z0-9-]*", route["operation"]):
            raise ValueError(f"Unexpected executable or operation for {domain}")
        url = f"{base}source/{domain}/"
        check = {}
        if diagnostic := related_check(domain):
            check["related_check"] = diagnostic
        if domain in {"archives", "genealogy", "photo"}:
            check["capability_check"] = {
                "argv": [prefix[0], "capabilities"],
                "required_command": route["operation"],
                "stop_if_missing": True,
            }
        result.append({
            "schema_version": 1, "channel": "source-preview", "source_only": True,
            "domain": domain, "url": url, "json_url": url + "check.json",
            "title": title, "title_ko": ko, "task": route["task"],
            "tag": preview["tag"], "commit": preview["commit"],
            "archive_url": preview["archive_url"], "archive_sha256": preview["archive_sha256"],
            **preview["profiles"][domain], "readme": route["readme"],
            "runtime": "Node.js 24" if domain == "garment" else "Python 3.12",
            "source_directory": "adp-source/" + route["cwd"],
            "setup": setup, "prepare": prepare, "argv_template": argv, **check,
            "inspect": route["result"], "limits": route["limits"],
            "synthetic_observation": observation,
        })
    return result


def links(items, korean=False):
    title = "title_ko" if korean else "title"
    return "<ul>" + "".join(
        f'<li><a href="{escape(item["url"])}">{escape(item[title])}</a></li>'
        for item in items
    ) + "</ul>"


def render(item):
    command = escape(json.dumps(item["argv_template"], ensure_ascii=False, indent=2))
    capability = ""
    if "capability_check" in item:
        check = item["capability_check"]
        capability = (
            f'<p>Run <code>{escape(" ".join(check["argv"]))}</code> in that environment. '
            f'Stop if <code>commands</code> lacks <code>{escape(check["required_command"])}</code>. '
            'The package version alone cannot identify the source workflow.</p>'
        )
    setup = ("pnpm install --frozen-lockfile" if item["domain"] == "garment"
             else "python -m pip install .")
    return f"""<article>
<h1>{escape(item['title'])}</h1>
<p class="intro">{escape(item['task'])}</p>
<p><strong>Source preview only</strong> · {escape(item['tag'])} ·
<a href="check.json">Read requirements and command arguments as JSON</a></p>
<h2>Check your input</h2>
<p>{escape(item['requires'])}</p>
<h3>Outside this check</h3>
<p>{escape(item['not_for'])}</p>
<h2>Prepare a separate environment</h2>
<p>The previous installers lack this command. Check the
<a href="{escape(item['readme'])}">pinned package instructions</a> for dependencies.
Verify the <a href="{escape(item['archive_url'])}">source ZIP</a> against this SHA-256 before extracting it.</p>
<pre><code>{escape(item['archive_sha256'])}</code></pre>
<p>Use {escape(item['runtime'])} in a clean environment for this package.
In <code>{escape(item['source_directory'])}</code>, run <code>{setup}</code>.</p>
{capability}<p>{escape(item['prepare'])}</p>
<h2>Argument template</h2>
<p>Supply your own paths and stored IDs before passing these arguments directly to the process.</p>
<pre><code>{command}</code></pre>
<h2>How to interpret the result</h2>
<p>{escape(item['inspect'])}</p>
<h3>Observed with synthetic data</h3>
<p>{escape(item['synthetic_observation'])}</p>
<p>{escape(item['limits'])}</p>
<p><a href="../../#source-checks">Compare all source checks</a> ·
<a href="../../libraries.json">Find the earlier package releases</a></p>
</article>""" + render_related(item)
