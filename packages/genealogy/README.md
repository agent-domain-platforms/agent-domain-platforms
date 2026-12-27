# GEDCOM media migration

`agent-domain-genealogy` is an offline tool for moving local media referenced
by a GEDCOM 7 family tree. Capture the original person, event and file associations
before a move. Compare them with the moved tree, approve a specific repair plan,
and reread the exported GEDCOM and its files from disk.

## Install

From this package directory, use Python 3.12 or newer.

```sh
python -m pip install .
adp-genealogy capabilities
```

## Compare referenced media with an offline archive

Run this source example with the Python environment that contains the
published `v0.1.0a1` package. It calls the installed `baseline` command on
one standalone GEDCOM 7 tree and uses the package's local inventory reader
for a separate archive. The published wheel supplies the CLI and inventory
reader. The example script is supplied by this source checkout.

```sh
python examples/audit_media_archive.py demo archive-demo
python examples/audit_media_archive.py compare --ged archive-demo/tree.ged --media-root archive-demo/source --archive-root archive-demo/archive
```

For a local audit, replace the three paths with the approved GEDCOM, its own
media base and a separate offline archive directory. Pass `--cli` if the
installed executable is outside PATH. `compare` writes JSON to stdout and
leaves both trees of files untouched.

Read `slots` for the GEDCOM attachment contexts, other slots sharing the source
path, and the archive paths with matching SHA-256. An exact basename with
different bytes is reported separately and never counts as a match. One
source file can have several GEDCOM attachments or several copies in the
archive. A slot without source bytes has no digest for comparison.

Exit 0 means every captured slot has one byte-matched copy and the scan
reported no exclusions or conflicting names. Exit 1 returns findings or an
inconclusive report, including missing copies, multiple copies, or missing
source digests. The synthetic comparison returns exit 1 by design. Exit 2
indicates a rejected input or unreadable inventory. Linked and excluded
entries are outside the scan coverage. Overlapping roots, linked roots and
ambiguous portable path aliases stop the comparison. Use stable, controlled
local folders during each run.

This workflow reports file evidence for review. It performs no media repair,
deletion, person matching, database reconciliation or cloud access.

## Inventory separate trees before a merge

For a request involving several GEDCOM files, capture one baseline per trusted
original. Run `adp-genealogy baseline --ged FILE --media-root FOLDER` with that
tree's own local media base and keep the JSON under a distinct source label.
Record IDs and relative filenames are scoped to each source. Matching labels
across files give no evidence of shared people or events.

From this source checkout, run the synthetic example with the installed CLI.
The example also uses the `baseline` command available in the published
`v0.1.0a1` wheel. Pass `--cli` to select an executable outside your PATH.

```sh
python examples/capture_premerge_baselines.py premerge-inputs
```

The script creates two independent sample trees and media folders under a new
directory. Its JSON keeps each baseline under its source label, with repeated
local IDs and filenames, distinct media hashes, and different attachment
contexts. Exit 0 means baseline capture succeeded for each source. Review
missing hashes before considering any media verified. On a command failure,
exit 1 reports incomplete capture, retains earlier results, and marks later
inputs as unattempted. The supplied trees and media are read-only during capture.

This workflow prepares independent media evidence. GEDCOM merging, duplicate
person identification, and validation of a merged tree are outside its scope.

## Compare remote references before import

A verified export can preserve a URL that changed before import. To detect
that change, use a trusted baseline captured by the custodian before the move.
Capture a second baseline from the received tree immediately before import.
Keep both documents private because they contain verbatim paths and queries.
Run this source example with the Python environment containing the package.
It reuses the `v0.1.0a1` parser and baseline validator.

```sh
adp-genealogy baseline --ged received/family.ged --media-root received > received.json
python examples/compare_remote_references.py trusted.json received.json received/family.ged
```

Use UTF-8 JSON redirection and trusted local inputs. The example checks both
baseline IDs, the non-media structure, slot keys and attachment contexts
against the received GEDCOM. It also checks the received document digest
and each received payload. A baseline ID alone cannot establish its provenance.

Read the exit code and JSON together. Each `slots` entry identifies a one-based
media slot and GEDCOM line number. Only positions, statuses and counts are
printed. The example reads local inputs without fetching media or editing files.

