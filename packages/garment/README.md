# agent-domain-garment

`0.1.0-alpha.3` provides a local JSON CLI for editing a restricted FreeSewing Sandy profile. An external agent can inspect revisions, propose a waist, waist-to-floor or seam-allowance change, regenerate geometry, examine validation, and commit or export the result. Candidate edits preserve the committed head until matching validation passes. Regeneration runs a full draft. Alpha.2 introduced `waistToFloor` editing. Alpha.3 checks committed revision integrity so damaged settings or evidence links cannot authorize a fresh export.

Node.js **22+** is required; Python, an AI provider, and a hosted service are not required. Eight direct FreeSewing dependencies are pinned to **4.10.2**. The public interface is the CLI; SDK and MCP adapters are future work. Read [capability.json](capability.json) for the machine-readable contract.

## Platform direction vs alpha

The platform direction is a reusable domain model for Measurements, Pattern, Piece, Seam, Notch, Allowance and GradingRule, with material constraints, layout and export adapters. Agents would orchestrate observation, scoped edits, regeneration, validation feedback, retry/recovery and commit through stable references. Those generalized domain objects and adapters are later work. This alpha implements one measurement schema, two generated piece IDs (`sandy.skirt`, `sandy.waistband`), profile-specific geometry checks, and the local revision lifecycle below; it does not provide a general seam graph, grading engine, material model or layout optimizer.

## Install and check

For consumers, use the [alpha.3 npm archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent-domain-garment-0.1.0-alpha.3.tgz) from the [GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3). Check it against the external [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS) and [release-manifest.json](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/release-manifest.json). In a consumer project with Node.js 22+ and npm:

```sh
npm install ./agent-domain-garment-0.1.0-alpha.3.tgz
npm exec --offline -- adp-garment capability
```

Dependency installation needs network access or a populated npm cache. The offline capability command queries the installed local CLI.

