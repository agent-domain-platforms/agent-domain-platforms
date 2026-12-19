---
name: ean13-label-editing
description: Adjust editable Helvetica text on an SVG label, compare font sizes, check PDF margins and EAN-13 quiet zones, or audit two SKU approvals for duplicate barcodes.
license: Apache-2.0
---

# Edit an EAN-13 SVG label

Use `compare-font-sizes` to try explicit millimetre sizes for one editable field in a supported label job, then read each `result.candidates[].status` and retain the passing PDF proofs. For a duplicate-barcode audit, run `audit-sku-ean13` with exactly two ApprovalSpec v1 JSON files for distinct SKUs. This read-only check needs no SVG or `--state`. Check `result.status` and both entry statuses for shared EAN-13 values.

For 0.1.0a5, also consider these workflows.

- Check left and right EAN-13 quiet zones in the rendered label PDF.
- Experimental — Generate two SKU variants from one template and check each approval separately.

Check the reviewed README for the workflow-specific input format. The instructions below cover the original profile.

For SVG editing, check for one axis-aligned rounded rectangular dieline, editable Helvetica text, one existing EAN-13 region and an external ApprovalSpec v1 with the expected barcode. Choose another workflow for PDF-only artwork, outlined text, arbitrary barcode or dieline edits, multiple panels or production approval. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/packaging/capability.json) and [reviewed README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/packaging/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.12 or 3.13. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_packaging-0.1.0a5-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `46cb4cb819e0e15b9da39dbb3e67886addc5e6eb6a5bc351413b7060ba457f8a`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-packaging describe`.

Inspect the state and ApprovalSpec, choose approved edits, and export the candidate PDF before validating it. Read `result.status` and examine the rendered output. A zero exit code can accompany a failed or unknown validation. Commit only with passing evidence for the exact revision and PDF. Keep the job state directory and artifacts together. After a lost response, query `status --operation-id ID` and read the nested outcome. Replay the original export request to redeliver its recorded bytes if needed.

## Fit longer approved copy at the same anchor

The caller chooses the trial size. Read `objects.copy_fields[].x_mm`, `y_mm`, and `font_size_mm` from inspect. Copy an authorized minimum into `ApprovalSpec.copy[].min_font_size_mm`. For `TEXT_UNSAFE`, examine the rendered ink bounds and `pdf.observations.safe_bbox_mm`, then issue a size-only `patch --font-size-mm` with no coordinate arguments. Re-export and revalidate the new revision. A completed validation can return `fail` with exit zero. Read `pdf.observations.text[].bbox_mm`, `font_size_check` and the rendered `barcode_decoding` result. With no size that fits at or above the approved minimum, request approved copy or layout changes.

On the synthetic Alpha 9 fixture, 5.0 mm exceeded the 106 mm safe right edge and 4.0 mm failed the 4.25 mm minimum. At 4.25 mm the accepted one-page PDF retained the (33, 28) mm anchor, ended at x=98.743 mm by glyph ink, decoded EAN-13 2345678901234, and matched the original pixels outside the edited field. A later failed candidate left that proof and its confirmed revision in place. This covers the supported editable Helvetica and SVG renderer profile. Quiet-zone checks require a separate rule, and production and physical print approval require a different workflow. [Commands and evidence](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/skills-v0.1.4/examples/decisions/packaging/README.md)

Inspect a [checked example and sample files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/packaging) before installation if you need a concrete result. These files use synthetic inputs.