- **0** — `remote_text_matches`. All supported remote `FILE` and `TRAN`
  payloads match exactly. Local-only moves do not affect this result.
- **1** — Review `changed`, `remote_to_local`, `local_to_remote` or
  `unsupported_path` slots before continuing. `no_remote_slots` means
  there was no remote text to compare.
- **2** — Invalid arguments, unreadable evidence or incomparable inputs.
  Stop and check the snapshots before pairing any slots.

An exact text match says nothing about remote availability, remote bytes,
local file completeness or how another application handles the reference.
Use a separate local inventory check for missing media.

## Restore known links after a move

Run this from the package directory. The example generator creates a new directory
with fictional people, generated PNGs, two same-name photos that were interchanged,
one shared photo, one healthy link and one missing original.

```sh
python examples/make_demo.py demo
adp-genealogy baseline --ged demo/before/family.ged --media-root demo/before > demo/baseline.json
adp-genealogy import --ged demo/after/family.ged --media-root demo/after --store demo/state.sqlite --operation-id import-1
adp-genealogy propose --revision "$SOURCE_REVISION" --baseline demo/baseline.json --store demo/state.sqlite --operation-id propose-1
adp-genealogy validate --candidate "$CANDIDATE" --store demo/state.sqlite --operation-id validate-1
adp-genealogy commit --candidate "$CANDIDATE" --validation "$VALIDATION" --approve "$CANDIDATE" --store demo/state.sqlite --operation-id commit-1
adp-genealogy export --revision "$COMMITTED_REVISION" --output demo/result --store demo/state.sqlite --operation-id export-1
adp-genealogy verify --artifact "$ARTIFACT" --store demo/state.sqlite
```

Pass the JSON `revision` from import as `SOURCE_REVISION`, `candidate` as
`CANDIDATE`, `validation` as `VALIDATION`, the `revision` from commit as
`COMMITTED_REVISION`, and `artifact` as `ARTIFACT`. The shell above writes the
baseline as UTF-8. On Windows use PowerShell 7 or another shell with UTF-8
redirection. With real data, set each media root to the local base against which
your tree's relative paths resolve. It may be on a different drive from the GEDCOM.

Review the candidate's `plan` and validation before passing the candidate ID
to `--approve`. To narrow the repair plan, repeat `--select SLOT` for each
permitted slot at proposal time. For example, the first file of record
`@A@` uses `@A@/FILE[1]`. An omitted repair remains unresolved. A missing
file with a safe relative path can remain unresolved in a valid bundle.
Validation rejects a plan if it would cause a still-unresolved path to pick up
another copied file or would leave an unsafe local path in the output.

The example restores the two swapped associations, preserves the healthy
association, and reports the missing original. The result directory contains
`tree.ged` and the proven media at their corresponding relative paths.
It retains the BOM, line endings and the bytes outside the approved path payloads.

## Check a received folder before planning repairs

Use the trusted baseline from before the move and a received GEDCOM and media
folder. This check needs no state store or previously exported artifact. The
following example uses the generated inputs and baseline above. It exits with
code 1 and still prints the JSON report.

```sh
adp-genealogy preflight --ged demo/after/family.ged --media-root demo/after --baseline demo/baseline.json
```

The report separates two kinds of file evidence for each attachment slot.

- `expected_path_status` tells you whether the original relative path has
  matching bytes, different bytes, or no usable file. A remote or unsafe path,
  an excluded entry, or a missing baseline digest is reported separately.
- `content_status` tells you where the expected bytes were found. One or several
  other paths may match even when the original path contains different bytes.
  The report lists all matching paths for review.

`attachment_check` compares the received GEDCOM's non-media structure and
attachment contexts with the baseline. If they differ, the folder comparison
still runs and the report leaves each `received_reference` unverified. If the
structure matches, `received_reference` shows the path and digest evidence for
the file the received tree actually points to. A changed path can point to the
right bytes while the original delivery path is still missing. Exit code 0
requires matching structure, original paths and bytes for every slot. A report
for a folder with no inventoried files sets `inventory.empty` to true. The
supplied GEDCOM and baseline JSON are excluded from that count if placed in the
media root. If links are unchanged but their files are missing, the structure
can match and the report still exits with findings.

Preflight reads local files and proposes no changes. It has no way to inspect
Gramps Web's server state, ZIP importer or thumbnail cache. Matching stored
bytes can establish file identity against the trusted baseline, while the
app's display and reimport behavior require a separate check.

