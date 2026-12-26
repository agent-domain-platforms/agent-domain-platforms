# Agent Domain Archives

Audit a batch of archival scans against a trusted page register, fix explicit
page assignments and carry forward the evidence that connects each OCR
transcript to its source image.

## Install

From this package directory, with Python 3.12 or newer:

```powershell
python -m pip install .
adp-archives capabilities
python examples/run_demo.py
```

The CLI works offline after installation. Every command result is JSON except
help and version. Successful commands exit 0. Request errors exit 2 and include
an `error` field. A completed validation can return `valid: false` with findings
and exit 0. `commit` checks the validation and refuses invalid candidates.

## Batch profile

Use strict comma-delimited CSV with the exact headers below, UTF-8 or UTF-8
with BOM. Identifiers and filename stems use lowercase ASCII letters, digits,
hyphens and underscores, begin with a letter or digit, and contain at most 64
characters. Windows device names are excluded.

| Input | Header | Meaning |
| --- | --- | --- |
| `expected.csv` | `page_id,kind` | Operator-trusted physical page register. Row order is page order. |
| `intake.csv` | `scan_id,page_id,kind,file` | One unique scan ID and file per acquisition. Each page ID and kind is an intake claim. |
| `scans/` | | Flat image folder whose files match the intake exactly. |
| `ocr.csv` | `page_id,image_sha256,file` | Optional record of the exact image bytes used to generate each OCR file. One record per page. |
| `ocr/` | | Flat folder of UTF-8 `.txt` records matching the OCR CSV. |

Kinds are `page`, `blank` and `foldout`. A blank page still has a scan. Supported
image filename extensions are `.png`, `.tif`, `.tiff`, `.jpg` and `.jpeg`. The
program treats scan contents as opaque bytes and uses SHA-256 for identity.
The profile supports at most 10,000 rows per CSV, 64 MiB per file and 512 MiB of
image and OCR bytes per snapshot. Use one store per batch and a separate output
directory with an existing parent. Use operator-controlled local paths and keep
input directories stable while programs read them. Path traversal, symlinks,
and Windows reparse points are rejected.

## Check register row order

Run the standalone source example from `examples/` or copy these three files
to an empty directory. It uses the standard library and the existing CSV
headers, accepts UTF-8 with or without a BOM, and requires a nonempty register.

```sh
python -I -S -B check-register-order.py register-order-expected.csv register-order-intake.csv
```

The JSON lists missing pages, repeated page claims, unregistered pages, kind
mismatches and repeated file references separately. `file_conflicts` lists
intake filenames whose exact strings appear more than once, even when scan
IDs and page IDs differ. `order` compares the relative row order of registered
pages with exactly one intake claim. The sample reports `order.differs: true`
for register order p1, p2, p10 and intake order p1, p10, p2. Treat the difference
as a review signal. CSV row order can only indicate capture order when the
intake explicitly records that order.

Exit 0 means comparison finished, even when `review_required` is true. Exit 2
returns JSON with `ok: false` and an error. Inspect the inputs before retrying
with corrected copies. The example leaves both CSVs intact and can be run
again with the same inputs. It checks CSV data only and opens no image or OCR
files. This example runs from source. The installed CLI and earlier preview
archives have their own command sets.

### Check required OCR submissions

When your handoff requires an OCR row for every ordinary `page`, run this
source-only check from `examples/`:

```sh
python -I -S -B check-register-order.py register-ocr-expected.csv register-ocr-intake.csv --ocr register-order-ocr.csv
```

All three scans are present in register order. The OCR CSV lists only p1.
The comparison exits 0 with `order.differs: false`, `missing_page_ids: []`,
`ocr.missing_page_ids: ["p10"]` and `review_required: true`. The earlier
row-order example uses a foldout for p10, so its OCR is optional.
The register determines the required pages, even if a scan is missing or
misclassified. Every blank still needs a scan. A missing blank scan appears in
the top-level `missing_page_ids`.

Under `ocr`, compare `required_page_ids` with `submitted_page_ids` in register
order. Blank and foldout submissions appear in `optional_submitted_page_ids`.
Missing required rows, unregistered IDs (in submission order), or repeated
filenames set `review_required` alongside the existing scan and order findings.
An OCR CSV with just the header reports all required pages missing. A missing
file, duplicate page ID, invalid lowercase SHA-256 or invalid text filename
returns exit 2. Correct the CSV copy and retry.

Omit `--ocr` to skip the submission check. The synthetic digest illustrates
the format. The example reads only CSVs and cannot determine recognition
quality or create text. Use the full batch CLI to check image bytes and
`current` or `stale` OCR bindings. An empty rework list alone cannot establish
complete submission.

## Compose a repair

Run `python examples/make_fixture.py case` to create a new local example case.
Pass the JSON `revision`, `candidate` and `validation` values into later commands.
Use a new operation ID for each distinct action.

