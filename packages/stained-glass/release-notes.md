# Stained glass platform 0.1.0a2

## Changes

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

## Verification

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

### Public archive handoff and delivery follow-up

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
both SVG and DXF replays. Three POSIX FIFO subcases remain for Ubuntu CI. These
changes and checks apply to the local follow-up candidate.

Export retries now use the same readiness check as status. A symlink at the
output filename is replaced with the stored regular file, even if its target
contains matching bytes. The installed Windows candidate completed six
targeted test methods with no failures and five platform-dependent subcases
skipped. A separate simulated unavailable result exercised replacement for
both SVG and DXF while preserving bytes and receipts. Windows link creation
returned WinError 1314, so the two real symlink replay subcases join the three
FIFO subcases in the pending Ubuntu verification.

```sh
python -m unittest discover -s tests -v
python -m build --no-isolation
```

The build command requires `build`, `setuptools>=77` and `wheel` in the selected
environment. The runtime requires Python 3.11+, Shapely 2.1.2 and ezdxf 1.4.3.
An offline install needs wheels for the runtime dependencies.

## Candidate installation

Install a locally built candidate from the package folder:

```sh
python -m pip install dist/agent_domain_stained_glass-0.1.0a2-py3-none-any.whl
adp-stained-glass capabilities
```

The published baseline is [v0.1.0-alpha.2](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2).
Its wheel installation command is below. The follow-up delivery status changes
in this source tree are for a subsequent release.

```sh
python -m pip install "https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_stained_glass-0.1.0a2-py3-none-any.whl"
```

The supported input remains two axis-aligned rectangles in mm with one full-height
vertical seam. Material registration, curves, general artwork imports and
physical fabrication checks remain unsupported. Agent discovery and selection
performance have yet to be measured.