## Inspect and check a separately delivered copy

```sh
adp-genealogy inspect --ged delivery/tree.ged --media-root delivery
adp-genealogy status --store demo/state.sqlite --ref "$ARTIFACT"
adp-genealogy verify --artifact "$ARTIFACT" --folder delivery --store demo/state.sqlite
```

`inspect` reports observed paths, digests and attachment contexts without a
baseline or state database. `verify` uses the recorded artifact expectations
and can run after the original inputs have been disconnected. It checks the
exported GEDCOM, expected media contents, and attachment references parsed from
the delivered copy. Swapping two media files or references can fail verification
even if the number of files stays the same.

## Resume an interrupted operation

Commands return one JSON object with `schema_version` and `ok`. Exit code 1
means a completed validation or verification with findings. Exit code 2
indicates a rejected request or execution error. Operation status is available
with `status --operation-id ID --store FILE`. A pending operation uses the
same ID and same request when retried, and a completed operation returns its
stored result. Use `verify` to check the current files after a completed export.

Inventory or GEDCOM changes invalidate a working source revision. Import again
with a fresh operation ID, then create and validate a new candidate. Candidate
validation and approval bind to the exact revisions. Export stages and rereads
the bundle before moving it to the requested output location. A retry can
adopt an existing bundle that matches all committed expectations. A different
existing destination is rejected without replacing its contents.
A forced termination before the move can leave an unused staging directory.

## Diagnose accented filenames after a move

```sh
adp-genealogy inspect --ged received/family.ged --media-root received
```

Two filenames that display as `café.png` can use different code-point sequences
(NFC and NFD). The media lookup compares the decoded `FILE` path with the spelling
reported by the filesystem under `--media-root`. A successful `inspect` can still
return `missing_or_excluded` and `sha256: null` for that slot. Check the JSON and
the actual directory entry spelling before deciding that the photo was lost.
The inventory uses normalization to flag collisions. If two equivalent names
coexist in the media tree, it stops with a Unicode alias error before selecting
either file. Filesystem behavior varies across volumes and operating systems.

Use a trusted before-move baseline to identify the original bytes. When the
original path is unavailable, a single in-scope file with the expected digest
can be proposed as a repair. Multiple matches or missing digest evidence call
for review. Visual filename equality gives no basis for an automatic rename
or reference change. Keep the original GEDCOM and media intact and follow the
validation and approval steps above before exporting an approved repair.

If you have confirmed the target and are correcting the reference manually,
change only the `FILE` spelling in a separate GEDCOM copy. Run `inspect` on
that copy and check for `present` and the expected digest. When using the
stateful workflow, import the copy under a fresh operation ID and compare
it again with the same trusted baseline.

## Scope and limits

- Standalone UTF-8 GEDCOM 7.0 text. The migration profile covers standard
  `OBJE` links, their `FILE` entries, and `FILE.TRAN` variants.
  References retain their containing record type, tag path and line position.
  Extension-defined media, GEDCOM 5.x, direct GEDZIP processing and full
  GEDCOM schema validation are outside the profile.
- A trusted baseline records the exact attachment structure and media digests
  from before the move. Changes to non-media records or IDs require a new
  workflow. A digest match to the original path takes precedence among
  byte-identical candidates. Otherwise a unique digest match is needed.
  The tool never infers identity from file names or image content.
- Local input paths must map to portable relative filenames. Absolute paths,
  traversal, symlinks and filesystem reparse points are excluded from
  local reads. A current-directory segment, as in `./media/photo.png`,
  resolves against the same local base. Healthy references retain their
  original GEDCOM spelling. If an earlier baseline omitted the digest for
  such a path, regenerate it from the trusted original tree and media.
  Remote HTTP, HTTPS and FTP references are preserved and
  reported without retrieval. An unsupported local payload can be replaced
  only when the baseline supports a safe local repair.
- Use a local workspace you control while the tool runs. Keep the baseline
  and SQLite database private. They include paths, record identifiers and
  file digests. GEDCOM and media compatibility with particular genealogy
  programs, rendering, and privacy redaction require separate evaluation.

Run the test suite from the package directory after installation.

```sh
python -m unittest discover -s tests -v
```