```text
adp-archives --store case/state.sqlite import-batch --input case/source --operation-id intake
adp-archives --store case/state.sqlite audit
adp-archives --store case/state.sqlite propose --base <revision> --rework case/rework --remove s13-extra --remove s22 --remove s30 --operation-id repair
adp-archives --store case/state.sqlite validate --candidate <candidate> --operation-id review
adp-archives --store case/state.sqlite commit --candidate <candidate> --validation <validation> --operation-id approval
adp-archives --store case/state.sqlite export --revision <committed-revision> --output case/delivery --operation-id delivery
adp-archives --store case/state.sqlite verify-export --revision <committed-revision> --output case/delivery
```

The 40 acquisitions include a missing page 12, a repeated page 13, an
intentional blank at page 5 and a foldout recorded as a regular page at page 30.
Repair adds page 12, drops the extra acquisition, replaces page 22 and corrects
the foldout claim using the same image bytes. Page 22 is the only OCR record
whose bound image bytes differ after repair. Its previous OCR appears in the
export with its original source hash and `stale` status in `review.json`.
Send only ordered page IDs from `ocr_rework_page_ids` to an OCR workflow.

A rework directory uses the intake header and a corresponding `scans/`
folder. Use `--remove` for exact scan IDs and use fresh scan IDs for additions.
For a removal-only proposal, use a header-only intake CSV with no images.
The original batch and rework source are read-only. The committed copy is
ordered by the register. The manifest identifies the approved revision and
hashes the files. Verification rereads CSVs and media and checks their page
order, file bindings and content against the stored revision.

Run `adp-archives --store case/state.sqlite audit --check-image-reuse` to
review identical image bytes assigned to different page IDs. Each group names
the claimed pages, scans and files. The check suppresses a group only when
every scan and the trusted register agree that its page is blank. Matches are
leads for manual review because distinct pages can legitimately share an image.
The query is read-only and leaves approval and export evidence unchanged. It
does not detect images that differ after re-encoding or rescanning.

## Approve an OCR correction without replacing a scan

Use `propose-ocr` to stage operator-reviewed UTF-8 text for an existing OCR
record. The correction directory contains a strict `corrections.csv` and a
flat `ocr/` directory with exactly the listed `.txt` files. Use one row per
target page with the header `page_id,image_sha256,prior_ocr_sha256,file`.
From `audit --revision <base>`, use `current_image_sha256` for the target
image and `sha256` for the existing OCR **text** digest in that page's
`report.ocr_review` row. The `file` column names the submitted text file.
Use a trusted page register and a page with exactly one current scan.

```text
adp-archives --store case/state.sqlite audit --revision <base>
adp-archives --store case/state.sqlite propose-ocr --base <base> --corrections case/corrections --operation-id correct
adp-archives --store case/state.sqlite validate --candidate <candidate> --operation-id check-text
adp-archives --store case/state.sqlite commit --candidate <candidate> --validation <validation> --operation-id approve-text
adp-archives --store case/state.sqlite export --revision <committed-revision> --output case/delivery --operation-id deliver-text
adp-archives --store case/state.sqlite verify-export --revision <committed-revision> --output case/delivery
```

Validation lists per-page issues and the submitted and stored digests in
`ocr_corrections`. Any missing or ambiguous scan, missing existing OCR,
digest mismatch or unresolved batch validation blocks approval for the whole
submission. Successful approval records the same review with the new
revision. It preserves scan bytes, IDs and order, retains each output OCR
filename, and replaces only the submitted OCR entries. For stale prior OCR,
the correction text must have been reviewed against the current scan.
The original image and prior OCR digest are binding evidence. Operators
still decide whether the submitted text correctly transcribes the scan.

Use `python examples/run_ocr_demo.py` with the installed CLI to reproduce
an approval that edits one OCR file, preserves two scan images and verifies
the export. The correction profile uses page-level text sidecars and does
not edit searchable PDF layers or invoke an OCR engine.

## Compose a handoff audit

Use the exported bundle as a new intake for a receiving team or downstream
agent. Its independent store can audit the OCR bindings without the sender's
database. Verify against the sender's revision before transfer when available.

```text
adp-archives --store case/receiver.sqlite import-batch --input case/delivery --operation-id received
adp-archives --store case/receiver.sqlite audit
```

If the trusted register is unavailable, omit `expected.csv`. The report
includes repeated intake claims and requests the evidence needed to establish
missing pages, assignment and physical order. Such a snapshot cannot be
committed. Start a new store with the trusted register when it is available.

## Resume a workflow

Use `status` to find the current head and `status --operation-id <id>` to
retrieve a successful command receipt. An exact successful retry returns the
same references. Reuse of a successful ID with different payload or file content is
rejected. Validation findings and rejected commits leave the head intact.
After head movement, validate and approve a new candidate against the current
head. Inputs are captured by byte identity. A retry of an import or proposal
requires the same source and bytes, or you can read its stored receipt.
Export stages the copy, verifies it and publishes the directory by rename.
Retry recovers an identical completed copy and checks its contents. An existing
different or damaged directory returns an error and keeps its files.

## Scope and checks

The profile relies on operator-provided page identity, kind and OCR lineage.
It cannot infer identity, physical blanks or foldouts visually. OCR generation
and quality assessment, actual scanner integrations, IIIF, OCR-D, multipage
image interpretation and changing a register in place are outside this profile.

```powershell
$env:PYTHONPATH = 'src'
python -B -m unittest discover -s tests -v
```
