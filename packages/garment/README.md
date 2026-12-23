# agent-domain-garment

Browse the source in the [garment-patterns](https://github.com/agent-domain-platforms/garment-patterns) GitHub repository. Install the `agent-domain-garment` package from the release below and use `adp-garment` to edit FreeSewing Sandy skirt measurements, check the waistband-to-skirt seam, and export SVG.

GitHub prerelease `v0.1.0-alpha.10` includes `agent-domain-garment` `0.1.0-alpha.5`. [Release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [npm archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent-domain-garment-0.1.0-alpha.5.tgz) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

The restricted FreeSewing Sandy profile supports a 40 or 50 mm finished waistband height and an experimental three-size batch. Agents can inspect state, edit candidates, regenerate geometry, validate, commit and export. A size batch preserves its committed base and reports each size independently.

This release includes `diagnose-scale` for Sandy SVG exports and `edit-measurements` for changing two dimensions in one candidate.

Node.js **22+** is required. Python, an AI provider and a hosted service are not required. Eight direct FreeSewing dependencies remain pinned to **4.10.2**. The package also pins the Saxes XML parser to 6.0.0. The `--help` option and `capability` command return the same JSON card. See [capability.json](capability.json).

## Install from GitHub

Download `agent-domain-garment-0.1.0-alpha.5.tgz` from the GitHub prerelease. Match the filename and package version to the release manifest. Compare the archive's SHA-256 with both the manifest and `SHA256SUMS`. Stop if any value differs. Run these commands in a consumer npm project.

```sh
npm install ./agent-domain-garment-0.1.0-alpha.5.tgz
npm exec --offline -- adp-garment capability
```

Installation needs registry access or a populated cache for dependencies. The installed CLI returns its capability card under `result`. Stop unless the response has `ok: true`, `result.package.name` equal to `agent-domain-garment`, and `result.package.version` equal to `0.1.0-alpha.5`. The installed `availability` fields for `diagnose-scale` and `edit-measurements` retain their pre-publication labels.

The older `0.1.0-alpha.3` archive predates the waistband-height and three-size workflows.

Contributors need **pnpm 11.25.0 and Node.js 22.13+** for the source lockfile workflow. Run these commands from this package directory. `pnpm pack` produces `agent-domain-garment-0.1.0-alpha.5.tgz` for local testing.

```sh
pnpm install --frozen-lockfile
pnpm test
pnpm pack
```

`node --test test/*.test.mjs` and `npm pack` are alternatives with source dependencies installed. These build/check commands are separate from the Node.js 22+ package runtime requirement.

## Settings and waistband height

[examples/sandy.json](examples/sandy.json) remains the synthetic legacy input. Required top-level fields are `profile`, `unit`, `measurements`, `seam_allowance_mm` and `waistband_overlap_ratio`. The only optional field is `waistband_finished_height_mm`. All four measurement keys are required; unknown fields are rejected.

| Field | Accepted values |
| --- | --- |
| `profile`, `unit` | `sandy-straight-v1`, `mm` |
| `measurements.waist` | finite number, 400-1600 mm |
| `measurements.hips` | finite number, 400-2000 mm |
| `measurements.waistToFloor` | finite number, 900-1200 mm |
| `measurements.waistToHips` | finite number, 100-400 mm |
| `seam_allowance_mm` | 0 or 10 |
| `waistband_overlap_ratio` | 0 or 0.03 |
| `waistband_finished_height_mm` | optional finite number, 40 or 50 |

`waistToHips` is a single vertical distance required at initialization. This profile has no separate front and back hip landmarks, and neither measurement edit command changes `waistToHips`. Use a different drafting workflow when the front and back reference lines must differ.

For `INVALID_INPUT`, start with `error.details.field`. When present, `missing_required_fields` and `unexpected_fields` identify key mismatches. `expected_type` and `received_type` identify type errors, including an object or a numeric string supplied in place of a number. A numeric range error lists `min` and `max` in mm.

Omitting the height preserves legacy automatic behavior: 40 mm at or below `waistToFloor=1125`, and 50 mm above it. No default key is inserted into old settings, so omission preserves their existing hashes and references. Explicit height overrides that choice. `edit --field waistband_finished_height_mm --value auto` removes the optional key; the string `auto` is an edit command value, not a valid value in settings JSON.

The profile uses a straight waistband at natural waist, no gathering, a half-circle ratio and one panel. Nominal finished length stays at `waistToFloor / 2`; skirt radial length is nominal length minus finished band height. At `waistToFloor=1030`, choosing 50 mm gives 515 mm nominal length and 465 mm radial length. Seam and cut outlines, waistband fold/notch references and SVG geometry must be regenerated and validated together. Geometry checks do not establish physical fit or sewing tolerances.

## Commands and references

Every state command takes `--state <state.json>`. `capability`, `--help` and `version` do not. Success is `{ "ok": true, "command": "...", "result": {...} }`; a command error is `{ "ok": false, "command": "...", "error": { "code": "...", "message": "...", "details": {...} } }` with a nonzero exit status.

| Command | Additional arguments |
| --- | --- |
| `init` | `--input <settings.json> --operation-id <id>`; new state only |
| `inspect` | Optional one of `--candidate <id>`, `--revision <id>`, `--grade <id>`; default head |
| `edit` | `--base <revision-id> --field waist\|waistToFloor\|seam_allowance_mm\|waistband_finished_height_mm --value <value> --operation-id <id>` |
| `edit-measurements` | `--base <revision-id> --input <measurements.json> --operation-id <id>` |
| `regenerate` | `--candidate <id> --operation-id <id>` |
| `validate` | `--candidate <id> [--artifact <id>] --operation-id <id>` |
| `commit` | `--candidate <id> --validation <id> --operation-id <id>` |
| `export` | `[--revision <id>] --out <new-directory> --operation-id <id>` |
| `diagnose-scale` | `--svg <pattern.svg> [--state <state.json> [--revision <id>]]` |
| `check-projection` | `--state <state.json> --svg <pattern.svg> --area <area.json> [--revision <id>]` |
| `grade` | `--base <committed-revision-id> --input <size-table.json> --operation-id <id>` |
| `export-grade` | `--grade <grade-id> --out <new-directory> --operation-id <id>` |
| `status` | `--operation-id <id>` |

Individual edits link `revision_id`, `candidate_id`, `candidate_hash`, `artifact_id` and `validation_id`. The same operation ID and payload return the original receipt; changed payloads require new IDs or receive `OPERATION_ID_CONFLICT`. A replay does not recheck or restore files. `status` reports lookup success in outer `ok`; read `result.response.ok` for the recorded operation's outcome. A returned grade can have outer `ok:true` and `result.passed:false`: inspect every row before exporting.

## Workflow 1: choose height, validate, commit, export

Run these PowerShell examples in a consumer project after installing the GitHub archive. Use new state/output paths for a new run. IDs come from `.result`.

```powershell
function Invoke-Garment {
  $reply = & npm exec --offline -- adp-garment @args | ConvertFrom-Json
  if ($LASTEXITCODE -ne 0 -or -not $reply.ok) { throw ($reply | ConvertTo-Json -Depth 20) }
  return $reply.result
}
$state = './sandy-height-state.json'
$baseline = Invoke-Garment init --state $state --input ./node_modules/agent-domain-garment/examples/sandy.json --operation-id init-1
$change = Invoke-Garment edit --state $state --base $baseline.revision_id --field waistband_finished_height_mm --value 50 --operation-id height-1
$draft = Invoke-Garment regenerate --state $state --candidate $change.candidate_id --operation-id height-draft-1
$check = Invoke-Garment validate --state $state --candidate $change.candidate_id --artifact $draft.artifact_id --operation-id height-check-1
if (-not $check.passed) { throw ($check | ConvertTo-Json -Depth 20) }
$committed = Invoke-Garment commit --state $state --candidate $change.candidate_id --validation $check.validation_id --operation-id height-commit-1
Invoke-Garment export --state $state --revision $committed.revision_id --out ./out-height-50 --operation-id height-export-1
```

For a source checkout, replace the helper's invocation with `& node ./bin/adp-garment.mjs @args` and use `./examples/sandy.json`. Restoring automatic height uses the same edit/regenerate/validate/commit lifecycle with `--value auto`. Waist, waist-to-floor and seam-allowance edits remain supported. Export produces `pattern.json`, `pattern.svg` and `manifest.json` with saved bindings and hashes.

### Change waist and waist-to-floor in one candidate

In the consumer project, use the `Invoke-Garment` helper from workflow 1 and a fresh state path. The input shape contains exactly `measurements.waist` and `measurements.waistToFloor`. Both are finite numbers in mm. Waist accepts 400–1600 mm and waist-to-floor accepts 900–1200 mm, inclusive. The operation inherits the other settings from the current committed Sandy revision.

```powershell
$pairState = './sandy-pair-state.json'
$pairBase = Invoke-Garment init --state $pairState --input ./node_modules/agent-domain-garment/examples/sandy.json --operation-id pair-init
'{"measurements":{"waist":800,"waistToFloor":1160}}' | Set-Content -Encoding utf8 ./sandy-measurements.json
$pair = Invoke-Garment edit-measurements --state $pairState --base $pairBase.revision_id --input ./sandy-measurements.json --operation-id pair-edit
$pair.settings.measurements
```

Success creates one candidate. Use its `candidate_id` with `regenerate`, `validate` and `commit`, then export the resulting revision as in workflow 1. An out-of-range pair returns `INVALID_INPUT` and leaves both committed dimensions and all existing candidates intact. Parsed requests use the measurement values and base revision for retry matching. Use a new operation ID after changing either value.

### Diagnose a Sandy SVG's document scale

From the consumer project, run these commands after exporting a Sandy pattern. Pass the SVG alone to check an exported or copied file. Add `--state` to compare its bytes with a committed revision. Omit `--revision` to use that state's head.

```powershell
npm exec --offline -- adp-garment diagnose-scale --svg ./out-height-50/pattern.svg
npm exec --offline -- adp-garment diagnose-scale --svg ./out-height-50/pattern.svg --state $state --revision $committed.revision_id
```

Read `result.status` even when `ok` is `true`. The command expects the Sandy export's `scalebox metric` path to measure 100 × 50 mm. A supported marked rectangle returns `pass` or `mismatch` with `measured_mm`. The report includes the explicit `viewport_mm`, `view_box`, path spans in `metric_box_user_units`, and `units_per_mm`. For each axis, divide the `viewBox` span by the viewport length in mm, then divide the path span by that ratio. Doubling both `viewBox` spans while retaining the original viewport changes the reported size to 50 × 25 mm. The 0.000001 mm comparison tolerance covers numeric calculation.

`indeterminate` carries a `reason` and leaves `measured_mm` null when the reference is missing or ambiguous, or the geometry uses unsupported units, aspect ratios, paths or transforms. The command reads the Sandy UTF-8 SVG subset with an explicit mm viewport, an axis-aligned metric path, and optional translations. It resolves SVG namespaces and XML character references when identifying the metric path. Malformed XML and DTDs produce `INVALID_SVG`. Reading the SVG requires no external resources. Physical projection, printer scaling, CSS rendering, and fit require separate checks.

`reference.matches_export` is a byte-hash comparison with the selected committed SVG. An edited file may still pass the scale check. Command errors such as an unreadable file, invalid XML, or an invalid committed reference use the regular nonzero error envelope. The diagnostic never writes the SVG or state and accepts no operation ID. A repeated call reads the current bytes again.

For a short comparison, wrap only the metric path in a copy of a Sandy export with `<g transform="scale(2)"><g transform="scale(0.5)">…</g></g>`, where the ellipsis is the original path. Run `diagnose-scale --svg` on that copy. The reported `units_per_mm` may still be `[1, 1]`, while the result is `indeterminate` with `unsupported_transform_or_style` and `measured_mm: null`. Remove the path and leave both groups in place to get `metric_box_missing`. Use the unmodified export to recover a supported metric path and, with its saved state, verify the committed byte match. A viewport ratio or apparently cancelling transforms alone cannot establish the scale of an unknown file.

#### Reproduce a mixed-unit viewport

In the package source directory, use PowerShell 7 and unused output paths. The stock synthetic export has a width of `1538.02mm` and a height of `741.22mm`.

```powershell
node ./bin/adp-garment.mjs init --state ./scale-mm-state.json --input ./examples/sandy.json --operation-id scale-mm-init
node ./bin/adp-garment.mjs export --state ./scale-mm-state.json --out ./scale-mm-export --operation-id scale-mm-export
$svg = Get-Content -Raw -Encoding utf8 ./scale-mm-export/pattern.svg
$mixed = $svg.Replace('height="741.22mm"', 'height="74.122cm"')
if ($mixed -ceq $svg -or (Test-Path ./scale-mixed.svg)) { throw 'Expected the stock height and an unused copy path.' }
Set-Content -Encoding utf8NoBOM -NoNewline ./scale-mixed.svg -Value $mixed
node ./bin/adp-garment.mjs diagnose-scale --svg ./scale-mixed.svg --state ./scale-mm-state.json
```

Both the Alpha 10 installed CLI and the source CLI return `ok: true` with `result.status: "indeterminate"`, `result.reason: "missing_mm_viewport"`, `result.measured_mm: null` and `result.reference.matches_export: false` for this copy. `74.122cm` expresses the same length as `741.22mm`, but the diagnostic requires explicit `mm` for both root dimensions and performs no unit conversion. Start with the original Sandy export. A doubled `viewBox` with the original mm viewport yields `mismatch`, and an unsupported transform on the marker or an ancestor yields `indeterminate` with `unsupported_transform_or_style`.

### Check whether an export fits a projection area at 1:1

From the package source directory, use the project and export from the source variant of workflow 1. `check-projection` is available in the source checkout. The Alpha 10 archive above predates this command.

```powershell
'{"unit":"mm","width_mm":1600,"height_mm":800,"margin_mm":10,"origin_mm":[10,10]}' | Set-Content -Encoding utf8 ./projection-area.json
node ./bin/adp-garment.mjs check-projection --state ./sandy-height-state.json --svg ./out-height-50/pattern.svg --area ./projection-area.json
```

Use the measured width and height of the rectangular projection area as inputs. The margin reserves space on each side. `origin_mm` places the SVG viewport top-left relative to the area's top-left. The check keeps the existing layout and orientation at 1:1. It uses HEAD unless `--revision` selects another committed revision, and requires the exact exported SVG bytes. The command leaves the project and SVG untouched and accepts no operation ID.

Read `result.status` even when `ok` is `true`. A `pass` means the metric rectangle and cut and seam centerlines fit the stated placement. `features` reports bounds in `[left, top, right, bottom]` order and any overflow of the SVG viewport or usable area. At zero seam allowance, `seam_and_cut` is a shared contour. A cropped placement or a scaled export returns `mismatch`. An unsupported viewport or an edited SVG can return `indeterminate` and no bounds. Use `result.reason` and recheck the original export or a corrected area.

The source checkout also reports `result.cut_fit`. Its `usable_size_mm` subtracts the margin on both ends of each axis. Each `pieces` row gives the part, contour role, `size_mm`, `excess_mm` and `fits` for the fixed export orientation. Sizes and excesses use named `width` and `height` values in millimetres. `fits` treats an excess of at most 0.00000001 mm as arithmetic noise. Translating the export via `origin_mm` leaves this diagnosis unchanged.

When `result.reason` is `outside_projection_area` and `cut_fit.all_pieces_fit` is true, each cut piece fits individually by size and the stated placement still clips. If a piece has `fits: false`, its `excess_mm` identifies the dimension that exceeds the usable area. An unverified scale or SVG reference leaves `cut_fit` null. Previous source previews and archives retain their original response fields.

This checks the marked geometry and reports the rectangle's position for alignment. Rotation, rearranging pieces to fit together, stroke visibility, fonts, other SVG annotations, Illustrator layers, tiled PDF output, optical calibration and physical fit need separate checks.

## Workflow 2: inspect and export a three-size batch

Continue from workflow 1. [examples/size-table.json](examples/size-table.json) supplies synthetic S/M/L rows; the labels are illustrative, not a sizing standard. Each row must supply all four measurements. The batch inherits seam allowance, overlap and the height policy from its committed base; this example therefore uses explicit 50 mm height in every row.

```powershell
$headBefore = Invoke-Garment inspect --state $state
$table = './node_modules/agent-domain-garment/examples/size-table.json'
$batch = Invoke-Garment grade --state $state --base $headBefore.revision_id --input $table --operation-id grade-1
$review = Invoke-Garment inspect --state $state --grade $batch.grade_id
$review.sizes | Select-Object id,passed,artifact_id,validation_id,error,failures
if (-not $review.passed) { throw ($review | ConvertTo-Json -Depth 20) }
Invoke-Garment export-grade --state $state --grade $batch.grade_id --out ./out-three-sizes --operation-id grade-export-1
$headAfter = Invoke-Garment inspect --state $state
if ($headAfter.revision_id -ne $headBefore.revision_id) { throw 'Batch moved the committed head' }
$retry = Invoke-Garment grade --state $state --base $headBefore.revision_id --input $table --operation-id grade-1
if ($retry.grade_id -ne $batch.grade_id) { throw 'Retry changed the batch reference' }
```

For a source checkout, use the source helper described above and `./examples/size-table.json`.

A size table is `{ "unit": "mm", "sizes": [{ "id": "S", "measurements": {...} }, ...] }` with exactly three rows. IDs use ASCII letters, digits, `_` or `-`, start with a letter or digit, contain at most 32 characters, and are unique ignoring case. Submitted order is retained; rows are not sorted or interpolated. `adjacent_deltas_mm` entries contain `from`, `to`, `measurements` and `geometry`, with signed differences `to - from`. The two delta maps are null when either adjacent row failed.

`grade` returns `grade_id`, `project_id`, `base_revision`, `input_sha256`, `passed`, `sizes` and `adjacent_deltas_mm`. Every size reports `id`, `settings`, `passed`, `artifact_id`, `validation_id`, `geometry_mm` and `failures`. Passing rows' `geometry_mm` contains validated `stitched_waist`, `waistband_attachment`, `nominal_length` and `skirt_radial_length`; failed rows have null geometry. Input/generation failures carry a categorized `error` and may have no artifact or validation. Verification failures appear in `failures`. Failed rows remain reviewable through `inspect --grade`; fix the input and submit it under a new operation ID. Invalid table structure or unsafe/duplicate IDs reject the request. A set with any failed row cannot export: `export-grade` returns `GRADE_VALIDATION_FAILED`.

Batch generation does not create individual committed revisions or move HEAD. It can use an intact committed base from the same project, even if that revision is no longer head. Successful export writes flat `size-<id>.pattern.json`, `size-<id>.pattern.svg` files and one `manifest.json` binding the batch, base, per-size artifact/validation references and hashes. An existing destination is accepted only if its complete bundle is identical.

## State preservation and recovery

Continue supported schema-1 projects with their original state file. An export manifest cannot replace revision/candidate history or operation receipts. Existing settings without the optional height key retain their legacy interpretation and IDs. The historical alpha.3 [public task](examples/public-task.json) retains its original package version and single-pattern scenario.

Receipts record past outcomes, not current state. Use `inspect` for head, `inspect --candidate` for a candidate, and `inspect --grade` for a batch. A stale individual-edit base requires a new candidate from current head; mismatched artifacts/validation cannot authorize commit. On `ARTIFACT_STALE` for an open candidate, regenerate and validate with fresh operation IDs. Committed revision corruption returns `INVALID_STATE`; restore a trusted backup rather than changing hashes. Grade failure preserves the base revision and any earlier successful batch.

An I/O failure before receipt persistence may leave no receipt, and an unsuccessful first initialization can leave no state. Inspect files before inferring whether work took effect. A killed writer can leave `<state.json>.lock`; clear it only after confirming its owner is inactive. No automatic abandoned-lock recovery is provided. State and exports may contain measurements; the bundled examples are synthetic.

## Acceptance scope and platform direction

Synthetic acceptance checks cover legacy settings/ID preservation, explicit 40/50 mm and automatic height, dependent geometry, three supplied sizes with waist 760/780/800 mm, per-size failures, signed adjacent deltas, reference/hash binding, replay and unchanged HEAD. Run the included tests for the actual checked cases. Earlier alpha.1-alpha.3 archive and handoff results are recorded in [release-notes.md](release-notes.md). Physical sewing, fit, production grading and broader population coverage remain unverified.

The platform direction includes Measurements, Pattern, Piece, Seam, Notch, Allowance and GradingRule objects with material constraints and layout/export adapters. This alpha implements two generated Sandy pieces, limited parameter edits, supplied-table batch generation and local state. It does not infer grading rules, fit raw CAD/PDF/SVG files, import/export `.val`, simulate cloth, provide general notch pairing, or optimize cutting layouts. CLI availability is not evidence of external-agent discovery, selection or adoption; the earlier bounded discovery trial does not establish those rates.

Original code and synthetic examples use [Apache-2.0](LICENSE). Dependencies retain the licenses in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). No restricted pattern corpus or personal measurement dataset is bundled.