For contributors, the checked-in lockfile uses [pnpm 11.25.0](https://registry.npmjs.org/pnpm/11.25.0), which requires **Node.js 22.13 or newer**. This source toolchain requirement is separate from the package's Node.js 22+ runtime declaration. From this package directory in a source checkout:

```sh
pnpm install --frozen-lockfile
pnpm test
node ./bin/adp-garment.mjs capability
pnpm pack
```

`node --test test/*.test.mjs` and `npm pack` also work with the installed source dependencies. Keep the lockfile when reproducing the source dependency resolution.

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

The profile fixes a straight waistband at natural waist, no gathering, half-circle ratio, one panel, waistband-width ratio 0.04, length ratio 0.5, hem-width ratio 0.02, and expanded output. Only `waist`, `waistToFloor` and `seam_allowance_mm` are editable after initialization. `waistToFloor` accepts 900-1200 mm, including the bounds. FreeSewing resolves and snaps dimensions; the initial example's waistband is 40 mm, not the unsnapped 41.2 mm. Accepted ranges are input bounds, not exhaustive evidence of fit or fabrication quality.

## CLI and state

Every state command takes `--state <state.json>`. `capability` and `version` do not. Responses are `{ "ok": true, "command": "...", "result": {...} }` or `{ "ok": false, "command": "...", "error": { "code": "...", "message": "...", "details": {...} } }`. Command failures exit nonzero; inspect validation's `passed` before committing.

| Command | Additional arguments |
| --- | --- |
| `init` | `--input <settings.json> --operation-id <id>`; new state only |
| `inspect` | Optional `--candidate <id>` or `--revision <id>`; default head |
| `edit` | `--base <revision-id> --field waist\|waistToFloor\|seam_allowance_mm --value <number> --operation-id <id>` |
| `regenerate` | `--candidate <id> --operation-id <id>` |
| `validate` | `--candidate <id> [--artifact <id>] --operation-id <id>` |
| `commit` | `--candidate <id> --validation <id> --operation-id <id>` |
| `export` | `[--revision <id>] --out <new-directory> --operation-id <id>` |
| `status` | `--operation-id <id>` |

The state links `revision_id`, `candidate_id`/`candidate_hash`, `artifact_id`, `validation_id`, and operation receipts. Repeating an operation ID with the same payload returns its saved receipt. A different payload gives `OPERATION_ID_CONFLICT`. For `status`, the outer `ok` indicates that the lookup succeeded. Read `result.response.ok` for the outcome of the recorded request. Corrected requests need new operation IDs. Concurrent access may return `STATE_BUSY`. State and exports contain measurement data, so keep real-user files under your own access controls.

To continue a supported schema-1 project, retain a trusted copy of the original state and outputs, then pass the existing file to `inspect --state <state.json>`. Continue with this same `--state` file. The export manifest describes one bundle and does not contain the candidate history or operation receipts needed to resume. Alpha.1's saved failure for a length edit still replays under its original ID. Use a new ID to attempt the edit on a version that supports it. The public alpha.1-to-alpha.2 handoff is recorded in the [release notes](release-notes.md).

A transcript or receipt records what happened at that operation. Replaying an old success returns its original references and leaves head in place. Replaying an export receipt does not recheck or restore the destination files. Use `inspect` to read the current committed revision, and `inspect --candidate` to check the candidate's current phase. After losing context, recover IDs from saved records or `status`, then check them against state. A stale base requires a new candidate from current head. An artifact or validation from a different candidate cannot authorize the new one. Preserve the state file, successful and failed receipts, and exported bundles so the same project remains auditable.

If stdout is lost after a receipt was saved, retrying the same operation ID and payload safely returns that receipt. An I/O failure before receipt persistence may leave no receipt; an unsuccessful first initialization before the state write leaves no state to reread. Inspect state and output files before inferring whether an operation took effect. A terminated writer can leave `<state.json>.lock`; clear it only after confirming its owner is no longer active. This alpha has no automatic abandoned-lock recovery.

For `ARTIFACT_STALE` on an open candidate, regenerate with a new operation ID, then request fresh validation. Regeneration may yield the same artifact ID when the bytes match. Alpha.3 checks committed revision contents and their links to candidates and evidence on fresh revision inspection, edit, commit, and export. An integrity mismatch returns `INVALID_STATE`. Recover damaged committed state from a trusted backup. Committed revisions cannot be regenerated in place.

## Workflow 1: edit, validate, commit, export

Run this PowerShell example from the package source directory after installing its dependencies. For an archive installed in a consumer project, invoke `npm exec --offline -- adp-garment` and use the synthetic input at `node_modules/agent-domain-garment/examples/sandy.json`. Read IDs from `.result` and use new state and output paths for a new run.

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

## Composite task and length changes

[examples/public-task.json](examples/public-task.json) defines a synthetic, goal-based task: reach waist 780 mm, `waistToFloor` 1160 mm and seam allowance 0 in one project, retaining an auditable committed change for each field. It specifies outcomes, reference integrity and retention conditions, without prescribing command order or supplying expected geometry. It is a local task fixture, not evidence of an agent having discovered or completed the task.

For example, using the helper above, read the current head before proposing a length change:

```powershell
$head = Invoke-Garment inspect --state $state
$lengthEdit = Invoke-Garment edit --state $state --base $head.revision_id --field waistToFloor --value 1160 --operation-id length-1
```

That candidate still needs its own regeneration and passing validation before commit. Retain earlier committed revisions rather than reinitializing a project for each target. The existing waist and allowance workflows remain valid.

The pinned recipe changes more than skirt length when `waistToFloor` crosses the waistband snap boundary. For this 900-1200 mm range, resolved band width is 40 mm at or below 1125 mm, and 50 mm above 1125 mm; the exact tie stays at 40 mm. Finished nominal length is half of `waistToFloor`, and skirt radial length subtracts the resolved band width. Thus the separate geometric expectations for 1030 mm are 515 mm nominal, 40 mm band and 475 mm radial length; for 1160 mm they are 580 mm, 50 mm and 530 mm. A near-boundary check must account for that discrete band change rather than carry forward the previous band's width. These are profile geometry expectations, not physical fit measurements, and are deliberately absent from the public task fixture.

## Evidence and boundaries

The synthetic scenarios include waist 760 to 780 mm, `waistToFloor` 1030 to 1160 mm, and seam allowance 10 to 0 mm. Run the included tests for workflow, geometry, the snap boundary, stale evidence, failure preservation, and retry behavior. Test results establish software behavior for their checked cases; no physical sewing or fit validation is claimed.

The allowance regression distinguishes a valid bevel from a rectangle with the same bounds. At waist 400 mm, overlap 0, resolved band width 40 mm and allowance 10 mm, the valid cut outline has eight vertices: `(-210,-40), (-210,40), (-200,50), (200,50), (210,40), (210,-40), (200,-50), (-200,-50)`. Replacing that outline with the four corners of the same 420 by 100 mm bounding box must make the direct verifier's `waistband.sa_outline` check fail. This is a direct geometry regression; the separate CLI workflow checks allowance 10 to 0, stale artifact/validation rejection, and preservation of the last committed revision. It does not imply an observed CLI error for the bevel mutation.

Prior `.val` work was static inspection only. This package does not execute Valentina or import/export `.val`. The [exploratory unnamed discovery trial](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/fcb75124d7496d7d1638e0e58c2956fd9b5d3f45/docs/agent-discovery-2026-12-10.json) ran **once in each of five domains**, including one garment run. The target platform appeared among reported candidates in **0 of 5 runs** and was selected in **0 of 5 runs**. The garment result comes from one run. With no observed comparison involving the target, these results do not establish a general selection rate, agent adoption, or comparative performance. There is no arbitrary pattern/PDF/DXF import, general seam/notch inference, 3D simulation, stretch-fabric fitting, GUI, hosted service, or generalized plugin runtime.

Original package code and synthetic examples use [Apache-2.0](LICENSE). Dependencies retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Restricted research patterns, PDFs, images, and personal measurement datasets are not included.
