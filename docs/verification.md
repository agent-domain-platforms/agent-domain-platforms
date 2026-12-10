# Alpha 2 verification

Verification date: 2026-12-10, Asia/Seoul. Prerelease: `0.1.0-alpha.2`; Python packages use `0.1.0a2`.

## Integrated source checks

The repository command `python tools/release.py check` completed with exit code 0 on Windows, Python 3.12.0 and Node.js 24.22.3. It ran **33 tests with no failures or skips** after the consumer-reported help and SVG-description fixes. Python packages used separate environments; garment used the checked-in dependency lockfile. Publishing used Typst 0.15.1 and the digest-pinned Noto Sans KR font.

The [check summary](alpha2-check-results.json) records the condition and retained log digest. The [build comparison](alpha2-build-equivalence.json) records all nine consolidated package archives: each has the same file names and member bytes as its final package-level candidate. Container metadata can change an archive's outer digest. This does not replace the separate public download and install check.

| Package | Tests | Added behavior and checked invariants |
| --- | --- | --- |
| Publishing | 3 | Complete-card slot exchange composes with text/image changes; overflow preserves HEAD; candidate-specific PDF text, placement and pixels; stale evidence and exact commit retry |
| Weaving | 6 | Warp threading and treadling candidates compose; repeat-float failure and alternative recovery; exact WIF token edits; stale evidence, export retry and redirected CP949 help |
| Garment | 4 | Waist-to-floor, waist and allowance edits preserve state linkage; independent SVG/JSON geometry; bounds, stale artifacts/evidence and receipts |
| Packaging | 5 | Approved Helvetica size change recovers a copy overflow while preserving anchor; PDF glyph bounds, unchanged non-target pixels and pixel-decoded EAN-13; stale evidence and retry |
| Stained glass | 15 | Seam move and existing-material reassignment compose; zero-area registered material survives; SVG/DXF coordinates and material labels; failed HEAD preservation and receipts |

## Installed-package consumer checks

Fresh gpt-6.2-sol consumer contexts received public documentation, synthetic task inputs and a named candidate archive. They did not receive implementation source or internal tests. The [consumer report](alpha2-consumer-results.md) and [machine-readable record](alpha2-consumer-results.json) retain archive and output hashes, trial conditions, failures and rechecks.

Six original task attempts are reported: one per domain, plus a separately requested garment attempt after an unsupported 5 mm allowance request. The supported garment attempt used 0 mm. These are different conditions, not a silently corrected single success.

The original weaving consumer needed UTF-8 help as a workaround for a CP949 encoding failure. The original stained-glass output described a nonexistent provenance sidecar. Both defects were corrected, and the same consumers installed rebuilt wheels into new environments and reran their tasks. Those are two rechecks, not two fresh blind trials. The weaving output remained byte-identical; stained-glass geometry and material assignments remained equivalent after correcting the SVG description.

Consumer validation-script errors are retained separately from product failures. These trials establish named-package use under the recorded conditions. They do not establish internet discovery or competitive preference.

## Compatibility and review

Each package's release notes describe a local handoff from an actual alpha 1 archive to alpha 2, including receipt replay and its applicable evidence policy. Packaging requires a fresh validation under its new validator version; it does not silently accept old validator evidence. A separate code review inspected candidate identity, committed-parent checks, artifact freshness and operation-ID conflict handling across all five diffs and found no release-blocking contract regression. The review did not independently rerun every upgrade experiment.

The garment, packaging and stained-glass handoffs used alpha 2 source after reading alpha 1 archive-generated state. Their separate non-editable alpha 2 archive suites are installation checks, not archive-to-archive upgrade experiments. Package-owner full-suite results, the integrated source check and independent consumer tasks are separate evidence conditions. Stained glass ran all 15 tests against an installed wheel before the SVG description correction; the corrected installed wheel received two relevant output tests and the consumer recheck. The final integrated source check included all 15.

The [alpha 1 report](verification-alpha1.md) retains the baseline's 26-test history. Alpha 2 adds operations inside the same declared domain profiles; it does not imply support for arbitrary external files.

## Reproduce

Install Python 3.12 and Node.js 24 with npm. Follow the publishing README to install Typst and the specified font separately, then run:

```sh
python -m pip install build
python tools/release.py check
python tools/release.py build
```

Package READMEs describe individual workflows, non-editable archive installation and runtime constraints. Only synthetic fixtures and declared redistributable material belong to the release. Research corpora, restricted PDFs, fonts, runtimes, caches and dependency trees are excluded.

## Public release evidence

Source commit `2b6a8cfbd77b0eff4cebeac42ee713b96df0d9cd` passed the [hosted Windows and Ubuntu checks and package builds](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48446674233), with 33 tests and no failures or skips on each OS. The [immutable GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2) was published on 2026-12-10 at 10:20 KST. It contains ten payload archives plus a manifest and SHA256SUMS. All uploaded digests matched the local files before publication. The [release record](github-release-results.json) links both versions and their exact-commit hosted gates.

The [anonymous download and installed-package record](github-alpha2-download-check.json) reports matching sizes and SHA-256 for all ten public payloads. Four wheels were installed into separate fresh Python 3.12 environments; the Node archive was installed into a new Node.js 24 consumer project. All five installed capability cards matched the public source ZIP, and all 33 installed workflow tests passed. The corrected stained-glass wheel passed the full 15-test suite in this condition, plus a separate material-recovery replay with independent SVG/DXF parsing. The four Python source distributions were hash-verified, not installed in this check.

Two verification-harness mistakes are retained: an unsupported packaging `--version` call was replaced by the documented `describe` command, and the garment reporter parser initially failed to recognize Node's successful default summary. The original garment run already passed four tests; a subsequent TAP run also passed. These are not additional test cases or hidden product failures. This is installed regression and example verification, separate from the independent consumer trials above. [Public documentation and release links](github-alpha2-linkcheck.json) were also checked anonymously.

The [publication and discovery report](promotion-2026-12-10.md) records one separate fresh public, name-free trial for each domain after publication. The project appeared in none of the five reported result sets and was selected in none; agents proposed existing libraries plus custom wrappers. This is not rejection after an exposed comparison. The external directory suggestion was submitted, with acceptance and indexing unconfirmed. [Query and choice records](agent-discovery-2026-12-10.json) keep these outcomes separate from installed execution.

Manufacturing suitability, physical weaving, garment fit, glass fabrication, print certification, general interoperability, concurrent writers and general power-loss durability remain outside these results.
