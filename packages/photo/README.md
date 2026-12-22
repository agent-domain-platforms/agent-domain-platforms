# Photo selection and redelivery

`agent-domain-photo` is an offline Python 3.12+ tool for a studio comparing two
customer selection lists against its JPEG–RAW correspondence table. It tracks
which images stayed selected, which were added or withdrawn, and which need
review. The handoff contains only confirmed additions and their listed XMP
sidecars. Prior edits stay in the source tree.

## Install

From a checkout, run `python -m pip install ./packages/photo`. The package has
no runtime dependencies. Run `adp-photo capabilities` for the command and
profile description. Workflow commands return a JSON object on stdout and
use exit code 2 with `ok: false` on failure.

## Inputs

Supply four UTF-8 CSV files (an initial BOM is accepted), using the exact
comma-separated headers below. The files are relative to a local source root.

| CSV | Header |
| --- | --- |
| Before and after, one file each | `session_id,selection_id` |
| JPEG–RAW mapping | `session_id,selection_id,asset_id,jpeg,raw` |
| Optional links to XMP, header still required | `session_id,asset_id,xmp` |

Use a distinct session ID for each camera or other namespace in which
selection IDs can repeat. Assign the same asset ID and JPEG/RAW paths to old
and new aliases of the same image within that session. Source paths use
forward slashes and are relative to the source root. The profile supports
portable ASCII identifiers and path components. Sessions with additions in
the same handoff need IDs that differ beyond capitalization, because each
gets its own folder. The allowed JPEG suffixes
are `.jpg` and `.jpeg`. RAW suffixes are `.arw`, `.cr2`, `.cr3`, `.dng`,
`.nef`, `.raf` and `.rw2`. A mapped file that is missing is reported for
review. The tool treats file payloads as opaque bytes and does not validate
camera formats or interpret XMP fields.

A selection without unique explicit correspondence is reported under
`delta.unresolved`, with candidate asset IDs when available. Counts of
additions and withdrawals compare the identified selections, with changes
withheld when an ambiguous alias on the opposite list names the asset.
When an alias has no mapping, the report cannot establish how it relates to
otherwise identified changes. Review the pending rows before committing
any such partial handoff.

## Workflow 1 — Compare, approve and export

The example uses PowerShell and runs from `packages/photo` after installing.
The fixture creates a unique source tree with small synthetic JPEGs, mock RAW
payloads and XMP. Both cameras reuse file numbers. The latest selection
renames one alias, swaps two known photos and contains one ambiguous row.

```powershell
$run = Join-Path ([IO.Path]::GetTempPath()) ("adp-photo-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $run | Out-Null
$source = Join-Path $run source
$work = Join-Path $run work
python examples/make_fixture.py $source

$i = adp-photo --workspace $work import --root $source --before before.csv --after after.csv --mapping mapping.csv --xmp xmp.csv --operation-id import-1 | ConvertFrom-Json
$p = adp-photo --workspace $work propose --source $i.source --operation-id propose-1 | ConvertFrom-Json
$p.delta | ConvertTo-Json -Depth 10
$v = adp-photo --workspace $work validate --candidate $p.candidate --operation-id validate-1 | ConvertFrom-Json
$v
```

Expect one retained asset, two additions, two withdrawals and one unresolved
selection. After reviewing the delta, explicitly accept omission of pending
items for this example.

```powershell
$c = adp-photo --workspace $work commit --candidate $p.candidate --validation $v.validation --accept-unresolved --operation-id commit-1 | ConvertFrom-Json
$e = adp-photo --workspace $work export --revision $c.revision --operation-id export-1 | ConvertFrom-Json
$e
```

The folder contains a manifest and four media files under
`media/<session_id>/<asset_id>/`, one RAW and one XMP for each addition. The
XMP copy uses the RAW stem so they stay paired. The JPEG serves as
correspondence evidence. The manifest links copied files and their byte
digests to the revision and includes the reviewed delta.

## Workflow 2 — Resume a handoff and verify receipt

Use the same operation ID and arguments to resume an interrupted export.
`status` retrieves a completed operation's receipt; an absent receipt is
JSON `null`. The export command checks any completed handoff again before
returning its receipt. The standalone verify command checks the file set,
manifest bytes and media bytes against the local committed revision. Use
`--folder <copy>` to check a received copy in a different location.

```powershell
adp-photo --workspace $work status --operation-id export-1
adp-photo --workspace $work export --revision $c.revision --operation-id export-1
adp-photo --workspace $work verify --revision $c.revision --folder $e.folder
```

A new source revision or changed input invalidates older verification evidence
for committing and building a new delivery. Import the current tables under a
new operation ID, then propose and validate against that source. A new candidate
uses the latest committed head as its base. Reusing a successful operation ID
with different arguments returns an operation conflict. A preexisting delivery
whose contents differ from its revision is rejected and preserved for review.

Keep the workspace and source tree disjoint on a local filesystem. The tool
rejects relative traversal, links and reparse points. Keep source and workspace
paths under local operator control during execution; the CLI does not coordinate
edits by other programs or processes outside the workflow. SQLite serializes
CLI operations within a workspace. Interruption recovery covers process
failure and ordinary retries. Power-loss durability, external editor and
gallery interoperability, and customer photographs have not been verified.

## Development checks

From `packages/photo`, run the tests with Python 3.12 and the package on the
module path. For PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -B -m unittest discover -s tests -v
```
