# Agent Domain Platform · Weaving

A local, composable weaving platform for external agents. An agent chooses which operations to run, passes the returned draft, revision and artifact IDs to later operations, and can resume after a rejected candidate.

The platform design connects draft input and generation, editing and conversion, derived drawdown and float analysis, loom and production checks, and export with provenance. A Draft groups threading, tie-up, treadling, yarn and color information with a loom profile. Derived artifacts belong to a particular revision and policy. Individual operations can share this state across workflows.

**Alpha scope.** This release implements a vertical slice for WIF input, treadling candidates, drawdown and float checks, commit, and export. Generation, conversion, additional loom profiles and production rules are expansion areas. The public discovery, agent tool selection and reuse rates remain unmeasured.

## Supported profile

- WIF 1.1 encoded as ASCII or UTF-8, with an optional UTF-8 BOM. The supported profile uses 4 shafts, 1–8 treadles, up to 400 ends and 400 picks, and files up to 1 MiB.
- Explicit rising or sinking shed, consistent `CONTENTS`, dense threading, tie-up and treadling, one shaft per end and one treadle per pick. The palette uses RGB in range `0,255`. A missing obsolete `Form` is accepted. Per-end or per-pick colors can use the declared default.
- Edits replace numeric tokens on existing `TREADLING` entries. Other bytes, including original line endings, whitespace, comments and accepted opaque metadata, are preserved. A no-op preserves all bytes. Opaque metadata has no manufacturing interpretation in this profile.
- Liftplan, dual encoding, translations, sparse or zero loom assignments, multiple shafts or treadles per assignment, other shaft counts, contradictory declarations, duplicate or non-canonical structural keys, and unsupported encoding or colors produce explicit errors.

The float report covers both faces and finite or repeated boundaries. The caller sets the policy. Pick and treadle numbers in edits start at 1. Float record coordinates start at 0. Physical weaving, material performance, commercial editor compatibility and loom control remain unverified. An earlier test found that Weave Generator opened two preserved WIF outputs and dropped production metadata when it saved them. Export through this package preserves those bytes on the supported profile.

## Install and build

From `packages/weaving`, use CPython 3.10 or newer in a local virtual environment. The installed CLI uses the standard library only and runs offline. The examples use PowerShell 7.3 or newer. On POSIX, use `.venv/bin/python` and `.venv/bin/adp-weaving`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\adp-weaving --version
```

Build the source archive and wheel locally, then install the wheel into a fresh environment.

```powershell
.\.venv\Scripts\python -m pip install build
.\.venv\Scripts\python -m build
python -m venv .release-validation/wheel
.\.release-validation\wheel\Scripts\python -m pip install --no-deps .\dist\agent_domain_weaving-0.1.0a1-py3-none-any.whl
.\.release-validation\wheel\Scripts\adp-weaving capabilities
```

## JSON command contract

Read the [capability card](src/agent_domain_weaving/capability.json) or run `adp-weaving capabilities`. The CLI returns `{ "ok": true, "result": ... }` on a completed call and `{ "ok": false, "error": ... }` on a command error. A validation call can complete with `result.data.passed: false` and a recorded violation artifact.

| Command | References and effects |
| --- | --- |
| `inspect` | Check a WIF path without a workspace, read a stored revision or candidate by `--ref`, or resolve the current head by `--draft`. |
| `import` | Store a supported source WIF as a committed revision. Optionally pin the source SHA-256. |
| `patch` | Create a candidate from the current committed revision and a JSON mapping of 1-based picks to treadles. |
| `derive` · `artifact` | Store a drawdown for a revision or candidate, then read the artifact by ID. |
| `verify` | Check a revision or candidate under a float policy and store evidence tied to the input bytes. An optional drawdown artifact must refer to the same input revision. |
| `commit` | Make a candidate current using passing evidence for that exact candidate and an explicit `--max-float` policy. A stale or invalid commit preserves the current head. |
| `export` | Write a committed revision as WIF, or an artifact as JSON, to a new path. |
| `status` | Query the recorded outcome by operation ID. |

State lives in a local SQLite workspace selected by `--state`. Operations that store or export data require an `--operation-id`. Repeating the same arguments returns the recorded result or attempts to resume a pending export. Reusing an ID for a different request produces a conflict. Operation IDs have workspace scope. If source bytes may change, pass the inspected hash to `import --sha256`.

Use a local filesystem that supports hard links and an existing parent directory for output. Original source files and existing output files remain intact. An interrupted export can be retried with its original arguments. A damaged staging file requires a fresh operation ID. Concurrent external changes and power-loss durability remain unverified. In a drawdown or verification artifact, `sha256` identifies the input snapshot. In an export receipt, it identifies the exported bytes.

## Two workflows

Start a fresh local workspace. The bundled WIF is synthetic and small enough to check by hand.

```powershell
$adp = (Resolve-Path .\.venv\Scripts\adp-weaving.exe).Path
$demo = Join-Path $PWD ('runtime-state/demo-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $demo | Out-Null
function Invoke-Weave {
    $response = & $adp --state "$demo/state" @args | ConvertFrom-Json
    if (-not $response.ok) { throw ($response.error | ConvertTo-Json -Compress) }
    $response.result
}
$source = 'examples/repeat-boundary.wif'
Invoke-Weave inspect --input $source
$origin = Invoke-Weave import --operation-id import-demo --input $source
```

**Recover from a failed edit.** A candidate changes pick 2 to treadle 1. Its repeated drawdown exceeds the float policy. The agent then chooses a different pick and builds the alternate candidate from the original revision.

```powershell
$bad = Invoke-Weave patch --operation-id patch-bad --ref $origin.ref --edits '{"2":1}'
$failed = Invoke-Weave verify --operation-id check-bad --ref $bad.ref --periodic-ends --periodic-picks --max-float 2
if ($failed.data.passed) { throw 'Expected the first candidate to fail' }
$failed.data.violations

$good = Invoke-Weave patch --operation-id patch-good --ref $origin.ref --edits '{"4":4}'
$proof = Invoke-Weave verify --operation-id check-good --ref $good.ref --periodic-ends --periodic-picks --max-float 2
if (-not $proof.data.passed) { throw 'The alternate candidate failed' }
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

## Verify the package

```powershell
.\.venv\Scripts\python -B -m unittest discover -s tests -v
```

The CLI tests compare output bytes and small hand-checkable drawdowns and floats, and cover failed candidates, proof binding and operation replay. The sample and tests contain synthetic material. See [third-party notices](THIRD_PARTY_NOTICES.md) for prior art and material provenance.
