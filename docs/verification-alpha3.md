# Alpha 3 verification

**Later independent-consumer finding:** four public alpha 3 tasks passed and publishing was partial. Its package validation accepted text whose actual glyph ink crossed a declared field boundary. The [consumer report](alpha3-consumer-results.md) and [issue 1](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/1) qualify the earlier scripted checks below; they did not establish strict glyph-ink containment. The original outcomes are retained separately from any corrected-version recheck.

The release identities are Python `0.1.0a3` and Node `0.1.0-alpha.3`. Alpha 3 retains the five domain profiles and their state schemas. It improves the information and checks an external agent uses to continue a job.

| Platform | Alpha 3 change |
| --- | --- |
| Publishing | Typed references for subsequent edits, malformed-input diagnostics and explicit receipt-recovery instructions |
| Weaving | Color-range parsing accepts boundary whitespace while rejecting split numeric digits |
| Garment | Damaged committed settings and candidate/evidence links are rejected before further edits or export |
| Packaging | An explicitly approved minimum font size is checked in both SVG and actual PDF glyphs; oversized numeric inputs are rejected normally |
| Stained glass | Current file delivery is separate from historical receipts; observation releases the database lock, rejects non-regular targets and supports exact export recovery |

## Published release and final source gate

[Alpha 3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3) was published as an immutable GitHub prerelease on December 10, 2026 at 11:57:30 KST. Its 12 attached files comprise nine package archives, one full source ZIP, `release-manifest.json` and `SHA256SUMS`. The final source commit is `1f7bba9144adb5e41258e6be2a3da390a6bb956a`.

The [final-source CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48459224222) passed **41 top-level tests per OS** and built the archives on Ubuntu and Windows with the alpha 3 package identities. The per-domain counts below are unchanged from the preflight. The nine staged package payloads and all 142 source-ZIP files were compared with that frozen source before publication. The source ZIP has SHA-256 `0a4f15cf245d672b384dae67ce1524d1e399b90e15bb64e61da89ee2c245e23b`.

After publication, anonymous requests returned HTTP 200 for all ten archives, the manifest, checksum file, tagged index and five tagged capability cards. Every archive's size and SHA-256 matched the published manifest, checksum file and prepublication audit. The public tag resolved to the final source commit. The [machine-readable artifact record](alpha3-artifact-verification.json) preserves these observations separately from source tests.

Five fresh consumer environments then installed the downloaded and verified files: four Python wheels and the garment npm archive. All five installed names, versions and capability responses matched the public tagged contracts. This Windows run used Python 3.12.0, Node 24.22.3 and npm 11.6.2. It checked each index installation URL and supplied the verified local download to the installer; it was not a separate execution of every remote-URL install command. This run establishes installed capability access, not completion of the domain workflows or independent platform selection.

## Published-archive domain workflows

The five domain owners each completed one scripted synthetic workflow from a fresh, non-editable installation of the public alpha 3 archive. The Python workflows used the four source distributions; garment used the npm archive. These checks are separate from the wheel capability checks above. All workflows ran on Windows, used at least two domain operations, observed an intentional failure with the prior committed state preserved, recovered using current evidence, and independently read the final output.

| Platform | Composed work and failure recovery | Independent output check |
| --- | --- | --- |
| Publishing | Read typed edit references, change text and an approved image, exchange card slots, reject overflowing copy, then use the authorized fallback | One A4 PDF; SKU-B left and SKU-A right; text, positions and decoded source-image pixels matched |
| Weaving | Change threading and treadling, reject an unbounded repeating float and stale evidence, then commit an alternative | Drawdown and floats matched a separate parser; exactly two requested bytes changed in the 1,305-byte WIF; other metadata and formatting remained intact |
| Garment | Continue actual public alpha 2 state in alpha 3; edit waist, waist-to-floor and allowance; reject stale evidence and damaged committed settings | Separate SVG/JSON geometry checks confirmed 825 mm waistband connection, 587.5 mm nominal length and removal of allowance paths |
| Packaging | Reject a 4.0 mm candidate under a 4.25 mm approved minimum, preserve the previous PDF, then repair copy, position and size and validate the new candidate PDF | Actual PDF glyph size 4.2500005 mm, anchor (33, 29) mm, EAN-13 `7312345678909`, and unchanged pixels outside the edited region |
| Stained glass | Move a shared seam, reject excess amber area, recover by assigning an existing cobalt material, then detect and recover missing/altered exports | Separate SVG/DXF readers confirmed the 144 × 90 mm panel, seam at x=96 mm, piece areas 8,640/4,320 mm², material labels and exact restored export bytes |

