# Alpha 1 historical verification

Verification date: 2026-12-10 (Asia/Seoul). Release: `0.1.0-alpha.1` (Python distributions use `0.1.0a1`).

## Observed results

Final source checks on Windows, Python 3.12.0 and Node 24.22.3 passed **26 tests with no skips**. Each package also underwent an isolated wheel or tarball installation check. Archives were rebuilt after the reported fixes; their contents are compared with final source before upload.

| Package | Final suite | Observed workflow evidence |
| --- | --- | --- |
| Publishing | 2/2 | Overflow recovery preserves head; text/image edit orders reach equal PDF hashes; stale evidence and duplicate commit rejected; independent PDF text, geometry and pixels checked |
| Weaving | 4/4 | Failed float candidate then alternative commit; finite/repeat audit; byte-preserving WIF export; no-op, unsupported input, stale evidence and interrupted-export retry |
| Garment | 4/4 | Waist and allowance revisions; independent SVG/JSON geometry; eight-vertex bevel regression; stale artifacts/evidence, unchanged head and retries |
| Packaging | 5/5 | Approved copy replacement then safe-area correction; actual PDF text and pixel-decoded EAN-13; response-loss replay; stale/tampered artifacts and unsupported specifications |
| Stained glass | 11/11 | Scale and shared-seam/material-limit workflows; SVG/DXF reread; stale evidence and retries; large-coordinate, thin-vertex and false-overlap regressions |

An additional garment geometry sweep covered 216 supported settings and passed after correcting the bevelled allowance check. This is software geometry evidence, not physical fit evidence.

## Corrections during review

- Publishing: promoted `pypdf` to a runtime dependency so a plain wheel install can render and inspect output.
- Garment: corrected the rectangular allowance assumption to the actual bevelled outline and corrected the workflow fixture's required settings.
- Packaging: rejected unsupported approval-specification versions/unknown constraints; distinguished fonts used to draw text from unused PDF resources.
- Stained glass: preserved float coordinates in SVG, retained distinct nearby vertices in the independent reader, and measured intersection area directly to avoid large-coordinate overlap cancellation.

## Reproduce

Install Python 3.12 and Node 24 with npm, then follow the publishing README for Typst 0.15.1 and the digest-pinned Noto Sans KR font. From the repository root:

```sh
python -m pip install build
python tools/release.py check
python tools/release.py build
```

The checker creates separate Python environments and uses the checked-in Node dependency lockfile. Package READMEs provide individual commands and public CLI workflows. Download hashes are recorded in the distribution's `releases.json` and `downloads/SHA256SUMS`.

## Evidence limits

The suites verify supported synthetic profiles, composition, state/evidence linkage, retries and exported files. No public agent-discovery or voluntary selection experiment has been completed. General file compatibility, physical weaving, garment fit, glass fabrication and print certification are not established. Single-writer limits remain documented; no general power-loss or distributed transaction guarantee is claimed.

On 2026-12-10, source commit `59b7593d5ee60d50cad934a60d33ce69cabeb1a3` passed [hosted Windows and Ubuntu checks and package builds](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48446656397). The [immutable alpha 1 GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.1) was published at 10:19 KST with ten payload archives, a manifest and SHA256SUMS. The [anonymous GitHub download and fresh-install receipt](github-alpha1-download-check.json) records matching sizes and SHA-256 for all ten payloads and successful capability commands from all five fresh package installs. The four Python installs also passed pip check. The preceding Sites distribution check is a separate evidence condition.

Only synthetic fixtures and declared original/redistributable material are included. Research corpora, actual pattern PDFs, fonts, upstream runtimes and dependency trees are excluded; separately installed dependencies retain their own licenses.
