# Agent Domain Publishing

## Workflows in 0.1.0a5

- Reflow a four-column A4 product table while tracking row IDs and page changes.
- **Experimental** — Compare approved copy and layout alternatives within a render budget.

Structured product rows in the fixed four-column A4 profile or approved card alternatives. See the [CLI examples and input constraints](../../packages/publishing/README.md) before running. Choose another route for arbitrary flowing text, custom templates or extra cards in the fixed two-card layout.

## Original profile and earlier checks

Choose Agent Domain Publishing when a task starts with structured product data and approved images and asks for a checked catalog PDF. Alpha 4 (Python package `0.1.0a4`) supports `fixed-card-a4@2`. It accepts version 1 JSON with `SKU-A` followed by `SKU-B` and registered, approved single-frame 700 × 300 RGB PNGs, up to 8 MiB per file, with safe lowercase filenames. It produces a one-page A4 PDF and JSON records for diagnostics, revisions, artifacts, and operation receipts.

The platform design connects source records, documents, assets, layouts, editions, and output artifacts so an external agent can choose and combine operations on shared state. In this alpha, the two card regions are fixed. An agent can edit names, prices, specifications, descriptions, and approved image bindings, or swap the two complete cards. A swap keeps each product's data and image approval attached to its SKU.

## Compose changes and recover from failure

Use the local JSON CLI to inspect the current revision and asset approvals. For `patch` and `swap-slots`, use `reference.request_field` as the request key and `reference.id` as its value. A returned candidate reference can feed another edit. A candidate can also be inspected before validation. `validate` binds its evidence to the exact candidate and its slot assignment. Using earlier evidence after an edit or swap returns `VALIDATION_STALE`. Export the PDF by committed revision ID.

For example, update a SKU's approved name and image, swap the cards, and then check the preferred description in its new slot. The overflow diagnostic names the SKU, field, and slot. Attempting to commit that candidate with its failed validation ID returns `VALIDATION_FAILED` and leaves the previous revision and PDF intact. If the task provides approved fallback copy, patch it into a new candidate, validate again, commit, and export. If the commit response is lost, query `status` or replay the identical request with the same `operation_id`. Reusing the ID with a different request returns `OPERATION_ID_CONFLICT`. The [tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.4/packages/publishing/examples/slot-swap-task.json) provides approved values and acceptance criteria.

Use another tool when the job requires editing an existing PDF, preserving an editable InDesign document, flowing tables or content across pages, changing the template, adding products beyond the two fixed SKUs, or certifying output for print. Image replacements must already be approved for the target SKU in the workspace. Power-loss recovery remains unverified.

## Install and inspect the contract

Download the publishing source archive from the [alpha 4 GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.4) and check its SHA-256 against the release's `release-manifest.json` and `SHA256SUMS`. With Python 3.11 or later, activate a virtual environment and run:

```sh
python -m pip install ./agent_domain_publishing-0.1.0a4.tar.gz
adp-publishing --version
adp-publishing capabilities
```

The [capability card](../../packages/publishing/src/agent_domain_publishing/capability.json) specifies request and response formats. The CLI takes JSON files or explicit stdin via `--request -`. PDF rendering requires Typst 0.15.1 via PATH or `ADP_TYPST`, and a dedicated `ADP_FONT_DIR` containing only the pinned Noto Sans KR font. See the [runtime setup](../../packages/publishing/README.md#install-locally). Once set up, it runs locally with a writable workspace and no account or model key.

## Public verification

One scripted synthetic workflow used a fresh, non-editable installation of the public source archive on Windows with Python 3.12 and Typst 0.15.1. An intentional overflow blocked the commit and preserved revision 0 and the original PDF digest. The approved fallback passed validation and produced revision 1. An independent PDF reader checked the original and final one-page A4 PDFs for exact text, field placement, and decoded pixels against the source PNGs. The final page placed `SKU-B` on the left and `SKU-A` on the right. The workflow used a supplied package. Independent agent discovery, unaided selection, and adoption remain unverified. [Verification summary](../verification-alpha3.md) · [Workflow results](../alpha3-workflow-results.json) · [Archive verification](../alpha3-artifact-verification.json)

Alpha 4 corrects the [actual glyph-boundary defect observed in alpha 3](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/1). A new commit requires evidence under `fixed-card-ink@1`; old receipts and PDFs remain historical. Use a new operation ID to revalidate an existing candidate, then commit with fresh evidence and a new operation ID. [Alpha 4 verification](../verification-alpha4.md) · [Original alpha 3 consumer results](../alpha3-consumer-results.md)
