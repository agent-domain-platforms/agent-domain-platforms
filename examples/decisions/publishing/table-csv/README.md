# Start a catalog table from CSV

[Sample CSV](sample.csv) · [Original PDF](before.pdf) · [Revised PDF](after.pdf) · [Converter](csv_to_init.py)

Use this example when you have ordered product rows with stable IDs and want a fixed four-column A4 table. It prepares local inputs for publishing's `catalog-table-a4@1` profile in Alpha 9 (`agent-domain-publishing` 0.1.0a5). The sample carries IDs such as `007` and prices such as `001490` through to PDF.

## Input format

| Column | Accepted value |
| --- | --- |
| `id` | A unique, case-sensitive string of 1–16 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. |
| `name` | Literal text up to 256 characters, with at least one non-whitespace character. |
| `price` | 1–12 ASCII digits. The converter preserves leading zeros and stores the value as a string. |
| `spec` | Literal text up to 256 characters, with at least one non-whitespace character. |

Use the exact header `id,name,price,spec` in that order and supply 1–100 rows. Save the file as comma-delimited UTF-8 CSV, with or without a BOM, up to 256 KiB. Quote fields that contain commas, and double any quotes inside a quoted field. The converter preserves field whitespace and row order. Use LF for any line break inside a quoted text field. Padded IDs and prices, missing or duplicate columns, duplicate IDs, and blank records fail the check.

This profile renders 11 whole rows per A4 page with fixed-width columns and a repeated header. Use a different workflow for images, product cards, other layouts, or editing an existing PDF. Convert spreadsheet cells to literal CSV values first and confirm that your spreadsheet retains any leading zeros.

## Prepare and check a local request

From this example directory, use Python 3.11 or newer. The converter uses the standard library and works offline.

```sh
python csv_to_init.py --input sample.csv --output catalog-init.json
```

Change only `--input` to try your own CSV. Choose a fresh `--output` in an existing directory that supports same-directory hard links. The converter reads the explicitly named input file and creates the JSON request without overwriting an existing destination. Keep the request private when it contains real product data.

A `ready_for_init` report confirms the conversion and structure checks. A `blocked` report gives an error code and, when available, a logical CSV record number and field name. The header is record 1. The converter's report omits input values and local paths. If `OUTPUT_WRITTEN_CLEANUP_FAILED` appears, the output was created but its temporary sibling could not be removed. Check the destination directory before retrying.

The actual CLI requires the installed Alpha 9 package, Typst 0.15.1, and the pinned Noto Sans KR TTF configured through `ADP_FONT_DIR`. Put Typst on `PATH` or set `ADP_TYPST`. [Alpha 9 publishing setup](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/README.md#install-locally)

```sh
adp-publishing --version
adp-publishing --state catalog-state init --request catalog-init.json
adp-publishing --state catalog-state inspect
```

Use a fresh state location. The release checks rendered fit during `init`. If it returns `INITIAL_VALIDATION_FAILED`, review `error.diagnostics` locally. A wide value can pass CSV conversion and still overflow a PDF cell. Keep the CLI responses and state local when working with private inputs.

## Reproduce the edit and check both PDFs

Run the synthetic test with the Python environment that has the publishing package installed. It uses that environment's PDFium binding to read exported files directly. Choose a new output directory.

```sh
python -B -O test_csv.py --out trial-table-csv
```

The test builds the request, initializes revision 0, changes row `007` using the returned revision reference, validates the candidate, commits revision 1, and exports both PDFs. It reads the four header cells and all 12 body cells from each A4 PDF and confirms that the earlier PDF stays unchanged. It also checks malformed inputs and a structurally valid CSV that the layout gate rejects. See the [recorded synthetic result](public-result.json). The [publishing guide](../../../../packages/publishing/README.md#compose-the-json-commands) documents the individual CLI calls.