The [workflow evidence summary](alpha3-workflow-results.json) identifies the archive digests, outcome checks, retained-record hashes and limits. Each row is one supplied-package workflow; its CLI calls and numerical assertions are not independent trials. The owners knew their implementations and the packages were explicitly supplied. This is release verification, not a new independent-agent selection experiment.

The weaving file also passed `dtx-to-wif 4.7.1` when supplied through an explicit UTF-8-sig text stream. Its default Windows CP949 path failed on the same file's UTF-8 BOM. No bytes were normalized to make the stream check pass; interoperability here is limited to that documented reader path. The packaging harness's first attempt failed because it treated a string as a `Path`; the corrected harness passed from a fresh state without changing the published package. Garment's installation-provenance helper required a correction from `sha512:` to the standard `sha512-` SRI delimiter. Both harness issues remain in the evidence; neither is counted as a product fix or a separate successful workflow. Windows FIFO/symlink subcases and physical production were outside these installed-workflow checks.

## Earlier source preflight

Commit `f02e1f1bd95112ddc2a5d426d53de28bee1cf516` passed [Ubuntu and Windows source checks and package builds](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237) on December 10, 2026. This preflight ran **41 top-level tests per OS** while the local candidate still carried alpha 2 package identities. It establishes the recorded source behavior before the alpha 3 version and documentation changes; it is separate from verification of the final release archives.

| Platform | Top-level tests per OS |
| --- | ---: |
| Publishing | 4 |
| Weaving | 7 |
| Garment | 4 |
| Packaging | 6 |
| Stained glass | 20 |

The preceding [candidate run](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48455508494) passed on Ubuntu and failed two Windows test subcases before their export-replay assertions. The test compared a symlink target's path spelling and did not account for the Windows extended-path prefix. The correction compares actual file identity while retaining the symlink and replay checks. Operating-system-dependent subcases are not additional independent trials and do not imply identical FIFO or symlink coverage on every host.

The package release notes retain the separate public alpha 1/2 archive handoffs, new synthetic task inputs, independent output readers and local corrected-candidate checks. The unchanged [alpha 2 verification record](verification.md) describes its original 33-test release gate and installed archives. The earlier named-package consumers and the five name-free public searches are also historical alpha 2 observations, not alpha 3 outcomes.

## Verify the released artifacts

Use the [versioned alpha 3 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3), its external `release-manifest.json` and `SHA256SUMS` to establish availability, exact source commit, hosted gate and archive digests. The [live verification record](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/main/docs/verification-alpha3.md) is updated with observations from the final published files. A tagged source snapshot cannot embed its own commit ID or source-ZIP digest.

To reproduce the artifact check, download the public archives, match their sizes and digests, install in fresh consumer environments, and compare the installed capability cards with the tag-pinned contracts. Runtime and example checks must identify the exact archive they exercised. A source gate, a successful metadata query and a completed domain workflow are separate evidence conditions.

Packaging's validator identity becomes `basic-label-v1@0.1.0a3+font-floor.1`. Retained states and receipts remain readable, but accepting a new candidate requires fresh validation under that validator with a new operation ID. Do not relabel a local corrected-alpha-2 result as evidence from a public alpha 3 archive.

Public discovery, selection after exposure, completed use and adoption remain separate measurements. This software verification does not establish physical manufacturing suitability, garment fit, printing certification, general interchange or concurrent-writer durability.
