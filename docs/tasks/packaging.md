# Inspect EAN-13 quiet zones and generate label candidates for two SKUs

Use `adp-packaging` to replace approved wording in an editable product label, check the actual PDF glyph bounds against a safe area, and read the EAN-13 value from rendered pixels. A font-size-only edit can keep the existing text anchor while fitting the approved copy.

## Workflows in 0.1.0a5

- Compare label font sizes against one approval and inspect PDF evidence.
- **Experimental** - Check two SKU and EAN-13 pairs for a repeated code.
- Check left and right EAN-13 quiet zones in the rendered label PDF.
- **Experimental** — Generate two SKU variants from one template and check each approval separately.

A horizontal EAN-13 with explicit quiet-zone checks or two separately approved SKU records. See the [CLI examples and input constraints](../../packages/packaging/README.md) before running. Choose another route for freeform barcode editing, multiple panels or batches beyond the two-SKU profile.

## Inputs and limits

The `basic-label-v1` profile accepts one SVG in explicit millimetres with a one-to-one viewBox, an axis-aligned rounded rectangular dieline, simple editable Helvetica text, and one declared EAN-13 region. A separate ApprovalSpec v1 JSON supplies approved text, safe-area rules, and the expected barcode. Put an authorized font-size floor in the copy field’s `min_font_size_mm` to check it in both source and PDF. Output is a one-page PDF plus JSON references and verdicts. Choose another route for PDF-only artwork, outlined or rasterized text, hidden or transparent content, clipping, external resources, SVG stylesheets, freeform edits to the dieline or barcode, multi-panel work, spot colors, or physical barcode grading.

<a id="label-proof"></a>

## Does the final PDF match the approval?

Use at most 1024 printable ASCII characters per text field. Check the actual copy as well as font size. A size verdict alone cannot establish that every expected glyph is present. Review the selected proof from `compare-font-sizes`, apply the change, export the candidate and run `validate` on that candidate and its PDF.

The two JSON files in `audit-sku-ean13` describe the declared codes. To check printed content, inspect `result.pdf.observations.barcode_decoding.decoded` from validation. Require one valid EAN-13 and compare its text with the trusted approval for this SKU. A readable code can belong to another SKU. Stop on an ambiguous, unreadable or mismatched result. Use a separate preflight tool for standalone PDFs.

## Compose and check the edit

Use `init` and `inspect` to identify the declared field and current revision. Use `patch` to update copy, then `export` and `validate` that exact candidate and PDF. If text violates the safe area, try a permitted size adjustment and obtain new evidence. Inspect `result.status` and commit only with a `pass` for the current pair. A rejected candidate leaves the confirmed revision available.

The CLI connects the editable copy, the approval specification, PDF rendering, and the text and barcode checks to the same revision. The caller can inspect verdicts without separately wiring the renderer, glyph reader, and barcode decoder.

## Install 0.1.0a5 from alpha 10

Use Python 3.12 or 3.13 with compatible native PDF and barcode dependencies. The public consumer trial used Python 3.12. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_packaging-0.1.0a5-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

```sh
python -m pip install ./agent_domain_packaging-0.1.0a5-py3-none-any.whl
adp-packaging describe
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/packaging/capability.json) · [Setup and command examples for this release](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/packaging/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/packaging/examples/consumer/task.md) · [Platform overview](../platforms/packaging.md)

## Historical consumer evidence

A fresh consumer installed the alpha.3 wheel and completed one supplied synthetic label task. Independent PDF inspection confirmed that the final Helvetica copy fit at the required anchor, unrelated artwork was preserved, and the rendered EAN-13 decoded as expected. [Alpha.3 results](../alpha3-consumer-results.md#results)
