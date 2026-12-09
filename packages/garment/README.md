# agent-domain-garment

`0.1.0-alpha.1` provides a local JSON CLI for editing a restricted FreeSewing Sandy profile. An external agent can inspect revisions, propose a waist or seam-allowance change, regenerate geometry, examine validation, and commit/export the result. Candidate edits preserve the committed head until matching validation passes. Regeneration currently performs a full draft.

Node.js **22+** is required; Python, an AI provider, and a hosted service are not required. Eight direct FreeSewing dependencies are pinned to **4.10.2**. The public interface is the CLI; SDK and MCP adapters are future work. Read [capability.json](capability.json) for the machine-readable contract.

## Platform direction vs alpha

The platform direction is a reusable domain model for Measurements, Pattern, Piece, Seam, Notch, Allowance and GradingRule, with material constraints, layout and export adapters. Agents would orchestrate observation, scoped edits, regeneration, validation feedback, retry/recovery and commit through stable references. Those generalized domain objects and adapters are later work. This alpha implements one measurement schema, two generated piece IDs (`sandy.skirt`, `sandy.waistband`), profile-specific geometry checks, and the local revision lifecycle below; it does not provide a general seam graph, grading engine, material model or layout optimizer.

## Install and check

From this package directory in a source checkout:

```sh
pnpm install --frozen-lockfile
pnpm test
node ./bin/adp-garment.mjs capability
pnpm pack
```

`npm install`, `node --test test/*.test.mjs`, and `npm pack` are alternatives. Use the checked-in pnpm lockfile when reproducing the dependency resolution. No registry publication is implied. In a consumer project, install the locally built tarball with `pnpm add /path/to/agent-domain-garment-0.1.0-alpha.1.tgz`, then run `pnpm exec adp-garment`.

## Supported input

[examples/sandy.json](examples/sandy.json) contains synthetic measurements, not a person's measurement record. Input requires exactly `profile`, `unit`, `measurements`, `seam_allowance_mm`, and `waistband_overlap_ratio`; nested measurement keys are also exact.

| Field | Accepted values |
| --- | --- |
| `profile`, `unit` | `sandy-straight-v1`, `mm` |
| `measurements.waist` | 400-1600 mm |
| `measurements.hips` | 400-2000 mm |
| `measurements.waistToFloor` | 900-1200 mm |
| `measurements.waistToHips` | 100-400 mm |
| `seam_allowance_mm` | 0 or 10 |
| `waistband_overlap_ratio` | 0 or 0.03 |

The profile fixes a straight waistband at natural waist, no gathering, half-circle ratio, one panel, waistband-width ratio 0.04, length ratio 0.5, hem-width ratio 0.02, and expanded output. Only `waist` and `seam_allowance_mm` are editable after initialization. FreeSewing resolves and snaps dimensions; the example's waistband is 40 mm, not the unsnapped 41.2 mm. Accepted ranges are input bounds, not exhaustive evidence of fit or fabrication quality.

## CLI and state

Every state command takes `--state <state.json>`. `capability` and `version` do not. Responses are `{ "ok": true, "command": "...", "result": {...} }` or `{ "ok": false, "command": "...", "error": { "code": "...", "message": "...", "details": {...} } }`. Command failures exit nonzero; inspect validation's `passed` before committing.

| Command | Additional arguments |
| --- | --- |
| `init` | `--input <settings.json> --operation-id <id>`; new state only |
| `inspect` | Optional `--candidate <id>` or `--revision <id>`; default head |
| `edit` | `--base <revision-id> --field waist\|seam_allowance_mm --value <number> --operation-id <id>` |
| `regenerate` | `--candidate <id> --operation-id <id>` |
| `validate` | `--candidate <id> [--artifact <id>] --operation-id <id>` |
| `commit` | `--candidate <id> --validation <id> --operation-id <id>` |
| `export` | `[--revision <id>] --out <new-directory> --operation-id <id>` |
| `status` | `--operation-id <id>` |

The state links `revision_id`, `candidate_id`/`candidate_hash`, `artifact_id`, `validation_id`, and operation receipts. Repeating an operation ID with the same payload returns its saved receipt; a different payload gives `OPERATION_ID_CONFLICT`. `status` also exposes recorded failures. Corrected requests need new operation IDs. Concurrent access may return `STATE_BUSY`; stale bases or evidence cannot be committed. State and exports contain measurement data, so keep real-user files under your own access controls.

If stdout is lost after a receipt was saved, retrying the same operation ID and payload safely returns that receipt. An I/O failure before receipt persistence may leave no receipt; an unsuccessful first initialization before the state write leaves no state to reread. Inspect state and output files before inferring whether an operation took effect. A terminated writer can leave `<state.json>.lock`; clear it only after confirming its owner is no longer active. This alpha has no automatic abandoned-lock recovery.

## Workflow 1: edit, validate, commit, export

