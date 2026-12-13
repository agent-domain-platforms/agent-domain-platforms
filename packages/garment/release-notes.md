# agent-domain-garment 0.1.0-alpha.4 candidate

This local candidate adds optional finished waistband height and an experimental
three-size generation workflow for the existing Sandy profile. This document
describes that package candidate without assigning a public tag URL or digest.

## Install this candidate

Use the exact locally built or supplied `agent-domain-garment-0.1.0-alpha.4.tgz`
with `npm install ./agent-domain-garment-0.1.0-alpha.4.tgz`, then run
`npm exec --offline -- adp-garment capability`. `--help` returns the same JSON
card. Check a downloaded archive against its accompanying release manifest and
checksums. Node.js 22+ is required at runtime; source pnpm 11.25.0 requires Node.js
22.13+. The alpha.3 links below identify historical artifacts, not this candidate.

## Optional finished waistband height

Settings may include numeric `waistband_finished_height_mm` of 40 or 50.
Omission keeps the legacy automatic choice and does not add a default key to
existing settings or change their identifiers. Editing that field to `auto`
removes the key; `auto` is not accepted as a settings JSON value. Explicit
height keeps nominal length at half of waist-to-floor and adjusts skirt radial
length and dependent geometry. Existing waist, length and allowance edits remain.

## Experimental three-size batches

`grade` takes one committed base and a table containing exactly three complete
measurement rows. It inherits allowance, overlap and height policy from that
base, preserves submitted order and leaves HEAD unchanged. The report binds
`grade_id`, base revision, per-size settings/artifacts/validations and signed
adjacent measurement and validated-geometry deltas. Failed sizes remain reviewable;
`export-grade` rejects an incomplete set with `GRADE_VALIDATION_FAILED`.
Corrected payloads need new operation IDs; exact retries replay recorded results.

Passing exports contain flat `size-<id>.pattern.json` and `size-<id>.pattern.svg`
files plus a manifest with references and hashes. The new
[synthetic size table](examples/size-table.json) uses waist 760/780/800 mm.
The unchanged [public task](examples/public-task.json) is the historical alpha.3
fixture and intentionally retains that version. Dependencies and licenses are
unchanged; the new size table is original synthetic Apache-2.0 material.

## Candidate acceptance scope

Acceptance covers legacy omission/IDs, explicit 40/50 mm and automatic height,
dependent geometry, per-size failure retention, adjacent signed deltas, retry
and unchanged HEAD. The included tests and their actual results determine the
checked cases; the historical counts below are not alpha.4 results. Three supplied
sizes do not establish a sizing standard, general grading rules, fit, sewing or
production readiness. See [README.md](README.md) for two consumer workflows.

## Historical alpha.3 release and earlier records

Alpha.3 checks committed revision contents and their binding to the candidate
before fresh revision inspection, edits, commits and exports. Damaged revision
metadata returns `INVALID_STATE`. This closes a reproduced alpha.2 defect in
which a changed saved revision could produce a manifest claiming a 780 mm
waist while the exported geometry still measured 760 mm.

The fix preserves the schema-1 state format and the existing Sandy profile.
It does not rewrite historical receipts: an exact retry still returns the
recorded result. Continue supported alpha.1/alpha.2 projects with the same
trusted state file, use fresh operation IDs for new checks, and keep prior
exports and receipts. See [README.md](README.md) for recovery boundaries.

### Installation

Download the [alpha.3 npm archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent-domain-garment-0.1.0-alpha.3.tgz)
from the [GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3).
Verify the downloaded archive against the external
[release-manifest.json](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/release-manifest.json)
and [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS).
This release manifest describes distribution archives; a garment export's
`manifest.json` describes one pattern bundle and is not a resumable state file.

In a consumer project:

```sh
npm install ./agent-domain-garment-0.1.0-alpha.3.tgz
npm exec --offline -- adp-garment capability
```

The package runtime requires **Node.js 22+**. The source lockfile workflow uses
**pnpm 11.25.0**, which requires **Node.js 22.13+**; this is a separate contributor
toolchain requirement. Dependency installation needs registry access or an
appropriate local cache. After installation, capability invocation above uses
the installed CLI without fetching one from the registry.

For source checks, run `pnpm install --frozen-lockfile` and `pnpm test` in this
package directory. Build with `pnpm pack`, or create `dist` and run
`npm pack --pack-destination dist`.

### Verified preflight for the revision fix

