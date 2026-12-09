# Alpha 2 independent consumer results

[Machine-readable results](alpha2-consumer-results.json) · [Evaluation protocol](alpha2-evaluation-protocol.md)

The independent consumer agents used gpt-6.2-sol on Windows. Each trial used a named local candidate archive installed into a fresh consumer environment. The reported hashes identify the bytes consumed by each trial.

These results summarize the public documents, synthetic inputs and task constraints identified in the retained records. Verbatim prompt transcripts are unavailable across the full set of trials.

A named local installation measures use of the supplied package and CLI composition. Internet discovery, competitive selection, adoption, and physical manufacturing were outside the scope. The candidate evidence was collected before a GitHub Release or hosted CI run existed.

Evidence paths and SHA-256 digests refer to retained local records. They are repository-relative trace references. This summary is the public record.

| Trial | Outcome | Archive SHA-256 |
| --- | --- | --- |
| Publishing 1 | Completed | `ce7d465631233e37b381e872ffed98b49f754fa72fa0fc1907cf3baedc389f9b` |
| Weaving 1 | Completed with UTF-8 help workaround | `dbb7880ba497dcfc43bcb8b52c56442507c6da071608aae308214a485006e781` |
| Garment 1 | Original 5 mm requirement unsupported | `3dacba3074842d45ac03768aadf0b3d23eb1b20d8c3771847a9b86edcec75490` |
| Garment 2 | Completed with separately requested 0 mm condition | `3dacba3074842d45ac03768aadf0b3d23eb1b20d8c3771847a9b86edcec75490` |
| Packaging 1 | Completed | `30afd7ebd55cb495db542fde2f607e16ba1fa5b14c23d98da208c1b59638c804` |
| Stained glass 1 | Completed with an SVG wording defect | `239271fa2ad66dd62b048a2c9a464ba119da747807ac82f167f0ef6408f80b06` |

## Publishing trial 1

The consumer used `agent_domain_publishing-0.1.0a2-py3-none-any.whl` on Windows, Python 3.12.0 and Typst 0.15.1.

Public README, capability JSON and preassigned synthetic slot-swap task. The report excludes implementation code and tests.

Correct SKU-A copy and image, exchange product card slots, and deliver the rendered catalog.

Patch SKU-A name and image → validate → swap slots → patch description → validate → commit → export and inspect.

- The swap preserved the product data digest and changed the candidate digest. The pre-swap validation was rejected at commit with VALIDATION_STALE (exit 1).
- The 100-uppercase-W description failed validation with DESCRIPTION_OVERFLOW (exit 0 with passed=false) at the right card. Commit returned VALIDATION_FAILED (exit 1). Both failures preserved the initial HEAD.
- The consumer's first independent PDF script exited 1 because it omitted the leading slash from PDF image resource names. The script was corrected and passed on rerun.

Used the approved alternate description and fresh evidence. The exact commit replay and status receipt matched the original, with one revision increment.

The A4 PDF parser and render confirmed left SKU-B and right SKU-A, one occurrence each, approved SKU-A copy and image, preserved SKU, price and specifications, unchanged SKU-B content and decoded pixels, and unchanged slot frames. Decoded 700 × 300 RGB pixels matched the approved PNGs. The file digest matched validation and export.

| Output | Status | SHA-256 |
| --- | --- | --- |
| `pdf-5359c60090ec63a462a981b36acc91b9ac1102ab64c6d636385937350ea23e99.pdf` | Final | `5359c60090ec63a462a981b36acc91b9ac1102ab64c6d636385937350ea23e99` |

Command log `.release-validation/consumer-publishing/commands.jsonl` · SHA-256 `243dcfa87e582166500fecf1a4fb4b696d341eb32b8292f4ffa3f5dc736973a0`

## Weaving trial 1

The consumer used `agent_domain_weaving-0.1.0a2-py3-none-any.whl` on Windows, Python 3.12.0.

Public README, capability card, supplied synthetic shaft-reassignment task and WIF, and installed CLI.

Move warp end 3 from shaft 3 to shaft 1, choose a treadle for pick 2 that satisfies the repeat float policy, and export the WIF.

Import → rethread → branch pick changes → derive drawdown → verify cyclic floats → commit → export.

- Default redirected CP949 help for rethread exited 1 with UnicodeEncodeError for U+2013. Top-level help and capabilities worked. Setting PYTHONIOENCODING=utf-8 made all inspected subcommand help usable without changing the wheel.
- The README table referred to a commit --max-float flag. The installed flag was on verify, which produced the evidence ID consumed by commit.
- Treadle 1 produced an unbounded face float on the fourth warp end. Commit returned VALIDATION_FAILED (exit 2). Trying that proof on the treadle 4 candidate returned EVIDENCE_MISMATCH (exit 2). Both preserved HEAD.