Run this PowerShell example from the package directory after installation. All IDs come from `.result`; use a new state/output path for a new run.

```powershell
function Invoke-Garment {
  $reply = & node ./bin/adp-garment.mjs @args | ConvertFrom-Json
  if ($LASTEXITCODE -ne 0 -or -not $reply.ok) { throw ($reply | ConvertTo-Json -Depth 12) }
  return $reply.result
}
$state = './sandy-state.json'
$baseline = Invoke-Garment init --state $state --input ./examples/sandy.json --operation-id init-1
$edit = Invoke-Garment edit --state $state --base $baseline.revision_id --field waist --value 780 --operation-id waist-1
$draft = Invoke-Garment regenerate --state $state --candidate $edit.candidate_id --operation-id draft-1
$check = Invoke-Garment validate --state $state --candidate $edit.candidate_id --artifact $draft.artifact_id --operation-id check-1
if (-not $check.passed) { throw ($check | ConvertTo-Json -Depth 12) }
$committed = Invoke-Garment commit --state $state --candidate $edit.candidate_id --validation $check.validation_id --operation-id commit-1
Invoke-Garment export --state $state --revision $committed.revision_id --out ./out-waist-780 --operation-id export-1
```

Export produces `pattern.json`, `pattern.svg`, and `manifest.json`. It verifies the saved candidate/artifact/validation bindings and content hashes; geometry validation includes checks against the generated SVG. An existing output directory is accepted only for an identical saved bundle. These checks do not certify physical fit, sewing success, or printer calibration.

## Workflow 2: reject stale evidence, recover, retry

Continue from workflow 1. Reusing the old artifact for the new seam-allowance candidate must fail; the previous committed head remains intact.

```powershell
$saEdit = Invoke-Garment edit --state $state --base $committed.revision_id --field seam_allowance_mm --value 0 --operation-id sa-1
$stale = & node ./bin/adp-garment.mjs validate --state $state --candidate $saEdit.candidate_id --artifact $draft.artifact_id --operation-id stale-check-1 | ConvertFrom-Json
if ($stale.ok -or $stale.error.code -ne 'ARTIFACT_STALE') { throw 'Expected stale-artifact rejection' }
Invoke-Garment status --state $state --operation-id stale-check-1
Invoke-Garment inspect --state $state
$saDraft = Invoke-Garment regenerate --state $state --candidate $saEdit.candidate_id --operation-id sa-draft-1
$saCheck = Invoke-Garment validate --state $state --candidate $saEdit.candidate_id --operation-id sa-check-1
if (-not $saCheck.passed) { throw ($saCheck | ConvertTo-Json -Depth 12) }
$saCommit = Invoke-Garment commit --state $state --candidate $saEdit.candidate_id --validation $saCheck.validation_id --operation-id sa-commit-1
$retry = Invoke-Garment commit --state $state --candidate $saEdit.candidate_id --validation $saCheck.validation_id --operation-id sa-commit-1
if ($retry.revision_id -ne $saCommit.revision_id) { throw 'Retry changed the revision' }
Invoke-Garment export --state $state --revision $saCommit.revision_id --out ./out-no-sa --operation-id sa-export-1
```

For `VALIDATION_MISMATCH` or `VALIDATION_FAILED`, inspect the checks and obtain matching passing evidence. For `REVISION_CONFLICT`, inspect head and create a candidate from that revision. Do not edit the state file or silently substitute measurements to make a check pass.

## Evidence and boundaries

The reproducible synthetic examples cover waist 760 to 780 mm and seam allowance 10 to 0 mm. Run the included tests for workflow, geometry, stale evidence, failure preservation, and retry behavior. They establish software behavior for this profile; no physical sewing or fit validation is claimed.

The allowance regression distinguishes a valid bevel from a rectangle with the same bounds. At waist 400 mm, overlap 0, resolved band width 40 mm and allowance 10 mm, the valid cut outline has eight vertices: `(-210,-40), (-210,40), (-200,50), (200,50), (210,40), (210,-40), (200,-50), (-200,-50)`. Replacing that outline with the four corners of the same 420 by 100 mm bounding box must make the direct verifier's `waistband.sa_outline` check fail. This is a direct geometry regression; the separate CLI workflow checks allowance 10 to 0, stale artifact/validation rejection, and preservation of the last committed revision. It does not imply an observed CLI error for the bevel mutation.

Prior `.val` work was static inspection only. This package does not execute Valentina or import/export `.val`. Agent discovery, voluntary tool selection, and comparative agent performance are **unverified**. There is no arbitrary pattern/PDF/DXF import, general seam/notch inference, 3D simulation, stretch-fabric fitting, GUI, hosted service, or generalized plugin runtime.

Original package code and synthetic examples use [Apache-2.0](LICENSE). Dependencies retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Restricted research patterns, PDFs, images, and personal measurement datasets are not included.
