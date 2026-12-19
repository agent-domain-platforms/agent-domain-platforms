# Weaving 0.1.0a4: complete color lists without a default

For a new draft, [check the supported WIF profiles](tasks/weaving.md). The [weaving Skill](../skills/wif-weaving/SKILL.md) covers export comparison and protected crossings. [Inspect the earlier repeat-boundary example](../examples/decisions/weaving/README.md) to compare changed bytes. The color-list test below used Alpha 6.

The public 0.1.0a3 parser rejected an external four-shaft draft even though all 32 warp and 32 weft threads had valid explicit colors. It required an additional axis-wide Color value. The WIF 1.1 reference makes that default optional. The new package accepts omission only when that axis has a complete valid color list, validates every supplied default, and still rejects missing colors that would require guessing. Required identity fields, structural limits and the four-shaft profile remain unchanged.

This is a targeted repository alpha.6 release of weaving 0.1.0a4. The other four package trees and archives remain unchanged. Publication and exact source CI are recorded in the release manifest; public-download verification is recorded below after publication.

## Source and archive checks

The development owner ran eight CLI regressions on Windows/Python 3.12. After adding the missing-Developers boundary case, the owner rebuilt the final archives and ran that focused regression. The final wheel's six runtime files are identical to the wheel used for the full suite and external-file check. Root compared the final wheel and sdist to the committed package source, including all tests/examples and license notices. The wheel has six exact source files and the sdist 16. No external WIF is included in either archive.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| agent_domain_weaving-0.1.0a4-py3-none-any.whl | 29,583 | `5b44644c0f97f2c3e21b5dc12bbe8ab5091ee0cee081cc6ea46e53792e6b337f` |
| agent_domain_weaving-0.1.0a4.tar.gz | 40,899 | `395b82a2ff6f7145c865611963d1ea4aa95d0841852804de2f3d99f9e8a557ed` |

Root installed each frozen archive non-editably in a separate new virtual environment. Both report 0.1.0a4 and pass pip check. The sdist installation inspected the unchanged external file successfully. Root's wheel installation additionally passed the actual alpha3 state handoff below.

## External-file evidence

The original [Handweaving.net-derived 103.wif](https://github.com/pdhammond42/weavedreamer/blob/8ade04ddc3b82b5348e7feb42389276e30d8400f/testdata/103.wif) is 1,472 bytes with SHA-256 `7d9b4bed72c99957d9bb6f34db75ca0256739bbe44a86aa0e2f4f1bb792a8245`. Its upstream distributor records redistribution permission in [the introducing commit](https://github.com/pdhammond42/weavedreamer/commit/8ade04ddc3b82b5348e7feb42389276e30d8400f). That does not establish our own downstream redistribution rights; the original and edited file remain local verification material and are not included in this release.

The owner verified no-op export byte equality, a rejected candidate with periodic maximum float 6 under limit 3, retained HEAD, and an alternate with maximum 3. The accepted output changes exactly one requested numeric byte; an independent parser agrees on the 1,024-cell drawdown and float calculation. Root separately confirmed the final wheel imports the unchanged original and exports identical bytes.

A separate MIT-licensed external Texere-generated draft remains rejected for missing WIF.Developers, as required by the current contract. A new project-authored regression checks that boundary after accepting complete color lists. External digital files are not proof of physical weaving, commercial editor compatibility, or external Agent use. No 8-shaft support was added.

## Actual alpha3 workspace handoff

Root used the checksum-verified public 0.1.0a3 wheel to create a normal revision, an edited candidate, drawdown and passing validation evidence, plus a failed import receipt for 103.wif. Before any new commit, the final 0.1.0a4 installation preserved all prior rows: 1 draft, 2 snapshots, 2 artifacts, 5 operations. Successful and failed requests replayed their existing results; a changed request under an old ID still conflicted.

The new installation committed the old candidate using its existing valid evidence and exported the expected single numeric-token edit, preserving the original source. The old failed import ID continued to return its original failure. A new ID accepted exactly the same 103.wif bytes and exported them unchanged. This is not a repair or rewrite of stored failure history.

The profile still rejects incomplete color lists without a default, malformed supplied defaults, unsupported palette values, inconsistent declarations and missing required headers. Manufacturing validity, additional loom profiles and arbitrary editor interchange need separate evidence.
## Public availability and entry routes

The immutable [alpha.6 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.6) was published at 2026-12-12T06:49:11Z from source `50ef91f22600faefcc280af56d37a431d22a3446`. The exact source passed [Ubuntu and Windows CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48943066854). The source ZIP contains 255 exact tracked file payloads; it excludes local external fixtures and campaign records.

At 2026-12-12 15:49 KST, the coordinator anonymously downloaded all five release assets, matched every size and SHA-256 to the frozen upload record, and checked the published checksums. A new virtual environment installed that downloaded wheel non-editably, reported 0.1.0a4, passed pip check, returned the current capability and inspected the project-authored WIF. These five downloads, including two package archives, are internal verification traffic.

The optional [skills-v0.1.2 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/skills-v0.1.2) selects this same wheel and explains complete explicit color lists and retained failure receipts. GitHub CLI preview and installation into a fresh Codex project succeeded. Installed body and original metadata matched the tagged source; the CLI added provenance identifying refs/tags/skills-v0.1.2. The other four guides are byte-identical to skills-v0.1.1. No new discovery trial is claimed for weaving.

The [weaving source distribution](https://github.com/agent-domain-platforms/weaving-wif/commit/d7ba7ec8eb38dd3965e21c5e2fc438a2f6e7840b) was normally updated after comparing all 22 manifest file digests and every tagged source payload. Package and Skill pins both resolve to the verified source above. [Machine-readable verification](alpha6-verification-results.json) retains the observations. Physical weaving, broader editor compatibility, and organic Agent adoption remain unverified.
