# Reflow a catalog table or edit two A4 product cards with Typst

Use `adp-publishing` for a fixed-layout product sheet made from structured product data and approved images. Revise catalog copy or replace a SKU’s image, swap the complete cards, and check the resulting text and images before accepting a new PDF edition.

## Start with your source data

| Source | Choose | First check |
| --- | --- | --- |
| A price list with stable product IDs and no images | Four-column A4 table | [Convert CSV to a local JSON request](../../examples/decisions/publishing/table-csv/README.md) with the header `id,name,price,spec`. Check the rendered PDF separately. |
| Two cards with approved images and copy | Fixed A4 product cards | [Check the two required SKU values and the approved PNGs](../../examples/decisions/publishing/fit.md) before changing a committed edition. |

Keep the original identifiers. The table accepts its own row IDs. The card template prints the two fixed SKU values, so substituting them can change the published content.

## What changed between two price lists?

1. Start from the original UTF-8 CSV files with 1–100 rows each. Keep IDs and digit-only prices as strings. If a spreadsheet has already turned `001` into `1`, recover the source value before comparing. Use `csv_to_init.py` to convert each file to a separate JSON request. Use the previous request to initialize the table or check that its data matches the current revision.
2. Follow the [two-snapshot example](../../packages/publishing/README.md#plan-edits-from-two-csv-snapshots) to run `plan-table-edits`. Pass the two `data` objects and the current head revision. Keep the same unique IDs in the same order. Stop on `ROW_ORDER_CHANGED` and reconcile the order with the source owner. A corrected request needs a fresh operation ID.
3. Check `edits`. An empty list needs no update. Otherwise review the proposed values, including leading zeros. Planning leaves the PDF unchanged.
4. Apply approved rows with `edit-row`. Start with the plan's base reference, then use each new candidate reference for the next edit. Validate the last candidate, commit with its passing result and export that revision. Check the actual PDF text and page breaks before delivery.

<a id="price-only"></a>

### How can I allow price changes only?

Check that the operation and base revision match the request and that the base is still current. For a successful plan, inspect the keys in every `edits[i].changes` object. A row count alone cannot tell you what changed.

Before staging, compare the full set of proposed ID and price pairs with the approved changes. Keep both values as strings. For example, `790` differs from `000790` even when both pass the digit check. Stop on missing, extra or duplicate approvals. The caller supplies and checks the approval list.

| Synthetic change for row `001` | Changed cells | Caller decision |
| --- | ---: | --- |
| `{"price":"000995"}` | 1 | Check the new price against the approved list before staging. |
| `{"price":"000995","spec":"275 ml"}` | 2 | Stop before staging. The same row also has a new specification. |

For this policy, require unique row IDs, exactly one `price` key per change, and a price string of 1–12 ASCII digits. Check that `changed_cells` equals the number of proposed rows. Reject the whole plan on a mixed edit or an error. With zero cells and an empty list, leave the edition alone. This check covers proposed edits. The rendered PDF still needs its own validation.

## Workflows in 0.1.0a6

- Plan cell edits from two CSV price lists with matching row IDs and order.
- **Experimental** - Move a row and inspect the resulting page breaks in a four-column PDF.
- Reflow a four-column A4 product table while tracking row IDs and page changes.
- **Experimental** — Compare approved copy and layout alternatives within a render budget.

Structured product rows in the fixed four-column A4 profile or approved card alternatives. See the [CLI examples and input constraints](../../packages/publishing/README.md) before running. Choose another route for arbitrary flowing text, custom templates or extra cards in the fixed two-card layout.

## Inputs and limits

The `fixed-card-a4@2` profile takes version 1 JSON with exactly `SKU-A` followed by `SKU-B`, and approved single-frame 700 × 300 RGB PNGs up to 8 MiB each with safe lowercase filenames. Each replacement image must already be registered and approved for its SKU. Output is one A4 PDF with two fixed card slots plus JSON diagnostics and revision, artifact, and receipt references. Choose another route for PDF or InDesign source editing, custom templates, unrestricted flowing content, more cards, or print certification.

## Compose and check the edit

Use `inspect` to find the current edition and its approved images. Chain `patch` and `swap-slots` using each returned candidate reference. Each card keeps its product fields and image binding. Use `validate` to check text fit and actual PDF glyph boundaries for the candidate’s slot assignment. If a field overflows, apply a supplied approved fallback, then validate the revised candidate. Commit only with passing evidence for that candidate and export by committed revision. A failed check leaves the current edition available. Use `status` to recover a lost receipt.

The CLI connects the fixed Typst template, glyph-boundary checks, and edition state, so the caller can use candidate and validation references without wiring those pieces together.

### Preserve exact wording and spaces on fixed cards

The fixed-card PDF check normalizes text with Unicode NFKC and removes whitespace to locate glyphs in a field. It checks their bounds. For example, `5 cm` and `5cm` can match the same glyph span. A passing layout check alone cannot establish which space character the document uses.

1. Compare the approved string with the candidate data returned by `inspect`, code point by code point. Include ordinary spaces (U+0020), no-break spaces (U+00A0) and narrow no-break spaces (U+202F). Stop on any difference.
2. Validate that candidate, commit with its own passing receipt and check the saved revision's text again. Export the PDF for that revision.
3. If the exact space or line break matters in the PDF, check the exported text mapping and rendered lines separately. In a synthetic Alpha 10 card, PDFium extracted both no-break variants as ordinary spaces. An extraction that loses the distinction leaves the spacing requirement unverified.

## Install 0.1.0a6 from alpha 10

Use Python 3.11 or later in a local environment. Rendering also requires Typst 0.15.1 and the pinned Noto Sans KR font in a dedicated `ADP_FONT_DIR`. Follow the installation guide for the runtime setup. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_publishing-0.1.0a6-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

```sh
python -m pip install ./agent_domain_publishing-0.1.0a6-py3-none-any.whl
adp-publishing capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/publishing/src/agent_domain_publishing/capability.json) · [Setup and command examples for this release](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/publishing/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/publishing/examples/slot-swap-task.json) · [Platform overview](../platforms/publishing.md)

## Historical consumer evidence

A fresh consumer installed the alpha.4 wheel and completed one supplied synthetic task. It independently checked approved image pixels, card placement, and measured ink within all ten final text fields. The earlier alpha.3 trial remains partial because description ink crossed a field boundary. These trials measure execution with a supplied package. [Alpha.4 results and PDF](../alpha4-consumer-results.md) · [Alpha.3 results](../alpha3-consumer-results.md#publishing-accepted-output-failed-the-strict-boundary-condition)
