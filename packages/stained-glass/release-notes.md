# Stained glass platform 0.1.0a5

## Unreleased three-strip SVG cut guide

- `export-strip-cut-guide` applies a caller-supplied symmetric gap at each seam of a committed three-strip revision. The SVG records both gaps and the cut contours. The receipt reports the independently read areas. See the [three-strip guide example](README.md#export-a-three-strip-svg-cut-guide).
- The 100 × 60 mm synthetic example leaves 5,760 mm² of guide area with two 2 mm gaps. A collapsed strip returns an error and preserves the committed design and earlier artifacts.

## Unreleased seam-range query

- Check the saved revision and model digests before calculating the range. Malformed or inconsistent revision data returns the JSON error `STORE_INTEGRITY_ERROR`.

- Add `seam-range` for a current committed two-rectangle revision. It reports nominal bounds under caller-supplied material caps and probes a candidate position without changing the project or its material assignments.
- The synthetic comparison keeps amber at x=70 mm or keeps x=80 mm by reassigning to blue through the existing candidate workflow. Passing candidate validation is required before commit. See the [seam range walkthrough](README.md#compare-a-seam-range-with-material-reassignment).

## Alpha 5 package changes

- `inspect-pdf` reads straight, painted PDF paths from a selected page and mm region. It reports scale and source geometry, preserves open endpoints, and can compare an identified outline with caller-supplied dimensions. Curve, clipping and unsupported-content diagnostics limit the report. See the [PDF example](README.md#inspect-a-straight-vector-pdf-page-and-region).
- The experimental `split-piece` creates a three-strip candidate from a two-rectangle revision. It tracks parent and child IDs, preserves the outer panel and initial material totals, and works with existing validation, commit, export and replay. See the [split example](README.md#split-one-rectangle-into-two-strips).
- Install the matching `agent_domain_stained_glass-0.1.0a5-py3-none-any.whl` or `agent_domain_stained_glass-0.1.0a5.tar.gz` in Python 3.11 or newer. The PDF command adds the separately installed BSD-3-Clause dependency pypdf 6.21.4. [Installation](README.md#install-and-inspect-capabilities) · [Third-party notices](THIRD_PARTY_NOTICES.md)
- The fixtures check document and design geometry. Manufacturing judgment, native PDF import and repeated topology edits on split revisions are outside their scope.

## Alpha 4 installation

The release tag for Python `0.1.0a4` is [v0.1.0-alpha.5 on GitHub](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.5). Use the release's `release-manifest.json` and `SHA256SUMS` assets to check the downloaded wheel or `agent_domain_stained_glass-0.1.0a4.tar.gz`. Install in an activated Python 3.11 or newer environment.

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a4-py3-none-any.whl
adp-stained-glass --version
adp-stained-glass capabilities
```

## Alpha 4 SVG shared-seam cut guide

- Add `export-cut-guide --ref REV --gap-mm G --operation-id ID` for the existing two-rectangle millimeter profile. A caller-supplied total gap moves each facing edge inward by half. Keep the committed panel, material allocation, design area, and regular SVG/DXF exports intact.
- Independently reread SVG dimensions, closed rectangular paths, areas, and source/revision, gap, seam and material provenance. The verified guide keeps its own artifact identity even for a zero gap. Requests that exceed the geometric limit or lose a cut edge or piece width at binary64 precision fail explicitly.
- Reuse durable export receipts and SHA-256-backed delivery. Equivalent decimal gap spellings replay the same operation. Repair missing or changed files by replaying the successful request even if its revision has since become historical.
- Follow the [README example](README.md#export-a-shared-seam-cut-guide) using an installation that lists the command in its capability card. Local checks confirmed the synthetic guide's 5,880 mm² area, preservation of the 6,000 mm² design, and recovery after failed delivery. The Alpha 3 archive and historical verification below predate the guide. DXF guides and manufacturing judgment are outside this scope.

## Alpha 3 historical installation

Download the Python `0.1.0a3` wheel or source distribution from the [GitHub release v0.1.0-alpha.3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3). Use the release's external `release-manifest.json` and `SHA256SUMS` assets to check the archive's filename, size, and SHA-256. With Python 3.11 or newer and an activated local environment, install from the download directory.

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a3-py3-none-any.whl
adp-stained-glass --version
adp-stained-glass capabilities
```

The source distribution is `agent_domain_stained_glass-0.1.0a3.tar.gz`. See the [package README](README.md#install-and-inspect-capabilities) for installation and usage.

## Alpha 3 delivery and recovery

- `status --operation-id ID` returns the immutable receipt and observes the current output separately. The delivery states are `ready`, `missing`, `unavailable`, and `hash_mismatch`. Revision freshness remains independent of file delivery. After copying or moving a store, use `.result.delivery.path` for the current location. The receipt keeps the original absolute path.
- Status and inspection read the filesystem after releasing the database transaction. They check ordinary files and report symlinks and special files as `unavailable`. The lookup uses nonblocking and no-follow open flags where the OS provides them and verifies the type and identity of the opened file before reading.
- After an interrupted delivery, remove the path obstruction and repeat the exact export request with the same operation ID. Replay writes the stored bytes and returns the original receipt. If the output filename is a symlink, replay replaces the link with a regular file while leaving the target untouched, even if the target already has the expected bytes. Recovery preserves the artifact ID and last committed revision.

## Alpha 3 source preflight

On 2026-12-10, [source preflight at `f02e1f1`](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237) passed the test and archive build jobs on Windows and Ubuntu. Each job reported 41 top-level tests across the project, including 20 for stained glass. The CI logs show an editable source install and `0.1.0a2` build metadata for this package. Public Alpha 3 archive installation is a separate verification condition.

The [preceding preflight at `ab7ec1d`](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48455508494) passed on Ubuntu. Its Windows SVG and DXF symlink cases stopped at a test assertion before retry because Windows returned an extended-length path for the link target. The test retained its symlink check and switched to same-file identity comparison before the successful rerun. The Windows and Ubuntu jobs exercise the subcases available on each OS.

## Alpha 2 historical record (2026-12-10)

### Changes

- `reassign-material` gives one piece a material ID registered by the initial
  model. Its input can be the current revision or a candidate based on that
  revision. The new candidate records the immediate source, retains its geometry,
  and can be validated and committed independently. Existing operation receipts
  and version references remain usable.
- Validation retains known materials with zero assigned area. The recovery example
  keeps the requested seam at x=80 mm. It rejects the first candidate at
  4,800 mm² of amber against a 4,200 mm² cap, reassigns the left piece, and validates
  the new candidate with the original caps. The result is 0 mm² amber and 6,000 mm²
  blue in one committed revision.
- The independent SVG and DXF readers report material areas computed from their
  parsed labels and contours. The public recovery task supplies goals and
  constraints for a separate agent consumer to solve.

### Initial verification and consumer check

The source recovery workflow was executed on Windows with Python 3.12, Shapely
2.1.2 and ezdxf 1.4.3. Both outputs independently yielded a blue area of 6,000 mm²
and piece areas of 4,800 mm² and 1,200 mm². The prior revision remained current
until the recovered candidate was committed. The reproducible integration suite
also covers stale evidence, operation-ID replay/conflict, Alpha 1 store
compatibility and detection of changed export material labels.

All 15 integration tests passed with the wheel installed offline in an isolated
Windows environment, without importing from the source tree.

A store created by the local 0.1.0a1 wheel was reopened by 0.1.0a2. Three old
receipts replayed unchanged, its pending candidate and validation committed,
and a subsequent reassignment passed with the original material limits.

The supplied-archive Alpha 2 consumer completed the material-recovery task and
reported an SVG description referring to a nonexistent sidecar. The same
consumer reran the task with the rebuilt wheel after the text correction.
The [public Alpha 2 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2)
wheel later passed all 15 stained-glass tests in a separate public download and
installation check.

### Public Alpha 1 to Alpha 2 archive handoff

On Windows x64 with Python 3.12, an anonymously downloaded Alpha 1 wheel
and Alpha 2 source distribution matched their public SHA256SUMS. The wheel
was installed first, then replaced by a non-editable installation built directly
from the source distribution in the same environment. The local database
was unchanged during installation. Alpha 2 replayed the old scale and validation
receipts and committed the pending Alpha 1 candidate with its original evidence.

A separate synthetic 120 × 80 mm panel was enlarged to 144 × 96 mm and scaled to
108 × 72 mm. Moving the seam to x = 81 mm exceeded the amber cap at 5,832 mm²
against 5,000 mm². Reassigning the left piece kept the seam and passed the same
caps with 0 mm² amber and 7,776 mm² cobalt. Wrong material, stale base, changed
operation payload, failed validation and mismatched validation each preserved
the last committed revision. An independent reader checked millimeters, actual
coordinates, piece and seam IDs, seam incidence, and material areas in both
exports. It rejected one material-label tamper in each format.

The published baseline saved the verified bytes and a success receipt before
delivering the file. Blocking the output path reproduced a local I/O failure
with a success receipt visible from status. Clearing the blockage and replaying
the same operation restored the original bytes. Replaying either export also
restored its on-disk file after the material label was altered.

## Local follow-up checks before the Alpha 3 source preflight

The follow-up changes expose file delivery separately from receipt and revision
freshness. A post-save delivery failure reports the existing operation and
artifact references. Local status snapshots distinguish a matching SHA-256, a
missing or unavailable file, and a changed file. Three targeted tests passed
with the local follow-up wheel installed outside the source tree. In a copy of
the public handoff store, replay also restored a removed Alpha 1 export with the
old receipt and preserved both the newer head and the artifact's stale status.
The delivery regression now blocks both SVG and DXF, observes the missing
files after clearing the blockage, and restores both with their original
requests. The recovered files match the bytes recorded before delivery.
Status leaves the files and stored state unchanged, and replay preserves
the existing receipts, revisions, and artifact records.
This exercise covers local filesystem failure and replay, with no power-loss
or distributed-writer test.

The delivery lookup now checks the file outside the database transaction. It
rejects symlinks and non-regular targets, opens with nonblocking and no-follow
flags where available, and verifies the opened file's type and identity before
reading it. The previous reader's writer-lock conflict was reproduced on
Windows. The installed follow-up wheel passed four targeted Windows tests
covering a directory, replacement between check and open, lock release, and
both SVG and DXF replays. The Windows environment skipped three POSIX FIFO
subcases. These results describe the local follow-up wheel before hosted CI.

Export retries now use the same readiness check as status. A symlink at the
output filename is replaced with the stored regular file, even if its target
contains matching bytes. The installed Windows candidate completed six
targeted test methods with no failures and five platform-dependent subcases
skipped. A separate simulated unavailable result exercised replacement for
both SVG and DXF while preserving bytes and receipts. Windows link creation
returned WinError 1314 during that local run. Its five skips covered two real
symlink replay subcases and three POSIX FIFO subcases.

```sh
python -m unittest discover -s tests -v
python -m build --no-isolation
```

The build command requires `build`, `setuptools>=77` and `wheel` in the selected
environment. The runtime requires Python 3.11+, Shapely 2.1.2 and ezdxf 1.4.3.
An offline install needs wheels for the runtime dependencies.

## Scope

The supported input remains two axis-aligned rectangles in mm with one full-height
vertical seam. Material registration, curves, general artwork imports and
physical fabrication checks remain unsupported. Agent discovery and selection
performance have yet to be measured.
