# Packaging release notes

## Alpha.4 · Python 0.1.0a4

- `validate` can check approved digital EAN-13 side clearances in the exact rendered PDF while independently preserving the decoded-data check. Results give the required strip and observed intrusion in page millimetres. Intrusion or an unmeasurable required strip cannot authorize a commit.
- Experimental `derive-sku` generates an unconfirmed label from a canonical template and an external SKU approval spec. Each SKU has a separate state, receipt, output and validation. The declared visible SKU and approved copy are checked against SVG and PDF. Barcode data is decoded from the final PDF.
- Existing specs without opt-in rules and prior local state remain readable. New commits require fresh evidence under `basic-label-v1@0.1.0a4+quiet-zone.1`; older receipts are historical.
- The [two CLI examples](README.md#alpha4-cli-examples) use original synthetic files. The [regression suite](tests/test_cli_workflows.py) covers same-value decode with clear and obstructed zones, insufficient raster resolution, SKU proof isolation, swapped inputs, retries and preservation. The profile does not certify physical printing, arbitrary external PDFs, or production/GS1 approval.

## Alpha.3 · Python 0.1.0a3

An approved copy field can declare a positive `min_font_size_mm` in ApprovalSpec v1. Validation now compares the source field and the exported PDF glyphs with that floor. It emits `FONT_TOO_SMALL` for a measured violation and withholds confirmation if the PDF measurement is unavailable. Existing specs with no floor keep their prior checks. Validation evidence from the earlier rule set is still readable. A new commit requires fresh evidence.

A JSON integer in a numeric approval field can exceed the supported floating-point range. Such a value, for example 10 to the power of 309, now returns `UNSUPPORTED_INPUT` and a recoverable failed receipt. Existing state and receipts remain readable. The validator is `basic-label-v1@0.1.0a3+font-floor.1`. For a new commit, validate the current revision and PDF under a new operation ID. Earlier evidence is retained in the job history.

### Verification and scope

The [candidate source CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237) passed the build and 41 tests on each of Ubuntu and Windows, including six packaging tests on each runner. It ran on commit `f02e1f1bd95112ddc2a5d426d53de28bee1cf516` before the package version bump. Use the alpha.3 release manifest and checksums to verify downloads separately.

The local regression preserved the committed revision when a geometrically safe 4.0 mm candidate failed the declared 4.25 mm floor in both SVG and PDF. A new output at 4.25 mm passed and was confirmed. The PDF comparison uses a maximum 0.0001 mm allowance for decimal and matrix roundoff. The floor applies to nominal typographic size after supported transforms, independently of glyph ink size and the cut tolerance.

The existing single-label `basic-label-v1` profile applies. Printer legibility, physical barcode grade, and production approval need separate evidence. Multi-panel and SKU operations are future platform work. The [consumer task](examples/consumer/task.md) provides synthetic inputs.

### Installation

Use the [GitHub release v0.1.0-alpha.3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3) to locate the wheel or source distribution, and check the selected archive against `release-manifest.json` and `SHA256SUMS` from that release. Install the verified wheel in a compatible Python environment:

```console
python -m pip install ./agent_domain_packaging-0.1.0a3-py3-none-any.whl
adp-packaging describe
```

See [README](README.md) for source installation and runtime requirements.

## Alpha.2 · Python 0.1.0a2 · December 10, 2026

### Changes

- `patch --font-size-mm` edits the effective page size of one declared Helvetica copy field. A size-only edit keeps its anchor, text, and unrelated objects. `inspect` exposes the current size in millimetres alongside each editable field.
- A size change creates a candidate revision. Its old PDF and validation references cannot authorize a new commit. After a lost response, use `status --operation-id` to recover the receipt or retry the exact request. Changing the size under the same operation ID returns `OPERATION_CONFLICT`.
- Alpha.1 revisions and receipts remain readable. Old patch requests without a size option retain the same request fingerprint. A new commit after upgrading requires a freshly run validation using a new operation ID.

### Verification

Five CLI workflow and regression tests passed on Windows x64 with Python 3.12. The synthetic workflow replaced the approved text, observed `TEXT_UNSAFE` in the PDF, kept the anchor at (35, 27) mm, reduced the size from 5 mm to 4.5 mm, and re-exported and committed the passing candidate. The independent PDF check reopened delivered bytes, measured the size change from actual glyph bounds, checked that non-target pixels were unchanged, and decoded EAN-13 from rendered pixels. Receipt replay, changed payload conflicts, unsupported input, tampered PDFs, stale evidence, and preservation of the committed revision on failure were also exercised.

A separate local check used an alpha.1 wheel and an alpha.2 source invocation on the same state. The original receipt replayed without a new revision. Alpha.2 rejected the old validator's evidence and confirmed the same candidate after fresh validation. A uniformly scaled SVG field also produced the requested effective size.

Additional Windows x64 and Python 3.12 verification on 2026-12-10 used a fresh environment installed directly from the published alpha.2 sdist. On a newly authored synthetic label, the actual PDF glyph right edge moved from 108.78 mm to 107.33 mm across the 108 mm safety boundary. The fixed anchor and all pixels outside the edited text region were preserved. The final PDF barcode decoded from pixels. A negative control with the approved printed digits and different encoded bars was rejected. Explicit SVG clipping was rejected at import. A separate PDF adapter probe reported an actually clipped PDF as `unknown`.

A separate clean-install check imported a real alpha.1 state created by the published wheel into the published alpha.2 sdist installation. The stored receipt replayed unchanged. A changed request under the same operation ID conflicted. Alpha.2 refused stale validation while preserving the prior committed revision, then accepted fresh evidence and confirmed the candidate. The archive installation and state checks are separate from repository source tests.

The noninteractive check distinguished a completed validation with a failing verdict from command rejection. In one Windows interruption probe the process exited without JSON. The operation receipt was absent, and replaying the request recorded a verdict while preserving the committed state. On the published alpha.2, a 4.0 mm candidate passed file validation while failing the external 4.25 mm minimum in task-level review. Alpha.2 rejected a nonpositive size and the then-unsupported minimum-size key. This baseline exposed the need for the declared rule added in alpha.3.

See the [historical alpha.2 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2) for its archives and consolidated verification record.
