# Agent Domain Publishing

[publishing-pdf](https://github.com/agent-domain-platforms/publishing-pdf) is the standalone GitHub source repository for the Python package `agent-domain-publishing`, which provides the `adp-publishing` command. Agents can combine edits, validation, and PDF export for two fixed A4 cards (`fixed-card-a4@2`) or a four-column catalog table with price-list comparison and row tracking (`catalog-table-a4@1`).

## Alpha 10 GitHub prerelease

The `v0.1.0-alpha.10` GitHub prerelease provides package version `0.1.0a6`. [GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_publishing-0.1.0a6-py3-none-any.whl) · [Source distribution](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_publishing-0.1.0a6.tar.gz) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

## Platform and supported profile

| Layer | Available in this alpha | Planned extension |
|---|---|---|
| Source and document | Two fixed product IDs with approved PNGs for cards, or 1–100 stable row IDs for a table | Source adapters, richer record/block models |
| Layout and checks | Two fixed card slots or a fixed four-column table. Checked PDF glyph geometry, image placement for cards and page maps for tables | Variable-height tables, image folios, additional profile-specific rules |
| State and output | Immutable candidates, candidate-bound validation, revisions, receipts, PDF exports | Additional output formats and explicit conversion-loss reports |

The CLI exposes individual operations. An agent can inspect a candidate, change one field, reuse its candidate reference in another edit, validate it, and decide whether to commit. The public JSON contract is available through `adp-publishing capabilities` and the [repository capability card](src/agent_domain_publishing/capability.json). SDK and MCP adapters are planned access paths for the same core.

## Install locally

1. Install Python 3.11 or later and [Typst CLI 0.15.1](https://github.com/typst/typst/releases/tag/v0.15.1). Put Typst on PATH or set `ADP_TYPST` to its executable.
2. Place the pinned [Noto Sans KR TTF](https://raw.githubusercontent.com/google/fonts/b38c5c93af322c45f633e17ac440ec1e6c94d489/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf) in a dedicated directory as `NotoSansKR.ttf` and set `ADP_FONT_DIR` to that directory. The file SHA-256 is `194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252`. The renderer excludes system fonts.
3. Download the wheel or source distribution from the Alpha 10 links above. Match the archive filename and package version to the release manifest and compare the archive's SHA-256 with both the manifest and `SHA256SUMS`. Stop before installing if any value differs.
4. Create a virtual environment and install the verified archive from the location where you saved it.

```text
python -m venv .venv
# Activate .venv for your shell, then:
python -m pip install ./agent_domain_publishing-0.1.0a6-py3-none-any.whl
adp-publishing --version
```

Stop if the version command fails or the JSON `version` differs from `0.1.0a6`. Once the version matches, try the example.

```sh
adp-publishing capabilities
adp-publishing --state demo init --example
adp-publishing --state demo inspect
```

For example, set the runtime location in PowerShell with `$env:ADP_TYPST = 'C:\tools\typst.exe'` and `$env:ADP_FONT_DIR = 'C:\tools\adp-fonts'`, replaced with paths on your machine. On POSIX shells, export the same environment variables.

To install from the source archive, pass `./agent_domain_publishing-0.1.0a6.tar.gz` to `pip install` instead. From a checkout, run `python -m pip install .` in this package directory. The core runs offline once dependencies are available and needs no browser, model key, service account, or network endpoint.

## Insert a catalog row and verify page movement

Use the installed Alpha 10 CLI on PATH. Run the script from the extracted source distribution or the `packages/publishing` directory in the tagged source tree. It starts with an 11-row table, inserts a row at the front, edits a second row, checks the new PDF and exports the committed revision.

```sh
python examples/upgrade-workflows.py table --state-root publishing-demo
```

Choose the table profile with a JSON `init` request. For your own rows, replace `example: true` with `data` as in the request below.

```json
{"operation_id":"new-table","profile":"catalog-table-a4@1","data":{"schema_version":1,"rows":[{"id":"AB-01","name":"Sample cup","price":"001200","spec":"250 ml"}]}}
```

Send `insert-row` with a complete `row` and optional `before_id`, or `edit-row` with the stable `row_id` and a `changes` object with one or more of `name`, `price` and `spec`. Pass the preceding receipt's named edit base with either command. After validation, `pagination.row_pages` maps row IDs to one-based pages. `pagination.moved_rows` compares existing rows with their pages in the candidate's committed base. The checked map is retained in the committed revision.

This profile uses 11 whole, fixed-height rows per page, a repeated header and four fixed columns. It accepts 1–100 rows and preserves literal source values and order, including leading zeros in prices. Validation rejects overlong cells and text the PDF reader cannot match reliably. It cannot import existing PDF or Typst layouts, resize cells, accept images or convert card workspaces.

For `TABLE_TEXT_OVERFLOW`, read `row_id`, `field`, `page`, `path` and `next_action`. The JSON Pointer starts at `/data` in the init request or the inspected candidate. Find diagnostics under `error.diagnostics` for a refused init or under `diagnostics` for a failed validation. Use approved fitting text, then retry init with a new operation ID or edit and validate a new candidate. For an overflowing row ID, preserve the identifier and choose a layout that fits it.

## Check a table's page budget before rendering

In a build that lists `preflight-table` in `capabilities`, compare the proposed `catalog-table-a4@1` input against an independently supplied ordered list of expected IDs and a positive integer page limit. Save the following as `preflight.json`. For a CSV, use the table converter's `data` object in this request and take `expected_row_ids` from the approved record list.

```json
{
  "max_pages": 1,
  "expected_row_ids": ["007"],
  "data": {
    "schema_version": 1,
    "rows": [{"id":"007","name":"Moss tray","price":"000790","spec":"250 ml"}]
  }
}
```

```sh
adp-publishing preflight-table --request preflight.json
```

The JSON `prediction` reports the actual and expected record counts, predicted page count, and row IDs in order on each one-based page. The prediction assigns the first eleven records to page one and a twelfth to page two. On exit 1 with `TABLE_PREFLIGHT_BLOCKED`, inspect `error.prediction` and `error.diagnostics`. The page limit and record list can both fail. An equal record count still fails on a replaced or reordered ID. Reconcile the data with the approved records before proceeding.

To check staged edits, run `adp-publishing --state catalog-state preflight-table --request preflight.json` with the same limit and expected IDs but replace `data` with the candidate's `base_candidate_id` or the head's `base_revision_id`. The response binds the prediction to its input SHA-256 and typed reference. Recheck after changing the data or advancing the head. Preflight does not render, open Typst, alter the workspace, or issue a receipt. Continue with the usual `init` or `validate` flow for text fit and checked PDF output. The command handles the fixed four-column table and does not inspect external PDFs or InDesign layouts.

### Check predicted pages for mixed groups

Copy [`check-page-groups.py`](examples/check-page-groups.py) and [`page-groups.json`](examples/page-groups.json) to one directory. This source example uses only Python's standard library.

```sh
python -I -S -B check-page-groups.py page-groups.json
```

The sample exits 1 with `error.code: "MIXED_PAGE_GROUPS"`. Page 1 starts in Tools, so using its first row as the page title would mislabel row `011`. For your own data, supply the saved successful `preflight` response, an independent ordered `expected_row_ids` list, `group_titles` keyed by group ID, and `assignments` linking each `row_id` to one `group_id`. Use the original approved IDs, including leading zeros. The assignment list can be in any order.

Proceed only on exit 0 with `decision: "uniform_page_candidates"`. On exit 1, review the JSON error, correct the authoritative inputs or regenerate the preflight response, and rerun. The check reads the input once, writes no files, and never attaches headers or renders a PDF. It checks consistency against trusted inputs. It does not authenticate a saved preflight response.

## Move a catalog row and verify both pages

With the Alpha 10 CLI, use `move-row` on a `catalog-table-a4@1` workspace. Supply the existing `row_id` to move and the existing `before_id` anchor. Use a committed `base_revision_id` or a `base_candidate_id` based on the current head.

```json
{"operation_id":"move-first","base_revision_id":"<head_revision_id>","row_id":"SKU-012","before_id":"SKU-001"}
```

```sh
adp-publishing --state catalog-state move-row --request move.json
```

The command stages an order change and preserves every field and ID. Validate the returned candidate. For 12 rows in ID order, the example moves `SKU-012` from page 2 to the first slot on page 1 and shifts `SKU-011` from page 1 to page 2. Both pages repeat the four headers. Use the passing validation to commit and export, then read back the page order.

A missing row or anchor reports `ROW_UNKNOWN` with its input path. A self-anchor reports `INVALID_MOVE_ANCHOR`. A row that already immediately precedes its anchor reports `ROW_ORDER_UNCHANGED`. These refusals leave the committed edition intact. Reuse the same operation ID and request to recover its receipt.

## Plan edits from two CSV snapshots

The Alpha 10 CLI accepts table snapshots as JSON for `plan-table-edits`. Run the [tagged CSV converter](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/examples/decisions/publishing/table-csv/csv_to_init.py) with `--input` and a fresh `--output` for each four-column CSV. Initialize a new workspace with the previous init request. Put the two converted `data` objects in `plan.json` and use the current `head_revision_id` from `inspect` as the base.

```json
{
  "operation_id": "plan-007",
  "base_revision_id": "<head_revision_id>",
  "before": {"schema_version": 1, "rows": [{"id": "007", "name": "Moss tray", "price": "002690", "spec": "250 ml"}]},
  "after": {"schema_version": 1, "rows": [{"id": "007", "name": "Moss tray", "price": "000790", "spec": "250 ml"}]}
}
```

```sh
adp-publishing --state catalog-state plan-table-edits --request plan.json
```

The previous snapshot must match all data in the current committed revision. Both snapshots must contain the same unique IDs in the same order. The example proposes one changed cell with `edits: [{"row_id":"007","changes":{"price":"000790"}}]`. Empty `edits` means there is nothing to apply.

For the first `edit-row` request, combine its proposed edit with a new operation ID and the plan's `reference.request_field` and `reference.id`. When applying several edits, take the next reference from each new candidate receipt. Validate the final candidate and use its passing validation to commit and export. The plan stores a receipt. It leaves the candidate list, current revision and existing PDFs intact.

Duplicate IDs, added or removed IDs, and reordered IDs produce distinct error codes. Correct the snapshot and use a new operation ID. Exact retries return the stored plan. If the head has advanced, inspect it and plan again from the current data before staging an edit.

### Check a price plan against an approved batch

Use the source or source-distribution example [`check-approved-prices.py`](examples/check-approved-prices.py) with a saved `plan-table-edits` response and a fresh bare `inspect` response from the same workspace. It works with the existing Alpha 10 CLI. The example runs separately from the installed CLI.

Keep an independent `approved-prices.json` with the approved head revision and the complete batch in table order. For example, using the revision in the two-snapshot example above:

```json
{
  "base_revision_id": "<head_revision_id>",
  "prices": [{"row_id": "007", "price": "000790"}]
}
```

```sh
adp-publishing --state catalog-state plan-table-edits --request plan.json > price-plan.json
adp-publishing --state catalog-state inspect > head.json
python examples/check-approved-prices.py --plan price-plan.json --approval approved-prices.json --head head.json
```

Exit 0 and `decision: "ready_to_stage"` make the returned `edits` and typed `reference` eligible for the usual `edit-row` calls. IDs and prices must match as literal strings. A different price such as `"790"` fails approval even when its numeric value equals `"000790"`. A mixed, empty, reordered or partly approved batch exits 1 and returns `decision: "stop"` with a reason and no edit fragments. The example reads files and never stages or commits. Check the current revision before staging, then validate the exact candidate before committing.

Use trusted CLI responses and an independently approved list. This comparison does not establish who approved a price or recover digits already lost during spreadsheet export.

### Trace literal changes between CSV snapshots

Run the standard-library source example with the intermediate file and an independently retained reference of the same records:

```sh
python -I -S -B examples/check-csv-literals.py intermediate.csv --reference original.csv
```

Both files use the `id,name,price,spec` header and UTF-8. The example joins literal IDs and reports logical record numbers and changed fields without returning their values. Record 1 is the header. CSV quote delimiters may change without altering a field. A deleted literal quotation mark changes the field. If `007` becomes `7`, the report shows a missing ID and an unmatched ID without pairing them.

Exit 0 with `matches_reference` means the parsed fields match by ID. Record order and file bytes may differ. Exit 1 means a difference, format error, or missing reference needs review. Without `--reference`, the example can flag a price outside the 1–12 ASCII digit format, such as `7.90E2`. It cannot tell whether `790` lost leading zeros or which tool changed it. The check is read-only. Continue with the CSV converter and normal catalog validation after reviewing the authoritative inputs.

## Compare approved card alternatives

From the same source distribution or tagged package directory, run the second example with the installed Alpha 10 CLI on PATH. It probes two descriptions and two placements with a budget of three rendering attempts. The preferred text overflows in both placements, the fallback passes in the original placement, and the last combination remains unexecuted. The example selects the passing option, validates that exact candidate and exports the committed PDF.

```sh
python examples/upgrade-workflows.py compare --state-root publishing-demo
```

`compare-layouts` is experimental and runs on fixed-card workspaces. Supply one typed edit base, a SKU, one or two caller-approved `descriptions` as objects with `id` and `text`, one or both of `keep` and `swap` in `placements`, and an integer `budget` from 1 to 4. Probes run in description order and then placement order. The report distinguishes `passed`, `rejected` and `unexecuted` trials. An unexecuted trial has no fit decision.

To stage an option, send its `trial_id` and `comparison_id` to `select-layout`. The trial must have passed and its edit base must still be current. Probing stores the report and receipt without advancing the head or staging candidates. The selected candidate still needs a fresh `validate` and an explicit `commit`. The experiment neither rewrites copy nor picks a winner.

## Compose the JSON commands

Use UTF-8 JSON files with `adp-publishing --state demo COMMAND --request request.json`, or use `--request -` for stdin. Bare `inspect` reads the current head. To inspect a candidate over stdin, pass `--request -` explicitly with a `candidate_id` payload. Each command returns one JSON response. A completed `validate` command has `passed: false` when the candidate fails. Command errors return `ok: false`, an error code, and exit status 1.

| Command | Input fields beyond `operation_id` | Result |
|---|---|---|
| `inspect` | Optional `candidate_id` or `revision_id`. No operation ID needed. | Selected data, current head, typed edit reference, card placements or committed table pagination |
| `patch` | `base_revision_id` or `base_candidate_id`, plus `changes: [{sku, field, value}]` | New candidate ID, SHA-256 and typed edit reference, with placement retained |
| `swap-slots` | `base_revision_id` or `base_candidate_id`, plus `slot_ids: ["card-A", "card-B"]` | New candidate ID, SHA-256, typed edit reference and exchanged placement |
| `move-row` | Table edit base, `row_id` and existing `before_id` | New candidate and reference for explicit validation |
| `plan-table-edits` | Catalog table `base_revision_id`, `before` and `after` data objects | Ordered `edit-row` fragments, changed-cell count and typed base reference |
| `preflight-table` | `max_pages`, `expected_row_ids` and table `data` or a current edit base with `--state`. No operation ID needed. | Predicted record and page counts, ordered row IDs per page, and failed conditions |
| `validate` | `candidate_id` | Validation ID and policy, candidate SHA-256, pass/fail, diagnostics, checked pagination for tables and artifact reference on pass |
| `commit` | `candidate_id`, `validation_id` | Revision ID, revision number, typed edit reference and artifact ID |
| `export` | `revision_id` | PDF path in `exports/`, artifact ID and SHA-256 |
| `status` | `operation_id` only | Original operation receipt |

For example, write this to `patch.json`, replacing `<head>` with the revision ID returned by `inspect`, and run `adp-publishing --state demo patch --request patch.json`.

```json
{"operation_id":"change-spec","base_revision_id":"<head>","changes":[{"sku":"SKU-A","field":"spec","value":"300 ml"}]}
```

Use the returned ID in the next request, e.g. `{"operation_id":"check-spec","candidate_id":"<candidate>"}` with `validate`.

For another edit, use the returned `reference.request_field` as the request key and `reference.id` as its value. A committed revision can still include its originating `candidate_id` for lineage. To edit that revision, use its `base_revision_id` reference. If another branch has already committed, inspect the new head and apply just the intended edits there, then obtain fresh validation before committing.

In the fixed-card profile, `card-A` is the left slot and `card-B` the right slot. Each holds one SKU. Use the previous candidate's ID to compose a swap with field edits.

```json
{"operation_id":"exchange-placement","base_candidate_id":"<candidate>","slot_ids":["card-A","card-B"]}
```

A swap changes the candidate hash and keeps its product-data hash. It moves the complete cards, including their approved images. The product order in source JSON and each SKU's asset approvals stay the same. An invalid slot pair returns `INVALID_SLOT_PAIR`. A validation from before the swap returns `VALIDATION_STALE` if supplied for the new candidate.

For custom card input, call `init` with `operation_id`, `data`, `assets`, and `approved_assets`. Use `data: {"schema_version":1,"products":[... ]}` in SKU-A, SKU-B order. Each object has `sku`, `name`, `price`, `spec`, `description`, and `image`. Price is an ASCII digit string. Image IDs are lowercase PNG basenames. Map image IDs to `{"base64":"...","sha256":"..."}` in `assets`. Map each SKU to a list of approved image IDs in `approved_assets`. Each used image must be RGB PNG, 700×300. The input assets and their approval list become part of the workspace. Approvals are fixed at initialization in this profile.

The capability card enumerates the custom input shape and limits. An `UNSUPPORTED_DOCUMENT` diagnostic provides a JSON Pointer relative to `init.data` and lists missing or unknown keys where relevant. For example, `/products/0` with `missing: ["spec"]` points to the first record. A non-object `data` returns `INVALID_DOCUMENT`. A non-string field such as a numeric `spec` is reported by the field validator using its SKU and field name.

**Workflow 1 · Correct an overflowing field.** Read the head, patch SKU-A's `spec` to an overlong value, and validate that candidate. The response identifies the overflowing field. A commit using that evidence fails. Patch an approved replacement value from the original head or candidate, validate the new ID, commit with its new validation ID, then export the committed revision.

**Workflow 2 · Reorder edits and recover a receipt.** Start two fresh example workspaces. In one, set SKU-A's `image` to `sku-a-alt.png` and then change `description`. In the other, reverse the order. Each second patch receives the preceding candidate ID. Inspect and validate the intermediate candidate, then validate the final one. Using the intermediate validation ID with the final candidate gives `VALIDATION_STALE`. Send the final commit, discard its response, then run the same request again or query `status`. The PDF and final data should agree in both workspaces, with one committed revision in each.

**Workflow 3 · Compose placement and content edits.** A caller can edit a SKU, exchange the two slots, then apply a correction to that candidate. A text overflow diagnostic identifies its `sku`, `field` and `slot_id`. Use a new operation ID for the corrected candidate. The [public task fixture](examples/slot-swap-task.json) provides authorized values and outcome criteria for a consumer to choose its own command sequence.

Revision, artifact, and operation receipts are persisted together in a local SQLite database. A repeated operation ID with identical JSON returns the stored receipt. Using the ID for a different command or payload returns `OPERATION_ID_CONFLICT`. A recorded command error marks `correction_requires_new_operation_id`. Use a new operation ID when correcting that request or a failed validation. If example initialization failed because a dependency was missing, fix the dependency and send `{"operation_id":"init-corrected","example":true}` to `init`.

After a response is lost, query `status` with the same workspace and operation ID. If `status` returns `NOT_INITIALIZED` after the first `init`, there is no database at the supplied workspace path. Check the path and repeat the exact original `init` and operation ID in that workspace. If it returns `OPERATION_UNKNOWN`, the database exists and has no completed receipt for that ID. Repeat the original command, payload and ID if they are known. An export is a derived file and can be regenerated with a new operation ID if it was deleted. The database retains the authoritative PDF bytes.

The `fixed-card-ink@1` policy checks conservative glyph bounds against all four edges of each field. A new commit made with earlier validation returns `VALIDATION_STALE`. Run `validate` on that candidate using a new operation ID, then submit a new commit with the returned validation ID and another new operation ID. Saved receipts replay as recorded and committed PDFs retain their original bytes. For an older receipt without a typed edit reference, use `inspect` to retrieve the current reference.

## Build and verify

```text
python -m pip install build
python -m build
# In a fresh virtual environment, install the built wheel:
python -m pip install dist/agent_domain_publishing-0.1.0a6-py3-none-any.whl
python -m unittest discover -s tests -v
```

The tests launch CLI processes and independently check PDF text, row pagination, card placement and image pixels. They also check stale evidence, state preservation on rejection and receipt replay. Arbitrary Typst input, folios, PDF reverse editing, INDD/IDML exchange, PDF/X, physical printing, network filesystems and power-loss behavior are outside the verified scope. General agent selection, reuse and adoption rates remain unverified. [Release notes](release-notes.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
