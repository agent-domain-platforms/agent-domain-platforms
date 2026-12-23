# Agent Domain Platform · Weaving

[weaving-wif](https://github.com/agent-domain-platforms/weaving-wif) is the source repository for the Python package `agent-domain-weaving`. Use `adp-weaving` to edit supported four- or eight-shaft WIF drafts, check floats across repeat boundaries, and verify that an export contains only approved threading or treadling edits.

Version `0.1.0a6` ships in GitHub pre-release `v0.1.0-alpha.10`. [GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_weaving-0.1.0a6-py3-none-any.whl) · [Source archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_weaving-0.1.0a6.tar.gz) · [Manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

After [installing the pinned wheel](#install-and-build), run `adp-weaving --version` from that virtual environment. Stop unless the JSON has `ok: true`, `result.name: "agent-domain-weaving"`, and `result.version: "0.1.0a6"`.

**First result with the [synthetic four-shaft WIF](examples/repeat-boundary.wif)**

- Reassign warp end 3 to shaft 1. Check both faces with both axes repeated and a float limit of 3 crossings.
- Treadle 1 at pick 2 fails with an unbounded face float on warp end 4. The last committed revision stays in place.
- Treadle 4 at pick 2 passes the same check with a longest float of 3 crossings.
- The CLI reads a local WIF and stores revisions, candidates, verification results, and operation receipts in local SQLite.
- The CLI exports a new WIF with only the two requested numbers changed. The source stays byte-identical.
- The check covers the digital draft. Physical weaving remains unverified, and loom control is outside the tool's scope.

A local, composable weaving platform for external agents. An agent chooses which operations to run, passes the returned draft, revision and artifact IDs to later operations, and can resume after a rejected candidate.

The platform design connects draft input and generation, editing and conversion, derived drawdown and float analysis, loom and production checks, and export with provenance. A Draft groups threading, tie-up, treadling, yarn and color information with a loom profile. Derived artifacts belong to a particular revision and policy. Individual operations can share this state across workflows.

Four- and eight-shaft WIF drafts share the same revision, candidate, drawdown, verification, and export commands. Experimental `search` ranks caller-specified treadling alternatives. The older `0.1.0a3` supports only the four-shaft profile and has no `search` command. [Older capability card](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/weaving/src/agent_domain_weaving/capability.json) · [Release notes](release-notes.md)

## Supported profile

- WIF 1.1 encoded as ASCII or UTF-8, with an optional UTF-8 BOM. The profiles accept exactly 4 or 8 shafts, 1–8 treadles, up to 400 ends and 400 picks, and files up to 1 MiB. `inspect` reports the profile selected from the shaft count. The header requires `Version`, `Date`, `Developers` and `Source Program`.
- Explicit rising or sinking shed, consistent `CONTENTS`, dense threading, tie-up and treadling, one shaft per end and one treadle per pick. The palette uses RGB in range `0,255`. Spaces and tabs may surround the range values and comma. Digits within each value must stay together. A missing obsolete `Form` is accepted.
- Each axis can omit its `Color` default when the corresponding `[WARP COLORS]` or `[WEFT COLORS]` list assigns a valid palette index to every end or pick. A supplied default is validated even with a complete list and fills any unlisted items. An incomplete list without a default returns `MISSING_FIELD`.
- Edits replace numeric tokens on existing `THREADING` or `TREADLING` entries. Other bytes, including original line endings, whitespace, comments and accepted opaque metadata, are preserved. A no-op preserves all bytes. Opaque metadata has no manufacturing interpretation in this profile.
- Liftplan, dual encoding, translations, sparse or zero loom assignments, multiple shafts or treadles per assignment, other shaft counts, contradictory declarations, duplicate or non-canonical structural keys, and unsupported encoding or colors produce explicit errors.

In source builds with the expanded assignment diagnostic, `UNSUPPORTED_SPARSE_OR_EXTRA` includes the affected `section`, `expected_index_count`, sorted one-based `missing_indices`, and `unexpected_key_count`. The count covers keys outside the required range of 1 through `expected_index_count`. Use these details to locate the entries in the source WIF. The error leaves the file unchanged. A tie-up can connect one treadle to several shafts. The editor returns `UNSUPPORTED_MULTI_ASSIGNMENT` with the one-based pick in `error.details.index` when a pick uses several treadles. The source build offers a separate [direct-tie preview](#preview-a-four-shaft-direct-tie-up) for a limited subset of those drafts.

The float report covers both faces and finite or repeated boundaries. The caller sets the policy. End, shaft, pick and treadle numbers in edits start at 1. Float record coordinates start at 0, and `unbound: true` marks a run that repeats without a break. Physical weaving, material performance, commercial editor compatibility and loom control remain unverified. An earlier test found that Weave Generator opened two preserved WIF outputs and dropped production metadata when it saved them. Export through this package preserves those bytes on the supported profile.

## Install and build

From `packages/weaving`, use CPython 3.10 or newer in a local virtual environment. The installed CLI uses the standard library only and runs offline. The examples use PowerShell 7.3 or newer. On POSIX, use `.venv/bin/python` and `.venv/bin/adp-weaving`.

For Alpha 10, match the wheel filename and package version to the release manifest. Compare the downloaded wheel's SHA-256 with the manifest and `SHA256SUMS`, and stop if any value differs. For another tag, use that tag's assets and expected package version together.

```powershell
Get-FileHash -Algorithm SHA256 .\agent_domain_weaving-0.1.0a6-py3-none-any.whl
```

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --no-index --no-deps .\agent_domain_weaving-0.1.0a6-py3-none-any.whl
.\.venv\Scripts\adp-weaving --version
```

For a source checkout, install from `packages/weaving`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\adp-weaving --version
```

Build `dist/agent_domain_weaving-0.1.0a6.tar.gz` and the wheel locally. Install the wheel into a fresh environment and check that `capabilities` reports `result.version` as `0.1.0a6`.

```powershell
.\.venv\Scripts\python -m pip install build
.\.venv\Scripts\python -m build
python -m venv .release-validation/wheel
.\.release-validation\wheel\Scripts\python -m pip install --no-index --no-deps .\dist\agent_domain_weaving-0.1.0a6-py3-none-any.whl
.\.release-validation\wheel\Scripts\adp-weaving capabilities
```

## JSON command contract

Read the [capability card](src/agent_domain_weaving/capability.json) or run `adp-weaving capabilities`. The CLI returns `{ "ok": true, "result": ... }` on a completed call and `{ "ok": false, "error": ... }` on a command error. A validation call can complete with `result.data.passed: false` and a recorded violation artifact.

The Alpha 10 capability card labels `compare-edits`, `search --protect` and the `inspect --input` rejection digest as `development checkout only`. That label is outdated for this wheel.

| Command | References and effects |
| --- | --- |
| `inspect` | Check a WIF path without a workspace, read a stored revision or candidate by `--ref`, or resolve the current head by `--draft`. |
| `preview-direct-tie` (source build) | Read a four-shaft direct-tie WIF and report the combined lifts, drawdown and boundary floats. Optionally compare against expected lifts. |
| `compare-edits` | Compare an original WIF and an export against the required final values of approved edits. Read `result.matches` for the verdict. |
| `import` | Store a supported source WIF as a committed revision. Optionally pin the source SHA-256. |
| `rethread` | Create a candidate with `--ref REF --end N --shaft N`. The end must already exist and the shaft must be in the draft. |
| `patch` | Create a candidate with `--ref REF --edits JSON`. The JSON object maps 1-based picks to treadles. |
| `search` (experimental) | Rank allowed treadling alternatives with `--ref REF --choices JSON --max-float N`. The JSON maps up to three 1-based picks to arrays of up to four unique treadles each. |
| `derive` · `artifact` | Store a drawdown for a revision or candidate, then read the artifact by ID. |
| `verify` | Check a revision or candidate under a float policy and store evidence tied to the input bytes. An optional drawdown artifact must refer to the same input revision. |
| `commit` | Make a candidate current with `--evidence ARTIFACT_ID`. The evidence must come from a passing `verify --max-float N` for that exact candidate. A stale or invalid commit preserves the current head. |
| `export` | Write a committed revision as WIF, or an artifact as JSON, to a new path. |
| `status` | Query the recorded outcome by operation ID. |

State lives in a local SQLite workspace selected by `--state`. Operations that store or export data require an `--operation-id`. Repeating the same arguments returns the recorded result or attempts to resume a pending export. Reusing an ID for a different request produces a conflict. Operation IDs have workspace scope. If source bytes may change, pass the inspected hash to `import --sha256`.

`inspect --input` returns `error.details.input_sha256` when it reads the whole file within the 1 MiB limit and WIF validation rejects it. The digest covers the bytes just read, including an empty file. File read and size-limit errors omit this field. Keep the relative path alongside the digest when handing off results for files with the same name.

`rethread` and `patch` accept the current head revision or any candidate based on that head. Each returns a candidate `ref` that the next command can use. The result and its operation receipt identify the exact predecessor as `input_ref` and the committed base as `parent_revision`. Candidate creation leaves the head unchanged. In a result, `changes` lists the edited tokens as `{section, index, before, after}` and `changed_cells` describes drawdown differences from that command's input. Alpha 1 workspaces open with the same references. Replayed Alpha 1 receipts keep their original fields, which omit `input_ref` and `changes`.

| Result or error | Recovery |
| --- | --- |
| `INVALID_END` or `INVALID_SHAFT` | Inspect the draft dimensions and use an existing end and shaft. |
| `data.passed: false` or `VALIDATION_FAILED` | Inspect `data.violations` on the verification result, then branch from an earlier candidate or the current head. Use a fresh operation ID for the amended request. |
| `ARTIFACT_MISMATCH` or `EVIDENCE_MISMATCH` | Derive and verify against the exact candidate `ref` and digest. Earlier reports remain readable for their own snapshots. |
| `STALE_REVISION` | Inspect the current head by draft ID, review the requested edits, and build a new candidate from that head. |
| `OPERATION_ID_CONFLICT` | Query the original operation with `status` and use a separate ID for the changed request. |

Use a local filesystem that supports hard links and an existing parent directory for output. Original source files and existing output files remain intact. An interrupted export can be retried with its original arguments. A damaged staging file requires a fresh operation ID. Concurrent external changes and power-loss durability remain unverified. In a drawdown or verification artifact, `sha256` identifies the input snapshot. In an export receipt, it identifies the exported bytes.

`search` checks up to 64 combinations on both faces. By default both boundaries are finite. `--periodic-ends` joins the first and last warp ends, and `--periodic-picks` joins the first and last picks. Passing results rank by fewest changed picks, then fewest changed drawdown cells relative to `input_ref`. Ties use numeric treadle order by increasing pick. Float rejections report their first violation with zero-based coordinates. An empty `passing` list means no allowed assignment passed. The search records a receipt and leaves the draft unchanged. An agent can apply a passing `edits` object to the exact `input_ref` with `patch`, then obtain candidate-bound evidence with `verify` and commit. If the head has advanced, start again from the current head.

`search --protect JSON` takes distinct one-based `[pick, warp end]` pairs from the drawdown at `--ref`. A candidate that changes a protected crossing is excluded before float checks with `reason: protected_crossing_changed` and the changed `crossings`. Each record gives `pick`, `end`, `before`, and `after`. A value of 1 means warp on top. The response includes `protected_crossings` and `protected_index_base: 1` when protection is supplied. Omitting protection or passing `[]` uses the existing ranks, response and operation receipt. Duplicate or out-of-range coordinates return a command error.

In `capabilities`, `commands.search.optional` lists the available flags. `commands.search.rejected_fields` describes the float rejection entry. `commands.search.rejected_variants` describes both rejection forms with a matching JSON Pointer relative to each `result.rejected` entry.

## Workflows

Start a fresh local workspace. The bundled WIF is synthetic and small enough to check by hand.

```powershell
$adp = (Resolve-Path .\.venv\Scripts\adp-weaving.exe).Path
$demo = Join-Path $PWD ('runtime-state/demo-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $demo | Out-Null
function Invoke-Weave {
    $response = & $adp --state "$demo/state" @args | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $response.ok -ne $true) {
        throw ($response.error | ConvertTo-Json -Compress)
    }
    $response.result
}
$source = 'examples/repeat-boundary.wif'
$sourceInfo = Invoke-Weave inspect --input $source
$origin = Invoke-Weave import --operation-id import-demo --input $source --sha256 $sourceInfo.sha256
```

**Combine a shaft reassignment with a treadling edit.** Reassigning end 2 to shaft 3 exceeds the repeated float limit in this draft. Preserve that candidate and pass its reference into a treadling edit that changes pick 3 to treadle 2. Verify the combined candidate before committing and exporting it.

```powershell
$threaded = Invoke-Weave rethread --operation-id reassign-demo --ref $origin.ref --end 2 --shaft 3
$failed = Invoke-Weave verify --operation-id check-reassign --ref $threaded.ref --periodic-ends --periodic-picks --max-float 2
if ($failed.data.passed) { throw 'Expected the shaft reassignment alone to fail the float limit' }
$failed.data.violations

$good = Invoke-Weave patch --operation-id patch-good --ref $threaded.ref --edits '{"3":2}'
$editedDrawdown = Invoke-Weave derive --operation-id derive-good --ref $good.ref
$proof = Invoke-Weave verify --operation-id check-good --ref $good.ref --drawdown $editedDrawdown.artifact_id --periodic-ends --periodic-picks --max-float 2
if (-not $proof.data.passed) { throw 'The combined candidate failed' }
$saved = Invoke-Weave commit --operation-id commit-good --ref $good.ref --evidence $proof.artifact_id
Invoke-Weave export --operation-id export-good --ref $saved.ref --out "$demo/edited.wif"
Invoke-Weave status --operation-id export-good
```

**Audit the original under two policies.** The same workspace still has the original revision. Derive once, reacquire the drawdown by artifact ID, and reuse it for both policies. The original draft passes a limit of 2 with finite boundaries and fails it when both axes repeat. Export the audit without editing the draft.

```powershell
$drawdown = Invoke-Weave derive --operation-id derive-original --ref $origin.ref
$matrix = Invoke-Weave artifact --artifact $drawdown.artifact_id
$finite = Invoke-Weave verify --operation-id audit-finite --ref $origin.ref --drawdown $matrix.artifact_id --max-float 2
$repeat = Invoke-Weave verify --operation-id audit-repeat --ref $origin.ref --drawdown $matrix.artifact_id --periodic-ends --periodic-picks --max-float 2
$finite.data.passed
$repeat.data.passed
Invoke-Weave export --operation-id export-audit --artifact $repeat.artifact_id --out "$demo/repeat-audit.json"
```

### Search for a treadling alternative

Run the common setup above first. This example starts a separate workspace and uses the same input file. Treadle 1 at pick 2 leaves warp end 4 unbounded. Treadle 4 passes at three crossings. The next section audits the export against a separately recorded synthetic approval.

```powershell
$demo = Join-Path $PWD ('runtime-state/search-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $demo | Out-Null
$version = Invoke-Weave --version
if ($version.name -cne 'agent-domain-weaving' -or $version.version -cne '0.1.0a6') {
    throw 'Use the verified Alpha 10 wheel or the matching source build'
}
$trustedOriginalSha = 'b7796096347941d3cee3a822dafa930781034577dd68012d9cb34f8b49764d7e'
$approvedEdits = '[{"section":"THREADING","index":3,"value":1},{"section":"TREADLING","index":2,"value":4}]'
$sourceInfo = Invoke-Weave inspect --input $source
if ($sourceInfo.profile -cne 'preserving-4shaft-v0.1' -or $sourceInfo.sha256 -cne $trustedOriginalSha) {
    throw 'Stop. The source differs from the approved four-shaft fixture'
}
$originSearch = Invoke-Weave import --operation-id import-search --input $source --sha256 $trustedOriginalSha
$base = Invoke-Weave rethread --operation-id thread-search --ref $originSearch.ref --end 3 --shaft 1
$plan = Invoke-Weave search --operation-id search-pick --ref $base.ref --choices '{"2":[1,4]}' --max-float 3 --periodic-ends --periodic-picks
if ($plan.passing.Count -eq 0) { throw 'No passing treadling choice' }
$plan.rejected
$edits = $plan.passing[0].edits | ConvertTo-Json -Compress
$chosen = Invoke-Weave patch --operation-id apply-choice --ref $plan.input_ref --edits $edits
$checked = Invoke-Weave verify --operation-id verify-choice --ref $chosen.ref --max-float 3 --periodic-ends --periodic-picks
if (-not $checked.data.passed) { throw 'Selected candidate failed verification' }
$saved = Invoke-Weave commit --operation-id commit-choice --ref $chosen.ref --evidence $checked.artifact_id
$selectedWif = "$demo/selected.wif"
$exportReceipt = Invoke-Weave export --operation-id export-choice --ref $saved.ref --out $selectedWif
```

To try crossing protection, run the following command after creating `$base` in this workflow and before committing. Both allowed treadles would change the protected crossings, so `passing` is empty and `rejected` lists the affected coordinates. Using `[[2,4]]` lets treadle 4 pass. Apply and verify its edits on the same `input_ref`.

```powershell
Invoke-Weave search --operation-id protect-pick --ref $base.ref --choices '{"2":[1,4]}' --max-float 3 --periodic-ends --periodic-picks --protect '[[2,1],[2,2],[2,3]]'
```

### Preserve an eight-shaft WIF

With the same common setup, use the [synthetic eight-shaft twill](examples/eight-shaft-twill.wif). The combined edit changes warp end 8 to shaft 7 and pick 2 to treadle 3. It passes a repeated limit of five crossings. The resulting WIF changes only those two numeric tokens.

```powershell
$demo = Join-Path $PWD ('runtime-state/eight-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $demo | Out-Null
$eight = 'examples/eight-shaft-twill.wif'
$info = Invoke-Weave inspect --input $eight
$origin = Invoke-Weave import --operation-id import-eight --input $eight --sha256 $info.sha256
$threaded = Invoke-Weave rethread --operation-id thread-eight --ref $origin.ref --end 8 --shaft 7
$candidate = Invoke-Weave patch --operation-id pick-eight --ref $threaded.ref --edits '{"2":3}'
$drawdown = Invoke-Weave derive --operation-id draw-eight --ref $candidate.ref
$proof = Invoke-Weave verify --operation-id check-eight --ref $candidate.ref --drawdown $drawdown.artifact_id --max-float 5 --periodic-ends --periodic-picks
if (-not $proof.data.passed) { throw 'Eight-shaft candidate failed verification' }
$saved = Invoke-Weave commit --operation-id commit-eight --ref $candidate.ref --evidence $proof.artifact_id
Invoke-Weave export --operation-id export-eight --ref $saved.ref --out "$demo/edited-eight.wif"
```

### Compare an export with approved edits

Continue in the same PowerShell session after [Search for a treadling alternative](#search-for-a-treadling-alternative). The synthetic approval records the exact original SHA-256 and the two required final assignments before editing. The native export supplies `$exportReceipt.sha256`. For your own draft, retain the original digest and approval together before editing and keep the export receipt. If you only have the export operation ID, call `status --operation-id ID` in that workspace. When `result.state` is `succeeded`, recover the digest from `result.receipt.result.sha256`. If the original approval or successful export record is missing, leave approval pending.

```powershell
if ($trustedOriginalSha -cnotmatch '^[0-9a-f]{64}$' -or
    $exportReceipt.sha256 -cnotmatch '^[0-9a-f]{64}$' -or
    [string]::IsNullOrWhiteSpace($approvedEdits)) {
    throw 'Approval pending. Obtain the original digest, approved edits and native export digest'
}
$comparison = Invoke-Weave compare-edits --original $source --exported $selectedWif --allowed-edits $approvedEdits
if ($comparison.original_sha256 -cne $trustedOriginalSha) {
    throw 'Approval pending. The original does not match the approved digest'
}
if ($comparison.matches -ne $true) {
    throw ('Approval pending. First byte mismatch ' + ($comparison.first_mismatch | ConvertTo-Json -Compress))
}
if ($comparison.exported_sha256 -cne $exportReceipt.sha256) {
    throw 'Approval pending. The file does not match the recorded export digest'
}
$comparison | Select-Object matches, original_sha256, exported_sha256
```

List each required final assignment once. Repeating an index within one section returns `DUPLICATE_EDIT`, including when the final values disagree. In `THREADING`, the one-based `index` is the warp end and `value` is its shaft. In `TREADLING`, they are the pick and treadle. `[]` requires byte identity. An assignment that already has the approved value retains its original numeric spelling.

The example returns `matches: true`. The original digest starts with `b7796096` and the export digest with `7a7b828d`. If you change the same title byte in both WIFs, the comparison can still report a match while both digests differ from the approval records. Leave approval pending and retry with the retained original and its recorded export. A completed CLI comparison returns `ok: true` even on a mismatch. `first_mismatch` uses a zero-based byte offset and a one-based line and byte column in the expected export. Invalid originals or rules and file I/O errors return `ok: false`.

`compare-edits` reads both files without opening the workspace or changing either input. Both files are limited to 1 MiB. Use `verify` separately to check floats. If a third-party editor has re-saved the WIF, retain that file for separate review. A matching drawdown after re-save can coexist with changed comments, production metadata or line endings. Use the retained native export for the byte-preservation check.

### Preview a four-shaft direct tie-up

In a source build, read the [synthetic direct-tie WIF](examples/direct-tie-preview.wif). The tie-up maps treadles 1–4 to shafts 3, 1, 4 and 2. Pressing treadles 4 and 2 together on pick 1 lifts shafts 1 and 2. Supply the independently traced shaft lists in pick order.

```powershell
adp-weaving preview-direct-tie --input examples/direct-tie-preview.wif --expected-lifts '[[1,2],[3],[3,4],[1,2]]' --max-float 3 --periodic-ends --periodic-picks
```

The comparison returns `result.liftplan_comparison.matches: true`. With both boundaries repeated, `result.float_audit.passed` is false because the face float on pick 2 spans four warp ends. With neither repeat flag, the longest float spans three crossings and the same limit passes. Compare these verdicts separately. A completed preview has `ok: true` even when the reference differs or the float limit fails. Without a limit, `result.float_audit.passed` is null. Without expected lifts, `result.liftplan_comparison` is null.

Pick and shaft numbers start at 1. Drawdown rows follow pick order and columns follow warp-end order. A cell of 1 puts warp on the face. Float `thread` and `start` coordinates start at 0. `--periodic-ends` repeats the ends across each pick and `--periodic-picks` repeats the picks along each warp end. `boundary_runs` includes runs that wrap or stay unbroken across repeats. An unbroken run exceeds any finite limit.

This preview requires explicit rising shed and exactly four shafts and four treadles, with a unique single shaft tied to each treadle. The WIF must also meet the existing header, color, size and dense assignment rules. Sinking shed, liftplan input, and other tie-ups are outside this profile. The command reads the input once, returns its digest and opens no workspace. It produces no editable reference, commit evidence, or WIF export. Physical loom behavior and fabric performance remain unverified.

## Verify the package

```powershell
.\.venv\Scripts\python -B -m unittest discover -s tests -v
```

The CLI tests compare output bytes and small hand-checkable drawdowns and floats, and cover failed candidates, proof binding and operation replay. A separate [consumer task](examples/shaft-reassignment-task.md) gives an agent the input, constraints and expected deliverables. The sample and tests contain synthetic material. See [third-party notices](THIRD_PARTY_NOTICES.md) for prior art and material provenance.

The historical [Alpha 1 to Alpha 2 upgrade check](tests/check_upgrade.py) takes the two installed console paths, the Alpha 1 interpreter and a scratch directory. Run `python tests/check_upgrade.py --help` for the arguments. It exercises old receipts and evidence and resumes an export interrupted under Alpha 1.
