# Alpha 3 verification

The release identities are Python `0.1.0a3` and Node `0.1.0-alpha.3`. Alpha 3 retains the five domain profiles and their state schemas. It improves the information and checks an external agent uses to continue a job.

| Platform | Alpha 3 change |
| --- | --- |
| Publishing | Typed references for subsequent edits, malformed-input diagnostics and explicit receipt-recovery instructions |
| Weaving | Color-range parsing accepts boundary whitespace while rejecting split numeric digits |
| Garment | Damaged committed settings and candidate/evidence links are rejected before further edits or export |
| Packaging | An explicitly approved minimum font size is checked in both SVG and actual PDF glyphs; oversized numeric inputs are rejected normally |
| Stained glass | Current file delivery is separate from historical receipts; observation releases the database lock, rejects non-regular targets and supports exact export recovery |

## Source preflight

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

The final artifact check must download the public archives, match their sizes and digests, install in fresh consumer environments, and compare the installed capability cards with the tag-pinned contracts. Runtime and example checks must identify the exact archive they exercised. A source gate, a successful metadata query and a completed domain workflow are separate evidence conditions.

Packaging's validator identity becomes `basic-label-v1@0.1.0a3+font-floor.1`. Retained states and receipts remain readable, but accepting a new candidate requires fresh validation under that validator with a new operation ID. Do not relabel a local corrected-alpha-2 result as evidence from a public alpha 3 archive.

Public discovery, selection after exposure, completed use and adoption remain separate measurements. This software verification does not establish physical manufacturing suitability, garment fit, printing certification, general interchange or concurrent-writer durability.
