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

## Find RAW candidates from filenames

Use `match-filenames` before preparing a JPEG–RAW mapping. It scans only the
declared RAW directories, compares one or more UTF-8 selection CSVs, and
returns a read-only JSON report. No workspace or operation ID is required.

| CSV | Exact header | Values |
| --- | --- | --- |
| RAW scopes | `session_id,raw_dir` | Existing, non-overlapping folders relative to the source root. Folders are scanned recursively. Several disjoint folders may use the same session ID. |
| Selection lists | `session_id,filename` | A JPEG filename, RAW filename or extensionless stem. An empty session cell searches all declared scopes. |

Compare portable ASCII filenames case-insensitively. JPEG names and bare
stems search all supported RAW extensions. A RAW filename also requires its
extension to match. The report returns each list in input row order and uses
these outcomes:

- `matched` has one `match` with the session ID and root-relative RAW path.
- `ambiguous` lists multiple in-scope candidates. Exact spelling gives no preference.
- `missing` has no in-scope candidate. Other-session paths, if any, are listed separately.
- `conflict` flags paths that collide by case or multiple rows in one list claiming the same RAW.
- `invalid` identifies an unknown session or an unsupported extension.

Only `matched` rows have a non-null `match`. A report with unresolved rows
still exits 0. Invalid CSV structure, unsafe paths, missing scope directories
and overlapping scopes exit 2. The report ID is reproducible for unchanged
CSV bytes and enumerated RAW paths. The inventory digest covers names and
session IDs.

From `packages/photo`, generate a synthetic tree without a mapping CSV:

```powershell
$names = Join-Path ([IO.Path]::GetTempPath()) ("adp-photo-names-" + [guid]::NewGuid())
python examples/make_fixture.py $names --filenames-only
adp-photo match-filenames --root $names --scopes scopes.csv --selections initial-names.csv --selections latest-names.csv
```

The initial list has one match, one ambiguous name and two missing names
(one exists in a different session). The latest list has two matches, two
conflicting rows and one unsupported extension.

Use unique candidates to prepare a reviewed mapping with the actual proof
JPEG paths and stable asset IDs, then run the existing workflow below.
Filename agreement alone cannot verify photo identity, recover a renamed
image or identify a screenshot without a filename. The command only reads
directory entries and CSVs. RAW decoding, media hashing and file copying
are outside this command.

## Review a renamed JPEG list using the export log

From the source checkout in `packages/photo`, run this standalone Python
3.12+ example when a gallery renamed the proof JPEGs. Supply the original
export log with an explicit exported filename for each correspondence.
The example reads two regular local UTF-8 CSVs with exact headers:

| File | Header |
| --- | --- |
| Client list | `session_id,filename` |
| Export log | `session_id,filename,selection_id,asset_id,jpeg,raw` |

For example, `A,Portrait-07.jpg` can refer to the log row
`A,Portrait-07.jpg,proof7,asset42,A/proofs/DSC_0042.jpg,A/raw/DSC_0042.nef`.
Keep camera sessions separate. Match the exported JPEG basename including
its extension, ignoring ASCII case, within the exact session. Use the portable
identifiers and source-relative media paths described below.

```sh
python -I -S -B examples/review-renamed-exports.py --demo
python -I -S -B examples/review-renamed-exports.py --selections names.csv --ledger ledger.csv
```

The demo exits 1 with two unique rows, one ambiguous row and one without
evidence. Inspect `rows[].candidates`. Any ambiguous, absent or repeated asset
claim blocks the whole list (`review_mapping: null`, exit 1). Malformed or
contradictory evidence exits 2. On exit 0, review the proposed
`review_mapping` rows against the actual photos before using the mapping
header below. Use the log's selection IDs for the selection CSVs.

This read-only example checks log entries only. It never opens referenced
media or infers missing links from a similar name. It cannot establish file
existence, visual identity, metadata, or the accuracy of the supplied log.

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

## Check two rendered delivery copies from source

Run the standalone `examples/check-delivery-copies.py` example from this
source checkout with Python 3.12 or newer. It needs only the standard
library. The published `adp-photo v0.1.0a1` CLI verifies its RAW/XMP handoff
against a revision. This separate example checks two explicit local files
against a SHA-256 obtained independently from the approved render.

```sh
python -I -S -B examples/check-delivery-copies.py --approved-sha256 "$APPROVED_SHA256" --first first/delivery.jpg --second second/delivery.jpg
python -I -S -B examples/check-delivery-copies.py --demo
```

Provide two distinct regular files. Identical filenames in separate folders
are fine. The check reads both files and prints JSON with the labels `first`
and `second`. It exits 0 only when both match the approved digest, 1 on a
missing, unreadable, non-regular, or mismatched delivery, and 2 for malformed
arguments, an invalid digest, or two paths to the same file. Exit 2 also
signals a setup error in the synthetic demo.

The demo creates and cleans up two identical synthetic files with the wrong
bytes. Its expected exit is 1 with this result:

```json
{"copies":{"first":"hash_mismatch","second":"hash_mismatch"},"equal_to_each_other":true,"ok":false,"status":"both_same_wrong"}
```

Retry with the same approved digest and paths. The check leaves delivery
files in place and compares bytes. It cannot establish when a delivery
arrived, who approved the render, whether different bytes look identical,
or whether the two files are physically independent backups. Use settled
files. This example has no rendering, copying, folder watching, or Lightroom
integration.

## Development checks

From `packages/photo`, run the tests with Python 3.12 and the package on the
module path. For PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -B -m unittest discover -s tests -v
```