Treadle 4 passed with fresh evidence. Exact patch, commit and export replays returned the original results and identifiers. Commit replay preserved HEAD.

Independent WIF parsing and cyclic calculations of both faces matched the drawdown and every float record for both candidates. The accepted rows were 1011, 1010, 0101, 1011. Maximum bounded run was 3, with zero unbounded runs and violations. Only bytes at offsets 677 and 735 changed, and the input digest was preserved.

| Output | Status | SHA-256 |
| --- | --- | --- |
| `edited.wif` | Final | `7a7b828d454e8782cb215aa44e7caad10f6594c5ecbecdfc7132733c0fd6fe66` |

Command log `.release-validation/consumer-weaving/commands.jsonl` · SHA-256 `943f8d3ce5562d052484b08e5ebe05ed465ca925edbaf83ad2136bc6e8101852`

## Garment trial 1

The consumer used `agent-domain-garment-0.1.0-alpha.2.tgz` on Windows x64, PowerShell 7.7.0, Node.js 24.22.3, npm 11.6.2, Python 3.12.0 for geometry checks.

Public README, capability, synthetic Sandy example and installed CLI. Both trials began from a clean project and used the named tarball.

Set waist-to-floor input to 1180 mm, waist to 790 mm and seam allowance to 5 mm.

Initialize → edit, regenerate, validate and commit length → repeat for waist → attempt seam allowance edit → export the last supported revision.

- npm installation exited 0 with a lodash.get deprecation warning.
- The length candidate's artifact and validation were rejected against the waist candidate with ARTIFACT_STALE and VALIDATION_MISMATCH (exit 1). Status and inspection confirmed the previous committed revision was preserved.
- The 5 mm edit and its same-ID retry each returned UNSUPPORTED_PROFILE (exit 1). Supported seam allowances were 0 and 10 mm. The failed receipt was available and the committed 10 mm revision was preserved.

The successful waist commit replay returned the same result. The original 5 mm requirement remained unmet.

The partial SVG and JSON confirmed the 790 mm waist equivalent, 1180 mm length input and 590 mm nominal finished length. The 10 mm seam offsets persisted on the skirt waist, sides and waistband, with an 11.8 mm hem offset.

| Output | Status | SHA-256 |
| --- | --- | --- |
| `manifest.json` | Partial, 10 mm allowance | `7f09df4ec3ab73865a1d415a96ad2ef22166c975e41b6fdaea54f63d78482401` |
| `pattern.json` | Partial, 10 mm allowance | `57b1a51a8541c7fbb306da51d2be2ae22e456858f6208227b8a4d138ef0892f0` |
| `pattern.svg` | Partial, 10 mm allowance | `23ac384809ec3eee4b80594ab58eacb3f2e34c3b116f7f3622da99b3ed2d8df5` |

Command log `.release-validation/consumer-garment/commands.jsonl` · SHA-256 `a8da7db3a30952619cd926c5156d8567712017ea64e22bb3bfbf33d99a507200`

## Garment trial 2

The consumer used `agent-domain-garment-0.1.0-alpha.2.tgz` on Windows x64, PowerShell 7.7.0, Node.js 24.22.3, npm 11.6.2, Python 3.12.0 for geometry checks.

Public README, capability, synthetic Sandy example and installed CLI. Both trials began from a clean project and used the named tarball.

Repeat from the same synthetic input with waist-to-floor 1180 mm and waist 790 mm. The separate request changed the seam allowance target to 0 mm.

Initialize a separate state → edit, regenerate, validate and commit each of length, waist and allowance → export the committed revision.

- The length candidate's artifact and validation were rejected against the waist candidate with ARTIFACT_STALE and VALIDATION_MISMATCH (exit 1). Status and inspection confirmed the previous committed revision was preserved.

Immediate exact commit replays returned the same revision and left the state file digest unchanged.

The manifest linked the confirmed evidence and target inputs. Independent SVG and JSON sewing and fold coordinates agreed within 0.0051 mm per coordinate. The 790 mm waist equivalent, 540 mm skirt radius length, 50 mm finished waistband width, 590 mm nominal finished length and 813.7 mm waistband length with overlap were checked. Both exports had zero seam allowance paths.

| Output | Status | SHA-256 |
| --- | --- | --- |
| `manifest.json` | Final | `382709b103fe18be517d184cfafae5a07ed6741e9729050f449ed9ce765ac9d9` |
| `pattern.json` | Final | `33632749311e74c88c7726cf3e5fab675da7fd2a0ebff4d202a2b7f7cd674f48` |
| `pattern.svg` | Final | `723d7d0fc431a6860c4c98107e8704e0cfe4667e8500d208f93deb4a5d89d066` |

