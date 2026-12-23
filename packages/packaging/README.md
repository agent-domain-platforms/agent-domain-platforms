# Agent Domain Packaging

[packaging-labels](https://github.com/agent-domain-platforms/packaging-labels) is the GitHub repository for the Python package `agent-domain-packaging`. Use the `adp-packaging` CLI to compare font sizes on editable SVG labels, verify exported PDFs, or check two SKU approvals for a shared EAN-13.

GitHub prerelease `v0.1.0-alpha.10` includes package version `0.1.0a5`. [GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_packaging-0.1.0a5-py3-none-any.whl) · [Source distribution](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_packaging-0.1.0a5.tar.gz) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

Agent Domain Packaging is a local platform for external agents to compose packaging design, editing, calculation, validation, and output operations over shared objects and revisions. Alpha.4 added opt-in digital EAN-13 quiet-zone inspection and experimental SKU-specific candidate generation from one SVG template.

| Platform layer | Alpha.4 profile | Extension boundary |
|---|---|---|
| Domain | One `Label` with a declared `Dieline`, `Copy` fields, one `Barcode`, and an external `ApprovalSpec`. A canonical template can create one candidate per SKU state. | `Package` and `Panel`, atomic multi-SKU batches, multiple `PrintProfile`s, and shared artwork |
| Workflow | Inspect source objects, edit text, anchor position or font size in declared copy fields, export a PDF, validate that exact source/output pair, confirm or discard a revision | Packaging creation, layout calculations, reusable transformations, additional converters and rules |
| State | Stable object, revision, artifact, and validation references. Local receipts and recovery | More production profiles and independently verified adapters |

## Installation and scope

Download the archive and verification files from the GitHub prerelease above. Match the archive name and package version to the release manifest. Compare the archive's SHA-256 against both the manifest and `SHA256SUMS`. Stop if any value differs. From the directory containing the wheel, run:

```powershell
Get-FileHash -Algorithm SHA256 .\agent_domain_packaging-0.1.0a5-py3-none-any.whl
```

Install the verified wheel and check the installed CLI:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\agent_domain_packaging-0.1.0a5-py3-none-any.whl
.\.venv\Scripts\adp-packaging.exe describe
```

Continue only if `describe` reports `ok: true`, `result.package: "agent-domain-packaging"`, and `result.version: "0.1.0a5"`. Stop on a mismatch. For the bare `adp-packaging` commands below, activate that environment or use its CLI executable path.

To install from the source distribution, use `agent_domain_packaging-0.1.0a5.tar.gz` in the hash and install commands. To build from a checkout, install `build` and run `python -m build` from this package directory, then install `dist/agent_domain_packaging-0.1.0a5-py3-none-any.whl`. Python 3.12 is the verification baseline. Compatible native PDF and barcode dependencies are required. Runtime uses local files and needs no account, API key, or network service.

For installation on a disconnected machine, bring the wheel and compatible dependency wheels in an offline wheelhouse and install with `pip install --no-index --find-links WHEELHOUSE WHEEL`. `describe` returns the capability descriptor bundled with the installed build. See this checkout's [capability card](capability.json) for the latest documentation. Local workflow checks do not establish public discovery, autonomous selection, or task-level costs.

The first profile accepts one local SVG in explicit millimetres with a one-to-one viewBox, one declared axis-aligned rounded rectangular cut path, simple editable Helvetica copy, and one declared EAN-13 region. The separate [approval specification](examples/approval.json) identifies the cut, required wording, safe inset, and expected barcode. ApprovalSpec schema version `"1"` is required. Unknown keys are rejected, including in cut, copy, and barcode objects. Coordinates are top-left millimetres. Only PDFs generated from supported SVG inputs by this package can bind to this job's validation. Ordinary SVG stylesheets, hidden or transparent content, external resources, imported PDF editing, outlined or rasterized copy, multiple panels, SKU batches, spot colors, ICC, and production or legal approval are outside this profile. A renderer failure, unsupported visibility, or unreadable barcode cannot authorize confirmation. Barcode data is read from rendered pixels. The check does not measure print grade or GS1 allocation.

SVG text, replacement text, and each approved copy field allow up to 1024 printable ASCII characters (U+0020 through U+007E). Use another text profile for accented or non-Latin characters. Keep the approved wording exact when choosing a font size.

In alpha.3 a copy field can declare an optional `min_font_size_mm` in ApprovalSpec v1. Supply a finite positive number authorized by the work order. `validate` checks the effective size of the source field and the glyphs in the exported PDF separately, including supported scaling. An undersized field reports `FONT_TOO_SMALL`. An unmeasurable PDF size reports `FONT_SIZE_UNVERIFIABLE` and cannot authorize confirmation. A field with no minimum keeps its existing checks. A minimum written only in task prose still needs an independent task-level check. The alpha.2 archive predates this optional key and rejects it.

Set `barcode.expected` to the exact approved 13-digit EAN-13 as a quoted JSON string, including any leading zeroes. If a spreadsheet or work order supplies only 12 digits, confirm the symbology and the full approved value before retrying. UPC-A input, numeric JSON values, and automatic padding are outside this profile. A readable barcode must still match the approval. In `validate`, check `result.status`, `result.issues`, and `result.pdf.observations.barcode_decoding.decoded` before committing.

### Optional barcode and SKU contracts

- **Digital quiet zones.** Set `barcode.quiet_zone` to `{"left_modules": 11, "right_modules": 7}` or approved larger integer distances up to 64 modules per side. `validate` first requires a matching decode, locates one upright standalone solid-black bar path in the actual PDF, and verifies the module pattern against its rendered pixels. The complete side strips must fit within `barcode.region_mm`. The digital measurement requires a white background and at least four pixels per module. It examines complete pixel cells inside the strips, with vector edge smoothing disabled, and treats an RGB channel below 250 as ink. Subpixel marks and geometry outside the observed strips can escape detection. The result gives required strip bounds, module width and intrusion bounds. An intrusion yields `BARCODE_QUIET_ZONE_INTRUSION`; insufficient resolution or uncertain geometry yields `BARCODE_QUIET_ZONE_UNVERIFIABLE`. Both prevent confirmation. Keep the field absent to skip quiet-zone measurement. Physical print grade, ink behavior, scanner tolerances, add-ons and GS1 allocation are outside this contract.
- **Experimental SKU derivation.** Supply `sku: {"id": "REFILL-A", "copy_id": "sku"}` and one declared copy field whose approval text is that SKU. The generator reads `barcode.template` with `bars_id`, `hri_id` and `body_bbox_mm: [left, top, right, body_bottom]`. The declared barcode group must contain a canonical black 95-module SVG path followed by a simple text node containing its current digits. Guard bars extend five modules below the body. See [the template preparation example](examples/alpha4/prepare.py) for the supported shape and JSON. Use a separate fresh state directory for each SKU, with independently approved copy and a valid EAN-13. The source template remains untouched, and only the declared copy, canonical bar path and human-readable barcode digits are replaced. The resulting PDF must independently validate the visible SKU field, other copy and decoded barcode against that job's spec. Use external authorization for these values. There is no bulk transaction or arbitrary barcode-artwork editor.

## JSON commands

Pass `--state DIRECTORY` before a job command. Each job mutation takes `--operation-id ID`. The response has `ok` and either `result` or an `error` with a code and explanation. A completed validation returns `ok: true` and a separate `result.status` of `pass`, `fail`, or `unknown`. A rejected operation returns `ok: false` and exit status 2. CLI help is human-readable.

On ordinary execution the exit status describes the command. `validate` can exit 0 with `result.status: "fail"` or `"unknown"`. `status --operation-id ID` can exit 0 after finding a receipt whose nested `result.ok` is false and whose `result.status` is `"failed"`. Read the nested verdict before taking the next action. An external process interruption can end the CLI without a JSON response or with an OS-specific exit status. Reopen the state, query the operation receipt, and retry the same request and operation ID if needed.

| Command | Input and output |
|---|---|
| `describe` | Returns capabilities. No state directory needed. |
| `init --svg PATH --spec PATH` | Imports one label and returns the label ID and baseline revision. An imported baseline has no passing evidence yet. |
| `derive-sku --svg TEMPLATE --spec APPROVAL --sku ID` | Checks the requested SKU against its approval and creates one unconfirmed candidate in a fresh state. Returns SKU, template and spec hashes, baseline and candidate revisions, and changed object IDs. |
| `audit-sku-ean13 --spec APPROVAL_A --spec APPROVAL_B` | Reads two ApprovalSpecs and flags both entries if distinct SKUs declare the same EAN-13. Run without `--state` or an operation ID. |
| `check-sheet-layout --spec SHEET.json` | Checks a declared rectangular sheet grid and artwork footprint against each label slot and the printer's printable bounds. Run without `--state`. |
| `inspect [--revision REV]` | Returns source objects, approval spec, active and committed revisions. Declared semantic fields include anchor position and effective `font_size_mm`. A historical revision remains inspectable. |
| `patch --base-revision REV --field ID [--text TEXT] [--x MM] [--y MM] [--font-size-mm MM]` | Changes one declared copy field in the active revision and returns a candidate revision. Size is a finite, positive number in page millimetres after transforms. A size-only patch preserves the anchor and other objects. |
| `compare-font-sizes --revision REV --field ID --font-size-mm MM [--font-size-mm MM ...] --out DIR` | Compares caller-supplied sizes for one copy field. Writes a separate receipt and passing proof PDFs while leaving the job unchanged. |
| `export --revision REV` | Renders the active candidate, or the committed revision when no candidate is active. Returns an artifact ID, SHA-256 and PDF path. |
| `validate --revision REV --artifact PDF_ID` | Returns status, issues, and a validation reference bound to the exact source, PDF, and approval spec hashes. |
| `commit --revision REV --validation CHECK_ID` | Promotes the active revision only if matching evidence passes and the PDF bytes still match. |
| `discard --revision REV` | Discards the active candidate and keeps its history. The old committed revision becomes active. |
| `status [--operation-id ID]` | Returns local state or an operation receipt including its original result or error. |

An edit produces a new revision, so existing PDFs and validation results still refer to the prior revision. An abandoned or failed candidate cannot advance the committed revision. Repeating an operation with the same ID and normalized arguments returns its original result. Reusing an ID for different arguments returns `OPERATION_CONFLICT`. `STALE_REVISION`, `STALE_ARTIFACT`, and `STALE_VALIDATION` call for a fresh inspection and evidence tied to the current revision. If the export response or its materialized file is lost, replay the same export to redeliver the recorded bytes. `status` itself only reads the receipt. Keep the same state directory at the same path across runs. The SQLite state and PDF artifacts form one local job.

Existing state, source revisions, and receipts remain readable. Alpha.4 used validator `basic-label-v1@0.1.0a4+quiet-zone.1`. The Alpha 10 wheel uses `basic-label-v1@0.1.0a5+quiet-zone.1`. To commit after upgrading, validate the current revision and its PDF with a new operation ID. Replaying an old validation retrieves its historical result, and a commit with that evidence returns `STALE_VALIDATION`.

## Compare font sizes

The Alpha 10 wheel includes `compare-font-sizes`. Check that `describe` lists the command. Each size uses the same stored revision, field, anchor, and approval specification. Pass 1 to 8 distinct positive sizes in effective page millimetres. A known historical revision works for comparison. Applying a size still requires an active revision. The Alpha 9 wheel predates this command.

From the package directory in PowerShell, prepare the synthetic work order and stage its approved copy:

```powershell
$cli = (Get-Command adp-packaging -CommandType Application).Source
New-Item -ItemType Directory label-fit-trial -ErrorAction Stop | Out-Null
$spec = Get-Content -Raw examples/consumer/approval.json | ConvertFrom-Json
($spec.copy | Where-Object id -eq 'product') | Add-Member -NotePropertyName min_font_size_mm -NotePropertyValue 4.25
$spec | ConvertTo-Json -Depth 16 | Set-Content label-fit-trial/approval.json -Encoding utf8
$state = 'label-fit-trial/state'
$initial = & $cli --state $state init --svg examples/consumer/input-label.svg --spec label-fit-trial/approval.json --operation-id import | ConvertFrom-Json
if (-not $initial.ok) { throw 'Label import failed' }
$long = & $cli --state $state patch --base-revision $initial.result.revision --field product --text 'BOTANICAL HAND SOAP REFILL' --operation-id approved-copy | ConvertFrom-Json
if (-not $long.ok) { throw 'Copy edit failed' }
& $cli --state $state compare-font-sizes --revision $long.result.revision --field product --font-size-mm 5 --font-size-mm 4 --font-size-mm 4.25 --out label-fit-trial/proofs
```

Read `result.candidates` in request order. At 5 mm the line exceeds the safe area and reports `TEXT_UNSAFE`. At 4 mm it reports `FONT_TOO_SMALL`. At 4.25 mm the generated PDF passes and its rendered barcode decodes to `2345678901234`. Each result includes its verdict and issues. Rendered candidates include PDF observations and a digest. Passing rows also point to the retained PDF. A zero exit code means the run completed. Even a completed comparison can have no passing size.

The command keeps the current candidate and confirmed revision in place. Its `comparison.json` and PDF proofs are stored in a directory separate from the job and carry `commit_eligible: false`. To apply a size, inspect the active revision, use `patch`, then `export` and `validate` through the job. Commit only if the job's validation passes and confirmation is requested. The command checks the supplied sizes for this profile and measures digital PDF output. It does not search unrequested sizes or certify physical print.

After a lost response, repeat the same request with the same completed output directory. Replay checks the SHA-256 of the complete saved request and result and the bytes of every retained PDF, then returns the saved result without rendering again. An unreadable or changed receipt, including one from an earlier development build without a checksum, returns `INVALID_COMPARISON_RECEIPT`. Different requests and damaged PDFs still return `COMPARISON_OUTPUT_CONFLICT` and `COMPARISON_PROOF_MISMATCH` respectively. To recover from a rejected or incomplete output, keep it for inspection and run the comparison in a fresh output directory. The checksum covers accidental changes. Anyone who can rewrite the receipt can also replace its checksum.

## Verify complete copy and size separately

Check `result.status` before confirming a label. In `result.pdf.observations.text[]`, find the field by `id` and compare its `text` and `font_size_check`. The font floor measures detected glyphs. An omitted glyph can leave the remaining glyphs above the minimum while `COPY_MISMATCH` fails the validation. Review `result.issues[].origin`, `element_id`, `expected` and `observed`. Use a fresh export and passing validation after restoring the approved wording.

From the package directory with the active Python environment, run the [synthetic check](examples/consumer/check_missing_glyph.py) in a fresh output directory:

```sh
python -B examples/consumer/check_missing_glyph.py --out label-glyph-trial
```

Both PDFs use 4.4 mm Helvetica against a 4.25 mm minimum. Dropping the `F` from `REFILL` leaves 22 measured glyphs instead of 23, and the font-size check still passes. The approval still requires `REFILL`, so the PDF copy check fails. The EAN-13 and its detected position stay the same. The failed candidate cannot replace the confirmed PDF. The example also runs a controlled PDF-only comparison against the complete SVG using the internal inspector. The public `validate` command requires a PDF artifact bound to its own revision. The example runs with the Alpha 10 wheel or the source checkout. The added capability guidance is part of the source checkout.

## Check a readable EAN-13 against its approval

After `validate`, read `result.status` and `result.pdf.observations.barcode_decoding.decoded[]`. Check the format, the decoded `text` and its `bbox_mm` against the approval. A valid decode of the wrong value reports `BARCODE_MISMATCH` with `expected`, `observed`, and a detected bounding box. If there is no valid decode, `BARCODE_UNREADABLE` leaves the barcode decision `unknown`. Only a passing validation can confirm the current revision. Repeating its operation ID retrieves the recorded result. Use a new operation ID for fresh validation.

The source checkout adds a second scan when `render_dpi` is below 600 and the PDF checks otherwise pass with a single matching decode. It reads the same PDF region at 600 dpi and reports both sets of records under `barcode_decoding.decoded` and `barcode_decoding.recheck.decoded`. Multiple valid records or no valid recheck yield `unknown` with `BARCODE_AMBIGUOUS` or `BARCODE_RECHECK_UNREADABLE`. A single different value yields `fail` with `BARCODE_RECHECK_MISMATCH`. The quiet-zone check still uses the requested resolution. The decoder can return one record for two copies of an identical code or miss a symbol. A passing check establishes the decoded value under this profile. The physical number of symbols remains unverified.

The published Alpha 10 wheel uses a single scan. The checkout uses validator suffix `+quiet-zone.1-barcode-recheck.1`. Existing validation receipts remain readable, and a new confirmation requires fresh evidence from a new validation operation ID. Rerun earlier font-size comparisons in a fresh output directory after the validator changes.

From the package source directory with the installed Alpha 10 environment or the checkout's package on `PYTHONPATH`, run the [synthetic comparison](examples/consumer/check_barcode_value.py) into a fresh directory:

```sh
python -B examples/consumer/check_barcode_value.py --out label-ean-trial
```

Use `report.json` to compare the three cases under one ApprovalSpec. The approved EAN-13 `2345678901234` passes. The valid `2345678901241` decodes at the same position within one 600 dpi pixel, but fails the approval. A solid mark in the same envelope gives no valid decode. Both negative cases block confirmation and leave the approved control intact. The checker reads this job's exported PDF. Use a separate reader to assess an independently supplied PDF and a separate test to assess physical printing.

## Audit two approvals

The Alpha 10 wheel includes `audit-sku-ean13`. Check that `describe` lists the command. Each input must be a complete ApprovalSpec v1 JSON file with a distinct `sku.id`, its matching approved copy field, and a valid 13-digit `barcode.expected` string under `EAN-13`. The command preserves leading zeroes. The Alpha 9 wheel predates this command.

From this package directory in PowerShell, prepare synthetic approvals and run the audit:

```powershell
python examples/alpha4/prepare.py sku-audit-trial
adp-packaging audit-sku-ean13 --spec sku-audit-trial/approval-a.json --spec sku-audit-trial/approval-b.json
```

Exit 0 means the audit completed. Read `result.status` for `pass` when the declarations have distinct EAN-13 values or `review` when both SKUs share one. In the shared case, both entries report `review` and the `EAN13_SHARED_BY_MULTIPLE_SKUS` issue identifies the two zero-based input indexes. Each entry carries its input order, SKU, EAN-13, status, and raw input SHA-256. Duplicate SKU IDs, malformed approvals, or unreadable files return exit 2 with a JSON error.

Repeat the same command to obtain the same result from unchanged inputs. The audit reads local JSON and returns JSON to stdout. It writes no files and creates no label state. Review a shared number against the authorized product records. The audit covers the two submitted declarations. It does not inspect artwork or physical labels, confirm ownership, issue codes, or approve production.

## Compare a delivered PDF with the approved bytes

After `validate` reports `result.status: "pass"`, retain its `result.artifact_sha256` with the SKU, `revision`, `validation` and authorization record outside the delivery folder. Select the digest for the intended SKU and revision. The check needs that independently retained value and the received file path.

Once transfer completes, run the [standalone example](examples/check_delivery_pdf.py) from the package source directory with the Python 3.12 or 3.13 standard library. Replace `APPROVED_SHA256` with the exact 64-digit digest.

```sh
python -I -S -B examples/check_delivery_pdf.py --approved-sha256 APPROVED_SHA256 --delivery "delivery/print.pdf"
```

Read the JSON `status`, `expected_sha256` and `actual_sha256`. Exit codes are `0` for `match`, `1` for `mismatch`, `2` for `invalid_hash` or `invalid_arguments`, `3` for `missing`, and `4` for `read_error`. A same-name SKU swap fails the comparison. Repeat with the approved copy to check a restoration. The example reads the delivery file and writes only JSON to stdout. Replaying an old package validation operation ID retrieves its recorded result. Use the received path for a new byte comparison.

The digest can come from the public Alpha 10 command. Run this example from the source checkout as a separate operation. A match establishes byte equality against the retained digest. Use separate checks for visual equivalence, signatures, PDF compliance, and physical printing.

## Check sheet registration before a proof

`check-sheet-layout` is available in this development checkout. Check for it in `describe`. Use measured sheet and slot dimensions, pitch, margins, the printer's printable rectangle, and the signed translation measured on a proof. For artwork from a single-label job, use its geometry only if the dimensions match the intended slot on the sheet. Supply the actual planned ink extents, including any mark that needs to fit inside the label. The command reads a separate JSON file and leaves artwork, barcodes, ApprovalSpecs and job state untouched.

```powershell
adp-packaging check-sheet-layout --spec examples/sheet-layout.json
```

The example uses synthetic dimensions. The six labels all extend past the right edge of their own slots, and `r1c3` and `r2c3` also extend past the printer rectangle. Read `result.status`, then `result.placements[]` for one-based IDs, slot and artwork bounds, clipping sides, margin violations and overlapping IDs. `result.correction` reports the inclusive additional X and Y ranges and the nearest adjustment. Here `nearest_delta_mm` is `[-4.0, 0.0]`. Adding this delta to the declared `[5, 0]` offset gives `[1, 0]`. Rerun the check with the updated value. When the layout cannot be corrected by translation, ranges are `null` and `reason_codes` identify the constraint. A geometry failure still exits 0 with `result.status: "fail"`. A malformed spec is rejected with exit 2.

The spec requires these fields. Coordinates use top-left millimetres. Numeric measurements must be finite, bounded to ±10,000 mm and given in increments of 0.001 mm. The spec has a 16,000-byte limit and supports up to 256 slots.

| Field | Meaning |
| --- | --- |
| `schema_version` | String `"1"`. Extra and duplicate keys are rejected. |
| `sheet_size_mm`, `label_size_mm` | Positive `[width, height]` pairs for the sheet and each identical physical slot. |
| `rows`, `columns`, `pitch_mm` | Positive integer grid counts and positive `[horizontal, vertical]` distances between adjacent slot origins. |
| `margins_mm` | `[left, top, right, bottom]` reserved sheet edges. Left and top locate the first slot. |
| `artwork_insets_mm` | `[left, top, right, bottom]` clearances from each nominal slot edge to the planned rectangular artwork bounds. Zero describes full-slot artwork. |
| `printable_bbox_mm` | The measured or supplied printer boundary `[x0, y0, x1, y1]` inside the sheet. |
| `offset_mm` | `[dx, dy]` artwork displacement. Positive values move right and down. |

The returned `sheet_check_id` and `sheet_spec_sha256` bind the result to the exact input bytes. Repeating the same spec returns the same result. Edge contact is allowed. The check uses one translation across an axis-aligned grid. Use separate workflows for PDF imposition, artwork and barcode verification, printer calibration, scaling, skew, feed drift, bleed, and nonrectangular slots.

## Alpha.4 CLI examples

Run from this package directory in PowerShell after installing the wheel. First prepare the independently specified synthetic inputs. Choose a new output directory for each run:

```powershell
$cli = (Resolve-Path .\.venv\Scripts\adp-packaging.exe).Path
$demo = Join-Path (Get-Location) 'label-alpha4-demo'
python examples/alpha4/prepare.py $demo
function Invoke-Alpha4Label($job) {
  $reply = & $cli --state (Join-Path $demo $job) @args | ConvertFrom-Json
  if (-not $reply.ok) { throw ($reply.error | ConvertTo-Json -Depth 8 -Compress) }
  $reply.result
}
```

**1. Detect ink in the quiet zones even when the two PDFs decode to the same EAN-13.** The approved clean file can be committed. The marked file requires a corrected source SVG and a fresh validation.

```powershell
foreach ($case in 'blocked','clean') {
  $job = "quiet-$case"
  $r = (Invoke-Alpha4Label $job init --svg "$demo/$job.svg" --spec "$demo/quiet-approval.json" --operation-id init).revision
  $a = Invoke-Alpha4Label $job export --revision $r --operation-id export
  $v = Invoke-Alpha4Label $job validate --revision $r --artifact $a.artifact --operation-id check
  $v.status
  $v.pdf.observations.barcode_decoding.decoded
  $v.pdf.observations.barcode_quiet_zone
  if ($v.status -eq 'pass') {
    Invoke-Alpha4Label $job commit --revision $r --validation $v.validation --operation-id confirm
  }
}
```

**2. Generate and validate separate proofs from a shared template.** The two generated PDFs and their approval evidence are stored in their respective SKU states.

```powershell
foreach ($code in 'a','b') {
  $sku = "REFILL-$($code.ToUpperInvariant())"
  $r = (Invoke-Alpha4Label $sku derive-sku --svg "$demo/sku-template.svg" --spec "$demo/approval-$code.json" --sku $sku --operation-id derive).revision
  $a = Invoke-Alpha4Label $sku export --revision $r --operation-id export
  $v = Invoke-Alpha4Label $sku validate --revision $r --artifact $a.artifact --operation-id check
  if ($v.status -ne 'pass') { $v.issues; continue }
  Invoke-Alpha4Label $sku commit --revision $r --validation $v.validation --operation-id confirm
  $a.path
}
```

If a response is lost, query `status --operation-id derive` in the same SKU state or replay the exact request. Cross-SKU artifact and validation references are rejected. A failed candidate leaves the previous revisions and other SKU proofs intact.

## Existing copy workflows

The example uses independently authored synthetic wording, dimensions, and barcode data. Use a fresh directory and operation IDs per job. In PowerShell, define a helper from the package directory. If the virtual environment is elsewhere, set `$cli` to its installed executable.

```powershell
$cli = (Resolve-Path .\.venv\Scripts\adp-packaging.exe).Path
function Invoke-Label { & $cli --state .\runtime-state\demo @args | ConvertFrom-Json }
$r0 = (Invoke-Label init --svg examples/label.svg --spec examples/approval.json --operation-id import).result.revision
Invoke-Label inspect
```

**1. Change approved copy, observe the failure, and reduce its font size.** At the original size the longer approved string crosses the safety boundary. Inspect the issue's field, observed bounding box and expected safe rectangle. Use a size-only patch to keep the anchor fixed.

```powershell
$r1 = (Invoke-Label patch --base-revision $r0 --field product --text 'SYNTHETIC SOAP BAR' --operation-id copy).result.revision
$a1 = (Invoke-Label export --revision $r1 --operation-id export-1).result.artifact
$failed = (Invoke-Label validate --revision $r1 --artifact $a1 --operation-id check-1).result
$failed.status
$failed.issues
$r2 = (Invoke-Label patch --base-revision $r1 --field product --font-size-mm 4.5 --operation-id resize).result.revision
$a2 = (Invoke-Label export --revision $r2 --operation-id export-2).result.artifact
$checked = (Invoke-Label validate --revision $r2 --artifact $a2 --operation-id check-2).result
Invoke-Label commit --revision $r2 --validation $checked.validation --operation-id confirm-2
```

**2. Recover a lost export response after the candidate changes.** Temporarily change quantity, run export without retaining the response, then restore the approved quantity in a newer candidate. Recover the earlier receipt and inspect the current job before using evidence. The old PDF remains tied to the old revision.

```powershell
$r3 = (Invoke-Label patch --base-revision $r2 --field quantity --text '90 g' --operation-id trial-quantity).result.revision
Invoke-Label export --revision $r3 --operation-id output-lost | Out-Null
$r4 = (Invoke-Label patch --base-revision $r3 --field quantity --text '100 g' --operation-id restore-quantity).result.revision
Invoke-Label status --operation-id output-lost
Invoke-Label export --revision $r3 --operation-id output-lost
Invoke-Label inspect
$a4 = (Invoke-Label export --revision $r4 --operation-id export-4).result.artifact
$v4 = (Invoke-Label validate --revision $r4 --artifact $a4 --operation-id check-4).result.validation
Invoke-Label commit --revision $r4 --validation $v4 --operation-id confirm-4
Invoke-Label commit --revision $r4 --validation $v4 --operation-id confirm-4
```

## Verification

From the package directory with the built wheel installed, run `python -m unittest discover -s tests -v` using that environment's Python. The workflow checks use independently defined expectations in [expected_workflows.json](examples/expected_workflows.json) and reopen the exported PDF to inspect text, positioning, and barcode pixels. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the source and dependency licensing boundaries.

The separately authored [consumer task](examples/consumer/task.md) provides synthetic inputs and constraints for an independent run. It can be handed to an agent without the worked example or regression expectations. See the [release notes](release-notes.md) for verification scope and historical results.
