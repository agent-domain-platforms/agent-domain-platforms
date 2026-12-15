# Insert a validated A4 catalog edition into Typst

[Agent Domain Publishing](../../packages/publishing/README.md) is maintained in this repository.
The [publishing-pdf snapshot](https://github.com/agent-domain-platforms/publishing-pdf) contains the same package for people who want a standalone checkout. Install it once.

Use the [current runner](../../integrations/typst-publishing/run.py) in the main checkout with the Alpha 9 wheel. The older runner bundled with the tag expects a different renderer. Before preparing the two cards, [check the Alpha 9 card requirements](../../examples/decisions/publishing/fit.md). For a text-only price list, [start with a four-column CSV](../../examples/decisions/publishing/table-csv/README.md).

Use this example when an agent needs to update two product cards from structured records and place the committed sheet in a larger Typst publication. The working integration includes a native local Typst package, `@local/adp-catalog-insert:0.1.0`, and a two-page publication that imports it.

## Run the example

Install Python 3.11 or later, Typst CLI **0.15.1**, the pinned Noto Sans KR font, and the [agent_domain_publishing-0.1.0a5-py3-none-any.whl](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/agent_domain_publishing-0.1.0a5-py3-none-any.whl) wheel in a virtual environment. Activate the environment so the `adp-publishing` console script is on PATH. Set `ADP_FONT_DIR` to the dedicated font directory and set `ADP_TYPST` if Typst is outside PATH. Verify the wheel and font against the documented SHA-256 values. [Tagged install instructions](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/README.md#install-locally) · [Release manifest and checksum assets](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9) · [Machine-readable capability](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/src/agent_domain_publishing/capability.json)

Before running the recipe, use `adp-publishing capabilities` and check that `/version` is `0.1.0a5`. Stop if the version differs.

Run this command from the main repository root with a fresh output directory whose parent exists.

```sh
python integrations/typst-publishing/run.py catalog-demo
```

The script starts from the [synthetic slot-swap task](../../packages/publishing/examples/slot-swap-task.json). The preferred SKU-A description fails fit validation in the swapped slot. The CLI rejects a commit with that validation and the head and original artifact stay intact. The script tries the approved fallback, validates it, commits using its validation ID, and confirms that status lookup and exact retry return the same commit. It exports the committed revision and checks the PDF hash before Typst reads it.

| Output | Use |
| --- | --- |
| `catalog.pdf` and `edition.json` | Original single-page PDF and its committed revision, artifact, validation and hash |
| `publication.typ` and `typst-packages/` | Editable outer publication and native local package installed under the example's package path |
| `publication.pdf` | Typst cover followed by the inserted catalog page |
| `state/` and `evidence.json` | Publishing workspace and the checks for this run |

The outer Typst compilation uses `image` to place PDF page 1 as an A4 page and reads the revision ID from `edition.json`. PDFium reads the ID back from the cover and compares a 144 dpi render of the inserted page to the original catalog page. Keep using the CLI and its SQLite state to edit product content. Typst treats the inserted page as a PDF image, and its documented PDF-image restrictions cover tags and PDF/A and PDF/UA output. [Typst image reference](https://typst.app/docs/reference/visualize/image/)

The current synthetic run produced two pages and a maximum channel RMSE of 0.025064. The [earlier 0.1.0a4 run](../../integrations/typst-publishing/evidence.json) used the [Alpha 4 capability contract](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.4/packages/publishing/src/agent_domain_publishing/capability.json) and produced matching PDF hashes.

## Typst package integration

The package exposes `catalog-insert(pdf, alt: none)`. Pass the committed PDF bytes with `read("catalog.pdf", encoding: none)` from the calling document. The caller controls file access and the text used to describe the inserted page. The CLI produces the validated catalog before Typst compiles the outer document.

The checked-in package works with `--package-path` and the `@local` namespace. Typst Universe has an Integration category for packages and a separate submission process for `@preview` packages. This recipe uses the local import. [Package manifest and categories](https://github.com/typst/packages/blob/main/docs/manifest.md) · [Typst Universe Integration category](https://typst.app/universe/search/?category=integration)