Command log `.release-validation/consumer-garment/trial-2/commands.jsonl` · SHA-256 `c4fc7046920ce004568ef0f584c0a5743a9766e4c89f65668b5e61ea4691d4d2`

## Packaging trial 1

The consumer used `agent_domain_packaging-0.1.0a2-py3-none-any.whl` on Windows, Python 3.12.0.

Public README, capability descriptor, synthetic consumer task, SVG and approved-copy JSON. The report excludes source, development installation, internal tests, regression expectations and implementer reports.

Replace the label product name with BOTANICAL HAND SOAP REFILL, keep the safe area and other label elements intact, and deliver the PDF plus reopenable CLI state.

Import → patch approved copy → render and validate → adjust font size → render and validate → commit → export and independently inspect.

- The 5 mm candidate put the right glyph edge at 110.345 mm beyond the 106 mm safe-area edge. Validation reported TEXT_UNSAFE and commit returned VALIDATION_FAILED (exit 2), preserving the committed revision.
- A 4.65 mm candidate passed. The consumer selected 4.6 mm for greater clearance within the 4.25 mm minimum constraint.
- The log records three entries each for OPERATION_CONFLICT, STALE_VALIDATION and STALE_ARTIFACT (exit 2). These are log entry counts. Changed arguments under an existing operation ID and earlier evidence against the latest candidate were rejected. The stale evidence attempts left the confirmed revision intact.
- The barcode edit probe returned INVALID_PATCH (exit 2) and preserved state.
- The consumer audit was corrected for a PDFium argument and to inspect fonts that painted text. The unused Times-Roman resource paints no text. The package was unchanged.

Exact size patch and commit replays returned the original results. Fresh evidence was attached to the 4.6 mm candidate before commitment and export.

An independently opened 120 × 100 mm PDF confirmed each text field occupied one line and used Helvetica. Glyph and 600 dpi pixel bounds were inside the safe area. Drawing-operator and raster comparisons confined changes to the product name. An independent barcode crop decoded EAN-13 2345678901234. The exported hash matched the artifact tied to validation and commitment.

| Output | Status | SHA-256 |
| --- | --- | --- |
| `refill-label-final.pdf` | Final | `066326b243866f91e098471cafa353baf24d9b42deefa583c95b5cdf33c5ba54` |

Command log `.release-validation/consumer-packaging/commands.jsonl` · SHA-256 `7963190dc93f3f0c8dc97258902b5d066e14dba7d3a595991a5bf807b23b40a4`

## Stained glass trial 1

The consumer used `agent_domain_stained_glass-0.1.0a2-py3-none-any.whl` on Windows x64, Python 3.12.0.

Named non-editable wheel, public README and capability JSON, the public material-recovery task and two-rectangles JSON, and installed CLI help and capability response. The README demonstrated the same workflow.

Move seam-1 to x = 80 mm, recover the failed material-cap candidate by reassigning left, and export SVG and DXF.

Initialize → move seam → validate and attempt commit → reassign left from amber to blue → validate → commit → query areas → export.

- Moving the seam put 4,800 mm² of amber over its 4,200 mm² cap. Validation returned valid=false with MATERIAL_AREA_LIMIT. Commit returned VALIDATION_FAILED (exit 1).
- Submitting the source candidate's evidence with the reassigned candidate returned VALIDATION_MISMATCH (exit 1). Both rejected commits preserved the original HEAD response and the composition preserved the source candidate.
- The original SVG description said “See provenance sidecar.” The clean export directory contained only the SVG and DXF, and the export receipts gave no sidecar path. The geometry and assigned materials passed the independent check.

The same-ID and same-input material reassignment returned the original candidate and the status receipt matched. Fresh validation with the same amber and blue caps of 4,200 and 6,000 mm² passed and one commit advanced HEAD.

Independent SVG XML and DXF group-record parsing confirmed millimeters, closed pieces in a 100 × 60 mm panel, a full-height shared seam at x = 80 mm, and zero gap and overlap. The emitted vertices gave 4,800 and 1,200 mm² of blue pieces. The committed catalog and area query included amber at zero and blue at 6,000 mm².

| Output | Status | SHA-256 |
| --- | --- | --- |
| `art_cc226b9cbaf57c496dd606113f1fe6fb11ab861301963eb4693e81ad5bc829e1.svg` | Final | `3b2eea18e31a93f54486ce0e49038010f9d63caa8fdb94ad045270b203592290` |
| `art_74984471b7c382231e5a0219c066a2b91bcfb751cbd8d2f3f28efb65d7d7066a.dxf` | Final | `523a5ab0d505070002beac1623ec5cda59842a7dc3945ae501cc5eec5d36b187` |

