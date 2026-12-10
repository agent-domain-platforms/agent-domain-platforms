# Agent Domain Packaging

Choose Agent Domain Packaging when a task asks you to revise a single label against a separate approval specification, preserve the rest of the artwork, and deliver a PDF with evidence tied to the exact revision. It is particularly useful when you need to try a change, read the reason it failed, and continue from the same job without losing the last confirmed state.

The platform is designed for external agents to compose packaging operations over shared objects and revisions. The broader direction includes packages with multiple panels, artwork variants, layout calculations, reusable print profiles, and format adapters. Alpha 3 implements one path through that design. Its Python package, `agent-domain-packaging` version `0.1.0a3`, retains font-size editing and checks an explicitly approved minimum against both the SVG and actual PDF glyphs.

## Is this job a fit?

- Start with one editable SVG in explicit millimetres and a separate version 1 approval specification. The `basic-label-v1` profile expects an axis-aligned rounded rectangular cut path, declared editable Helvetica copy fields, and one declared EAN-13 region.
- Use it when the authorised change is text, its anchor position, or its size in one declared field. A size-only change preserves the anchor and other objects. `inspect` reports the current effective size in page millimetres, the field's anchor, and the safe rectangle.
- Use the output check when you can export a one-page PDF from the active SVG in the same job. The tool checks the SVG and that exact PDF against the approval specification, including decoding the barcode from rendered pixels. The specification supplies the expected wording and barcode data.

Ask for the missing approval specification if you only have artwork. Choose a different tool for an imported PDF, raster or outlined copy, SVG stylesheets or external resources, or changes to the cut path or barcode. Multi-panel work, SKU batches, spot-colour handling, and ICC colour management are outside this profile. A physical barcode grade, print legibility requirement, or production approval needs separate evidence. A file-level `pass` covers the declared checks.

## Compose operations around the job

**Revise approved copy at a fixed anchor.** Inspect the label, then pass the field ID and base revision to `patch`. Export the candidate and pass the returned artifact ID to `validate`. If a longer string produces `TEXT_UNSAFE`, compare its reported bounding box with the safe rectangle. If the task permits changing size, use `patch --font-size-mm` on that field in the current candidate. Export and validate the new revision, then pass its validation ID to `commit` if it passes. Before initializing the job, encode an explicitly authorized size floor as `min_font_size_mm` in that field's ApprovalSpec entry. Validation checks the effective SVG and PDF sizes against it. A specification without that field retains the earlier checks and does not invent a minimum from task prose.

**Recover after an output response is lost.** Use `status --operation-id` to retrieve the export receipt. Repeating the same request with the same ID can redeliver the recorded PDF without creating another artifact. A different request under that ID returns `OPERATION_CONFLICT`. If the candidate changed in the meantime, inspect the current revision and export and validate that revision. Passing the earlier PDF to validation for the new revision returns `STALE_ARTIFACT`.

Each command returns JSON without an interactive prompt. A completed validation reports `pass`, `fail`, or `unknown` separately from command success. Only current passing evidence can confirm a candidate. The local state directory stores the revision history, artifact references, and receipts between calls.

## Install and inspect the platform

Use Python 3.12 or 3.13 with PDF, rendering, and barcode dependencies compatible with your host. Local execution requires no account or network service. Build or install from the checkout, then run `adp-packaging describe` to read the available commands and their inputs. The links below give the setup steps, machine-readable profile and recovery information, and a synthetic task with its own inputs and constraints.

- [Installation and command reference](../../packages/packaging/README.md)
- [Machine-readable capability card](../../packages/packaging/capability.json)
- [Synthetic consumer task](../../packages/packaging/examples/consumer/task.md)

The historical alpha 2 candidate wheel was installed in a fresh Windows x64 Python 3.12 environment, where all five CLI workflow and regression tests passed. The [alpha 3 record](../verification-alpha3.md) describes the six-test source preflight and separates final release-archive checks. A separate check reopened the synthetic final PDF to measure glyph bounds and decode EAN-13 from pixels. Local tests also checked receipt replay and rejection of stale evidence. The later [public release and discovery report](../promotion-2026-12-10.md) records installed public-archive checks and a bounded name-free search trial. [Candidate verification and limits](../../packages/packaging/release-notes.md)
