# Packaging 0.1.0a2 release candidate

## Changes

- `patch --font-size-mm` edits the effective page size of one declared Helvetica copy field. A size-only edit keeps its anchor, text, and unrelated objects. `inspect` exposes the current size in millimetres alongside each editable field.
- A size change creates a candidate revision. Its old PDF and validation references cannot authorize a new commit. After a lost response, use `status --operation-id` to recover the receipt or retry the exact request. Changing the size under the same operation ID returns `OPERATION_CONFLICT`.
- Alpha.1 revisions and receipts remain readable. Old patch requests without a size option retain the same request fingerprint. A new commit after upgrading requires a freshly run validation using a new operation ID.

## Verification

Five CLI workflow and regression tests passed on Windows x64 with Python 3.12. The synthetic workflow replaced the approved text, observed `TEXT_UNSAFE` in the PDF, kept the anchor at (35, 27) mm, reduced the size from 5 mm to 4.5 mm, and re-exported and committed the passing candidate. The independent PDF check reopened delivered bytes, measured the size change from actual glyph bounds, checked that non-target pixels were unchanged, and decoded EAN-13 from rendered pixels. Receipt replay, changed payload conflicts, unsupported input, tampered PDFs, stale evidence, and preservation of the committed revision on failure were also exercised.

A separate local check used an alpha.1 wheel and an alpha.2 source invocation on the same state. The original receipt replayed without a new revision. Alpha.2 rejected the old validator's evidence and confirmed the same candidate after fresh validation. A uniformly scaled SVG field also produced the requested effective size.

## Installation

The [planned consolidated release page](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2) is the intended location for release assets. Use the local build steps in [README](README.md) for this candidate. Given the wheel and compatible dependencies, install and discover the operations with:

```console
python -m pip install ./agent_domain_packaging-0.1.0a2-py3-none-any.whl
adp-packaging describe
```

Python and the compatible PDF, rendering, and barcode dependencies are required. Local execution uses no account or network service.

## Scope

The existing single-label `basic-label-v1` profile applies. This release does not define a printer minimum font size or guarantee legibility, barcode print grade, or production approval. Multi-panel/SKU operations and complex graphics are future platform work. The [consumer task](examples/consumer/task.md) is provided for independent execution. Agent discovery, selection, and reuse rates remain unmeasured.
