# Update two product cards in an A4 catalog PDF and check text overflow

Use `adp-publishing` for a fixed-layout product sheet made from structured product data and approved images. Revise catalog copy or replace a SKU’s image, swap the complete cards, and check the resulting text and images before accepting a new PDF edition.

## Inputs and limits

The `fixed-card-a4@2` profile takes version 1 JSON with exactly `SKU-A` followed by `SKU-B`, and approved single-frame 700 × 300 RGB PNGs up to 8 MiB each with safe lowercase filenames. Each replacement image must already be registered and approved for its SKU. Output is one A4 PDF with two fixed card slots plus JSON diagnostics and revision, artifact, and receipt references. Choose another route for PDF or InDesign source editing, custom templates, flowing content, more cards, or print certification.

## Compose and check the edit

Use `inspect` to find the current edition and its approved images. Chain `patch` and `swap-slots` using each returned candidate reference. Each card keeps its product fields and image binding. Use `validate` to check text fit and actual PDF glyph boundaries for the candidate’s slot assignment. If a field overflows, apply a supplied approved fallback, then validate the revised candidate. Commit only with passing evidence for that candidate and export by committed revision. A failed check leaves the current edition available. Use `status` to recover a lost receipt.

The CLI connects the fixed Typst template, glyph-boundary checks, and edition state, so the caller can use candidate and validation references without wiring those pieces together.

## Install the public alpha.4 package

Use Python 3.11 or later in a local environment. Rendering also requires Typst 0.15.1 and the pinned Noto Sans KR font in a dedicated `ADP_FONT_DIR`. Follow the tagged README’s runtime setup. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.4/agent_domain_publishing-0.1.0a4-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.4/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.4/SHA256SUMS)

```sh
python -m pip install ./agent_domain_publishing-0.1.0a4-py3-none-any.whl
adp-publishing capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.4/packages/publishing/src/agent_domain_publishing/capability.json) · [Tagged README and command examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.4/packages/publishing/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.4/packages/publishing/examples/slot-swap-task.json) · [Platform overview](../platforms/publishing.md)

## Public consumer evidence

A fresh consumer installed the alpha.4 wheel and completed one supplied synthetic task. It independently checked approved image pixels, card placement, and measured ink within all ten final text fields. The earlier alpha.3 trial remains partial because description ink crossed a field boundary. These trials measure execution with a supplied package. [Alpha.4 results and PDF](../alpha4-consumer-results.md) · [Alpha.3 results](../alpha3-consumer-results.md#publishing-accepted-output-failed-the-strict-boundary-condition)
