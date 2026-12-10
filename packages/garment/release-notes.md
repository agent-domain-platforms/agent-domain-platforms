# agent-domain-garment 0.1.0-alpha.2

The local JSON CLI now accepts `edit --field waistToFloor` for
`sandy-straight-v1`. Supply a finite value in millimetres from 900 through
1200. The edit updates the measurement in the candidate. Sandy recalculates
the dependent pattern pieces from that candidate. The profile fixes nominal
finished length at half the waist-to-floor measurement. Its waistband width
snaps from 40 to 50 mm above a waist-to-floor measurement of 1125 mm.

## Composing edits

Use the committed revision from one edit as the base for the next. Each
candidate needs its own generated artifact and passing validation. A stale
artifact returns `ARTIFACT_STALE`. A validation for another candidate returns
`VALIDATION_MISMATCH`. The previous committed revision remains readable and
exportable. Inspect the candidate and use a new operation ID for the corrected
request. Exact retries of recorded requests return their original receipt.

The [public synthetic task](examples/public-task.json) supplies the input,
requested changes and submission criteria. The [capability card](capability.json)
describes editable fields, what each command returns and recovery actions.

## Verification

- The composed workflow tests waist 760 to 780 mm, waist-to-floor 1030 to
  1160 mm and allowance 10 to 0 mm. The independent oracle reads the exported
  JSON and SVG and verifies their geometry, revision references and file hashes.
  At 1160 mm the expected finished length is 580 mm, the skirt radial length
  is 530 mm and the finished waistband width is 50 mm. The waist attachment
  remains 780 mm.
- Local geometry checks passed at waist-to-floor values of 900, 1124.99, 1125,
  1125.01, 1160 and 1200 mm. Edits at 899.99 and 1200.01 mm were rejected.

Run `pnpm install --frozen-lockfile` and `pnpm test` in the package directory.
The source suite passed all four tests on Windows with Node.js 24.22.3.
The package requires Node.js 22+.

## Installation and scope

Download the [immutable alpha.2 tarball](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent-domain-garment-0.1.0-alpha.2.tgz)
from the [GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2).
The SHA-256 is `3dacba3074842d45ac03768aadf0b3d23eb1b20d8c3771847a9b86edcec75490`.
In a consumer project, use `npm install ./agent-domain-garment-0.1.0-alpha.2.tgz`
and then `npm exec --offline -- adp-garment capability`. Runtime requires
Node.js 22+. Running the source lockfile workflow with pnpm 11.25.0 requires
Node.js 22.13+.

This release covers one explicit-mm Sandy profile with a straight waistband
and half-circle skirt. Arbitrary CAD import, complete notch pairing, printing
scale, sewing and fit remain outside its verified scope. One exploratory
unnamed search was run in each of five domains, including garment. The target
was absent from the reported candidates and selections in all five runs.
The trial gives no general selection rate, adoption or comparative performance.
See the [trial record](../../docs/agent-discovery-2026-12-10.json) and
[README.md](README.md).

## Post-publication verification on 2026-12-10

- On Windows with Node.js 24.22.3 and npm 11.6.2, the public [alpha.1
  release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.1)
  and alpha.2 npm archives were downloaded anonymously and matched their
  GitHub asset digests. Each was installed in a separate new project with
  `npm install <archive> --ignore-scripts --no-audit --no-fund`.
- The installed alpha.1 CLI committed a synthetic revision. The installed
  alpha.2 CLI continued the same schema-1 state with a 768-to-812 mm waist
  edit, a 1090-to-1180 mm waist-to-floor edit, and a 0-to-10 mm allowance edit.
  Across 53 CLI invocations, stale references and changed requests under old
  IDs were rejected. The saved success and failure receipts replayed as
  recorded, and prior exports remained byte-identical.
- On the open candidates, changing generated pattern JSON before validation
  and changing the SVG after validation both triggered `ARTIFACT_STALE`.
  Regeneration and fresh validation let the work continue without changing
  the previous head. An independent file oracle read four actual export
  stages and passed 246 geometry, manifest and hash checks plus three
  cross-stage reference checks. The final waist attachment was 812 mm and
  nominal finished length was 590 mm.
- A separate test of the published alpha.2 found that a corrupted saved
  revision could produce a manifest with 780 mm waist settings while its
  geometry still measured 760 mm. The current source rejects damaged revision
  metadata before fresh revision inspection, edits, commits and export.
  The source suite passed all four tests, and valid revisions from both public
  archives still re-exported byte-identically from a copy of the handed-off
  state. This source fix has not been released in the immutable alpha.2 archive.
