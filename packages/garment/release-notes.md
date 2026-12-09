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
- A separate local handoff used the packaged alpha.1 CLI to create a state
  with successful and failed receipts. Alpha.2 source read the same state,
  replayed both receipts, rejected a conflicting payload and a stale artifact,
  then committed a length change under a new ID. The earlier JSON, SVG and
  manifest bytes were preserved. The persisted state schema remains 1.

Run `pnpm install --frozen-lockfile` and `pnpm test` in the package directory.
The source suite passed all four tests on Windows with Node.js 24.22.3.
The package requires Node.js 22+.

## Installation and scope

Build locally with `npm pack --pack-destination dist` (create `dist` first) or
`pnpm pack`. In a consumer project, install the archive with
`npm install /path/to/agent-domain-garment-0.1.0-alpha.2.tgz` and run
`npm exec -- adp-garment capability`.

The [planned GitHub release page](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2)
is the intended source of the tarball once it is published.

This release covers one explicit-mm Sandy profile with a straight waistband
and half-circle skirt. Arbitrary CAD import, complete notch pairing, printing
scale, sewing and fit remain outside its verified scope. Public Agent
discovery, autonomous selection and comparative Agent performance have not
been measured. See [README.md](README.md) for the broader platform direction.