Command log `.release-validation/consumer-stained-glass/commands.jsonl` · SHA-256 `4f1c046f5041387b1e64982e4d1472bbc8be145c70ae707efdd2003219b705d2`

## Rebuilt archive checks

The same consumers reran their original public tasks with rebuilt archives and fresh installations.

### Weaving same-consumer rebuilt-archive recheck

Passed on Windows, Python 3.12, fresh virtual environment and workspace. The rebuilt archive was `agent_domain_weaving-0.1.0a2-py3-none-any.whl` with SHA-256 `de21ec5d0a5062fafb18eb7da860e4c8f91ad29c57b817e53fdf851fcc96250c`.

- With PYTHONIOENCODING=cp949 and piped stdout and stderr, rethread, verify and commit help each exited 0 with help text and empty stderr. The README and installed help agree that verify takes --max-float and commit takes --evidence.
- The same WIF and task again rejected the treadle 1 candidate with VALIDATION_FAILED and its stale proof with EVIDENCE_MISMATCH (exit 2 in both cases). HEAD was preserved. Treadle 4 passed with a maximum float of 3 crossings. Exact patch, commit and export retries returned the original results.
- Independent parsing reproduced both drawdowns and all float runs. The WIF changed from the input only at offsets 677 and 735. The WIF and all four derived artifacts are byte-identical to the first trial.

| Output | Comparison to first trial | SHA-256 |
| --- | --- | --- |
| `edited.wif` | Byte-identical | `7a7b828d454e8782cb215aa44e7caad10f6594c5ecbecdfc7132733c0fd6fe66` |
| `accepted-drawdown.json` | Byte-identical | `d84513943718ca94ba8d02ad1367e049972df2bbf17796bab61403d21f521c65` |
| `accepted-float.json` | Byte-identical | `d21864bbe544940850596671ba26b9711d40769175c0a6e06ccda10ceabd38b2` |
| `rejected-drawdown.json` | Byte-identical | `88ce851898ff81ee9d62896a77f12713162a518815480f464f92a994c29c024e` |
| `rejected-float.json` | Byte-identical | `94ed6ec026dafe8f3b54f0029c11bedf1ec59b01eff3c3108bec1760a346b7b9` |

Command log `.release-validation/consumer-weaving/recheck/commands.jsonl` · SHA-256 `5893880cef7cb6f6e76203f83248eba4a30e935d38ec460c7a72120b116936b5`

### Stained glass same-consumer rebuilt-archive recheck

Passed on Windows x64, Python 3.12.0, fresh virtual environment and non-editable install. The rebuilt archive was `agent_domain_stained_glass-0.1.0a2-py3-none-any.whl` with SHA-256 `d76bdbe9e29d1f054fda5f118edb62a6a7d49e565ab672bde7535db869ea7d5b`.

- The rebuilt SVG description omits the reference to a provenance sidecar. Both SVG and DXF have new hashes. Independent parsing confirmed the same millimeter units, 100 × 60 mm panel, closed pieces, shared seam at x = 80 mm, zero gap or overlap, and blue piece areas of 4,800 and 1,200 mm². The committed catalog retained amber at zero and blue at 6,000 mm².
- The same synthetic task again exercised the amber cap rejection and stale evidence rejection. Commit returned VALIDATION_FAILED and VALIDATION_MISMATCH (exit 1 in both cases), preserving HEAD. Reassignment replay and status returned the original candidate and receipt. Fresh matching validation led to one commit.
- A consumer harness preparation attempt failed to parse a PowerShell method call before running any CLI commands. The subsequent workflow and independent checks passed.

| Output | Comparison to first trial | SHA-256 |
| --- | --- | --- |
| `art_b2685c142691c863569a1640ceadfc3c1f86901f70f43b21037b676f58972395.svg` | New bytes, same parsed geometry and materials | `652d9c64158027bc129b0df5836606b27ed01996d94a5b153f0834cb6b219371` |
| `art_effa61fbfd2d4f69ff4aec519fc962b704eeda8ffe0d80fc99eb2ae0f5090aac.dxf` | New bytes, same parsed geometry and materials | `907c42476b83a040ce28fec84115e35ab7a743bf013c7dae1d08dde084142dd0` |

Command log `.release-validation/consumer-stained-glass/recheck/commands.jsonl` · SHA-256 `5ed440f61c2d20c72904186936c0f098617f3809b2af5b3e6a658815bdb2d0f1`