[GitHub Actions run 48456367237](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237)
verified the source at [commit f02e1f1](https://github.com/agent-domain-platforms/agent-domain-platforms/commit/f02e1f1),
before the alpha.3 version bump. Ubuntu and Windows each passed four
garment tests and **41 tests total across all five packages**. These are source
preflight results at that commit, not measurements of an alpha.3 downloaded
archive or assertions about its final digest.

The revision-integrity regression covers the reproduced metadata mismatch.
Fresh operations reject damaged revision contents or candidate/evidence
references with `INVALID_STATE`. Valid revisions produced by the earlier
public archives also re-exported byte-identically from a copy of the handed-off
state in the local source-fix check. Historical receipt replay remains separate
from a fresh integrity check.

### Retained alpha.1 and alpha.2 behavior

The alpha.1 waist and seam-allowance operations remain supported. Alpha.2 added
`edit --field waistToFloor` for `sandy-straight-v1`, accepting finite values
from 900 through 1200 mm. Sandy recalculates the dependent pattern pieces.
The profile fixes nominal finished length at half the waist-to-floor
measurement; waistband width snaps from 40 to 50 mm above 1125 mm.

Use the committed revision from one edit as the base for the next. Each
candidate needs its own generated artifact and passing validation. Stale
artifacts return `ARTIFACT_STALE`; validation for another candidate returns
`VALIDATION_MISMATCH`. Rejected edits preserve the previous committed head.
Inspect state and use a new operation ID for a corrected request. Exact retries
of recorded successes or failures return their original receipt.

The [public synthetic task](examples/public-task.json) supplies the input,
requested changes and submission criteria. The [capability card](capability.json)
describes editable fields, command results and recovery actions.

### Historical alpha.2 verification and archive

The following records concern alpha.2 and earlier archives, not the alpha.3
download or its digest.

- The composed workflow tested waist 760 to 780 mm, waist-to-floor 1030 to
  1160 mm and allowance 10 to 0 mm. An independent oracle read exported JSON
  and SVG and checked geometry, revision references and file hashes. At
  1160 mm, nominal finished length was 580 mm, skirt radial length 530 mm,
  finished band width 50 mm and waist attachment 780 mm.
- Local geometry checks passed at waist-to-floor values 900, 1124.99, 1125,
  1125.01, 1160 and 1200 mm. Edits at 899.99 and 1200.01 mm were rejected.
  The source suite passed all four tests on Windows with Node.js 24.22.3.
- On 2026-12-10, Windows with Node.js 24.22.3 and npm 11.6.2 downloaded the
  public alpha.1 and alpha.2 archives anonymously and matched their GitHub
  asset digests. Each archive was installed in a separate new project using
  `npm install <archive> --ignore-scripts --no-audit --no-fund`.
- The installed alpha.1 CLI committed a synthetic revision. Installed alpha.2
  continued that same schema-1 state with waist 768 to 812 mm, waist-to-floor
  1090 to 1180 mm, and allowance 0 to 10 mm. Across 53 CLI invocations, stale
  references and changed payloads under old IDs were rejected. Saved success
  and failure receipts replayed unchanged; prior exports stayed byte-identical.
- On open candidates, corrupting generated pattern JSON before validation
  and SVG after validation both produced `ARTIFACT_STALE`. Regeneration and
  fresh validation allowed continuation while preserving the previous head.
  An independent file oracle read four actual export stages and passed
  246 geometry, manifest and hash checks plus three cross-stage reference
  checks. Final waist attachment was 812 mm and nominal length was 590 mm.
- A separate test of published alpha.2 reproduced the revision-settings
  corruption described above. The alpha.3 fix does not change the immutable
  alpha.2 archive or retroactively validate its historical receipts.

Historical [alpha.2 archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent-domain-garment-0.1.0-alpha.2.tgz),
from its [release page](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2):
SHA-256 `3dacba3074842d45ac03768aadf0b3d23eb1b20d8c3771847a9b86edcec75490`.
The [alpha.1 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.1)
is retained as the earlier handoff source.

### Scope and discovery evidence

This release covers one explicit-mm Sandy profile with a straight waistband
and half-circle skirt. Arbitrary CAD import, complete notch pairing, printing
scale, sewing and fit remain outside its verified scope. One exploratory
unnamed search ran in each of five domains, including garment. The target was
absent from the reported candidates and selections in all five runs. That
trial gives no general selection rate, adoption or comparative performance.
See the [trial record](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/fcb75124d7496d7d1638e0e58c2956fd9b5d3f45/docs/agent-discovery-2026-12-10.json) and
[README.md](README.md).
