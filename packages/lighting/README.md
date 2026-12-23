# Agent Domain Lighting

The [lighting-patch](https://github.com/agent-domain-platforms/lighting-patch)
GitHub repository distributes the source for the Python package `agent-domain-lighting`.
Use its `adp-lighting` CLI to compare a design MVR with a field patch CSV.

The comparison uses the MVR's logical layer and position and the field table's universe,
start address and channel footprint. The resulting CSV is an offline handoff.
With GDTF checking enabled, the MVR's embedded fixture mode also supplies
independent footprint evidence.

## Install the GitHub prerelease

GitHub prerelease `v0.1.0-alpha.10` provides Python package
`agent-domain-lighting` version `0.1.0a3`. [Release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) ·
[Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_lighting-0.1.0a3-py3-none-any.whl) ·
[release-manifest.json](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) ·
[SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

Match the wheel filename and package version against the manifest. Compare
the wheel's SHA-256 with both the manifest and `SHA256SUMS` before installing
it in a Python 3.11+ virtual environment. Stop if any value differs.

From the directory containing the verified wheel, run these commands in
that environment:

```sh
python -m pip install --no-deps agent_domain_lighting-0.1.0a3-py3-none-any.whl
adp-lighting capabilities
```

Continue only if the JSON reports `ok: true`,
`package: "agent-domain-lighting"`, and
`version: "0.1.0a3"`. The installed CLI can check its version and capabilities
without a source checkout.

## Run the bundled examples from source

The demo commands below use the checkout's bundled scripts and fixtures.
From this package directory, using Python 3.11 or later:

```sh
python -m pip install .
adp-lighting capabilities
python examples/run_demo.py demo-output
```

The demo uses a fresh output directory and writes `review-ok.json`,
`handoff.csv`, `review-rejected.json` and `receipts.json`. The original
synthetic inputs are in `examples/`. Regenerate them with
`python examples/make_fixtures.py`.

### Read a grandMA3 Patch2PDF CSV directly

```sh
python examples/run_upgrade_demo.py patch2pdf patch2pdf-output
```

For your own inputs start with these commands, then pass the revision
references to `propose --mapping` and continue with validation and export
as shown below.

```sh
adp-lighting --store patch2pdf.sqlite import-mvr --with-gdtf --file examples/design-with-gdtf.mvr --operation-id design-1
adp-lighting --store patch2pdf.sqlite import-patch --profile ma3-patch2pdf-v1 --file examples/patch2pdf-ok.csv --operation-id patch-1
```

`examples/patch2pdf-mapping.json` maps normalized decimal FIDs to design
UUIDs. The review JSON preserves the original column names, physical line
number, parsed cell values, source SHA-256 and conversion rules. For example,
source FID `0101` becomes explicit mapping key `101`. The address columns
must agree. Since the export has no width column, the profile requires
embedded GDTF evidence and exact fixture type and mode names.

### Check a field CSV against GDTF

```sh
adp-lighting inspect-gdtf --file "examples/ADP@DemoFixture.gdtf" --mode Tour8
python examples/run_upgrade_demo.py gdtf gdtf-output
```

The first command reports physical offsets `[1, 2, 8]` and a reserved
footprint of `8`. The demo first commits a valid field CSV and then
checks a candidate declaring four slots where the GDTF mode reserves eight.
The review identifies the two-slot overlap at addresses 7–8 and blocks
commit. The previous handoff is verified again.

Use `import-mvr --with-gdtf` to opt into this check on a new design revision.
Use the regular field profile to compare its declared widths. The check
uses the larger declared or derived span for overlap reporting and blocks
any width disagreement, missing resource or unknown mode. A default
`import-mvr` and `import-patch` retain the original field CSV behavior and
can recover receipts from an existing store.

### Audit fixture bindings across patch versions

Check for `audit-patch-identity` in `adp-lighting capabilities` before using
this example. The Alpha 10 wheel predates this command.

Run this audit before handing off a revised patch. Import both patches into
one store, propose them against the same MVR design revision and validate
each. Both reports must be valid and use the same CSV profile. Use the
appropriate UUIDs or explicit mappings for each patch.

For a synthetic example, import `examples/design.mvr` and use
`examples/field-ok.csv` with `examples/mapping.json` for the first proposal.
Use `examples/field-identity-swapped.csv` without a mapping for the second.
Pass the two `validation` references from `validate`.

```sh
adp-lighting --store rig.sqlite audit-patch-identity --before BEFORE_VALIDATION --after AFTER_VALIDATION
```

Both patches validate individually. The audit reports two `reassigned`
field IDs and the reciprocal pair `["front-01", "front-02"]` in
`reciprocal_swaps`. Each reassignment includes the old and new fixture UUID,
matching basis, patch record, design layer and position UUIDs, and field
address. Use that evidence to investigate the change before committing.
Added and removed field IDs are reported separately. Row reordering and
address-only moves do not count as identity changes.

The audit is read-only and takes no operation ID. An `ok: true` response
means the comparison completed. It does not approve the handoff or infer
which binding is correct. It reads the supported CSV identifiers and MVR
fixture UUIDs. Native Lightwright IDs and values that change while all
visible bindings stay fixed are outside this audit.

### Explain declared and GDTF overlap ranges

Check for `explain-overlaps` in `adp-lighting capabilities`. The original
Alpha 10 wheel predates this command. In a checkout that includes it, generate
a synthetic example with `python examples/make_overlap_explanation_fixture.py overlap-input`.
Import `overlap-input/design.mvr` with `--with-gdtf` and import
`overlap-input/field.csv` using the default profile. Propose and validate the
pair using the sequence below, then pass the returned validation reference.

```sh
adp-lighting --store rig.sqlite explain-overlaps --validation VALIDATION
```

The command reports inclusive `declared_slots` 3–4 and `gdtf_added_slots` 5–8
for the recorded universe 1 conflict. A separate universe 2 fixture appears
in `unverified_footprints` with `reason: "unknown_gdtf_mode"`. The command can
return `ok: true` with `valid: false`. Only `valid: true` permits proceeding
to the usual commit checks.

This read-only report explains the validation's bounded conflict witness
pairs. It requires complete fixture matches for the default CSV profile.
If either witness width is unverified, the declared range can still be
reported but `gdtf_added_slots` is null. An empty conflict list cannot clear
unverified footprints. The check uses embedded single-break GDTF evidence
and does not measure actual equipment.

### Compare two patch validations

With the installed CLI, import the design once with `--with-gdtf`. Import
each version of the field CSV and propose with that design revision. Use the
`validation` reference returned by each `validate`. Both candidates may have blocking footprint or overlap findings.

```sh
adp-lighting --store rig.sqlite compare-validations --before BEFORE_VALIDATION --after AFTER_VALIDATION
```

For the shipped `design-with-gdtf.mvr` and `field-understated.csv`, make
two CSV copies. In the first, change `front-01`'s footprint from 4 to 8.
In the second, keep that fix and also move `front-02`'s address from 7 to 9.
Compare the original to the first copy, then the first copy to the second.
The first comparison resolves the footprint mismatch for one UUID and
preserves the universe 1 conflict at inclusive slots 7–8. The second resolves
those two conflicting slots.

The JSON groups both kinds of finding into `resolved`, `persisted`, and
`introduced`. Footprint differences follow fixture UUIDs. Address conflicts
track slots occupied by multiple fixtures in each universe even if CSV rows
are reordered or the fixtures sharing a slot change. The command requires
complete matches, the default field CSV profile and the same GDTF-checked
design revision in both validations. Unsupported or unresolved inputs stop
the comparison. The command is read-only, needs no operation ID, and returns
the same answer on retry. It verifies the stored references and rechecks
the report against its saved inputs. A damaged or inconsistent report
returns a JSON error. Existing validation reviews and committed CSV
exports remain available through their original references.

### Suggest a contiguous slot range

With the installed CLI, pass the patch `revision` returned by `import-patch`
or the stored reference returned by `validate` as the occupancy source.

```sh
adp-lighting --store rig.sqlite suggest-free-slots --patch PATCH_REVISION --universe 1 --start 1 --width 8
```

The command searches from the given start through slot 512 in the selected
universe. With the shipped `field-ok.csv`, the first candidate is `[9, 16]`
inclusive. The patch-only option uses the declared CSV widths. Use
`--validation VALIDATION` for checked occupancy, including effective GDTF
widths when the design was imported with GDTF checking. It treats overlapping
occupied slots as occupied once. Suggestions describe the supplied snapshot.

An empty result has `candidate: null` and a `reason` of `universe_boundary`,
`no_contiguous_space`, or `occupancy_unverified`. The last reason covers
unknown widths in the selected universe or unresolved validation errors.
Invalid arguments or references return JSON with `ok: false`. The command
does not create a revision or operation receipt. Repeating the same query
against the same reference returns the same answer.

Before reusing a suggestion on a changed patch, query the **new** patch
revision or its fresh validation. Use the old candidate's first slot as
`--start` and its inclusive length as `--width`. Check that the response
echoes the new reference and returns exactly the old range. A later range
is a different suggestion. If the candidate is null, inspect `reason` and
stop before reusing the old range. A slot result does not approve the patch.

The capability card lists required and mutually exclusive arguments,
including the valid universe range of 1–63999 and slot or width range of
1–512. A null candidate is a completed search with exit code 0. For
`universe_boundary`, review the start or requested width. For
`no_contiguous_space`, review the start or explicitly select another
universe. For `occupancy_unverified`, resolve the missing evidence before
trying again.

### Reconcile, review and hand off

Use each returned reference in the next command. The placeholder reference
names below represent complete strings such as `design:<sha256>`.

```sh
adp-lighting --store rig.sqlite import-mvr --file examples/design.mvr --operation-id design-1
adp-lighting --store rig.sqlite import-patch --file examples/field-ok.csv --operation-id patch-1
adp-lighting --store rig.sqlite propose --design DESIGN --patch PATCH --mapping examples/mapping.json --operation-id proposal-1
adp-lighting --store rig.sqlite validate --candidate CANDIDATE --operation-id validation-1
adp-lighting --store rig.sqlite export-review --validation VALIDATION --operation-id review-1
adp-lighting --store rig.sqlite write-artifact --artifact REVIEW_ARTIFACT --output review.json
adp-lighting --store rig.sqlite commit --candidate CANDIDATE --validation VALIDATION --operation-id commit-1
adp-lighting --store rig.sqlite export-csv --revision REVISION --operation-id export-1
adp-lighting --store rig.sqlite write-artifact --artifact CSV_ARTIFACT --output handoff.csv
adp-lighting --store rig.sqlite verify-csv --revision REVISION --file handoff.csv
```

`validate` stores evidence and returns `valid`. Review it before committing.
The second fixture in the demo changes from universe 1/address 25 to address
30, using an explicit field ID-to-UUID mapping. Both fixtures named Wash
remain distinct. The CSV verifier re-reads the file and checks every cell
against the committed rows.

### Recover from a blocked update or a lost receipt

1. Read the current `head` with `status`, then pass it as `--base` to
   `propose` for an update. Import `examples/field-rejected.csv` and omit the
   mapping to reproduce blocked validation. Export its review using the same
   `export-review` and `write-artifact` commands.
2. Fix the field table or provide an explicit mapping, import or propose
   with fresh operation IDs, and validate the new candidate. A previous
   validation is tied to its candidate, and a candidate becomes stale for
   commit when another commit moves its base.
3. To recover a lost response, pass its ID to `status --operation-id ID`
   or rerun the original command with identical arguments and input bytes.
   The original receipt replays without duplicate effects, including
   recorded domain rejections. Different requests require different IDs.
   A file-open failure before a request reaches the store has no receipt.

Commands print one versioned JSON result, with exit code 2 for a rejected
command. `validate` itself succeeds when it records a report, including
reports with `valid: false`. SQLite stores input snapshots, candidates,
evidence, committed history, receipts and export artifacts. Updates are
serialized within the store. `write-artifact` requires an existing output
directory on a filesystem that supports hard links. It reuses identical
existing output and rejects different existing output.

## Supported profile

- MVR 1.6 UTF-8 `GeneralSceneDescription.xml` at the root of a ZIP. The reader
  traverses scene layers and nested child lists and reads `Fixture` nodes.
  Location consists of their logical layer and optional AUXData `Position`
  reference. One design DMX address per fixture is supported, either 1-based
  absolute or `universe.address`. A design fixture may be unpatched.
  [MVR 1.6 specification](https://github.com/mvrdevelopment/spec/blob/main/mvr-spec.md)
- Patch CSV uses UTF-8, comma separators and the exact header
  `field_id,uuid,name,universe,address,footprint`. Field IDs are case-sensitive
  ASCII identifiers. UUID and name may be empty. Names must be single line.
  Universe is 1–63999. Address and contiguous footprint are 1–512, within one
  universe. The CSV footprint is authoritative for overlap checks.
- Optional mapping is a JSON object of field IDs to design UUIDs. An
  explicit mapping and a supplied CSV UUID must agree. Names are for review
  only, even when a name is unique. Every design fixture and field record
  must have exactly one counterpart to commit.
- The `ma3-patch2pdf-v1` profile accepts the
  [grandMA3 Patch2PDF CSV layout](https://github.com/leonreucher/grandma3-patch2pdf/blob/f2e902f823b7888296856c7bdd27d5fc1ff2cf89/patch2pdf.lua)
  for patched single fixtures with positive integer FIDs and one address.
  Unpatched rows, multipatch and delimiter-damaged rows are rejected.
  Type and mode labels must match the embedded GDTF and MVR exactly.
  The included CSVs reproduce the published layout with synthetic data.
- `inspect-gdtf` and `--with-gdtf` support a single physical GDTF 1.2
  DMX break numbered 1. Fine offsets contribute to the maximum, virtual
  channels contribute no slots, and sparse offsets reserve the entire
  contiguous span. Selected modes with geometry references, unknown
  geometry, break overrides or duplicate physical offsets are outside the
  profile. Embedded lookup uses the exact root resource name in `GDTFSpec`
  and exact mode in `GDTFMode`.
  [GDTF 1.2 specification](https://gdtf-development.com/help/developers/gdtf_1_2/file-format-definition/index.html)
- The review reports unpaired objects, identity conflicts, duplicate UUIDs
  and field IDs, same-name records, and address changes. Overlap includes
  unpaired field records. Each reported overlapping row has an overlapping
  witness, so the report stays bounded even for a densely conflicting patch.
- Caps are 5,000 records per input, 128 MiB archive, 8 MiB scene XML,
  512 ZIP entries and 4 MiB each for input CSV and mapping. The reader rejects
  unsafe ZIP entries, DTD/entity declarations and formula-like prefixes in
  consumed label cells. GDTF is bounded to 16 MiB per archive, 64 MiB total
  embedded GDTF archives and 4 MiB per GDTF XML. The reader opens only the
  scene XML and requested fixture descriptions in memory.

Multi-break and multipatch fixtures, patched non-Fixture objects, world
coordinates and transforms, general GDTF validation, other venue CSV
formats, console import, show editing and device control are outside this
profile. The full workflows have synthetic coverage. Public BlenderDMX GDTF
files have been checked separately. A venue's exported CSV paired with its
own design MVR, and console interoperability, are still unverified.

## Build and verify

```sh
python -m pip install build pytest
python -m pytest -q
python -m build
python -m pip install --no-deps dist/agent_domain_lighting-0.1.0a3-py3-none-any.whl
```

The build produces the wheel and the source archive `dist/agent_domain_lighting-0.1.0a3.tar.gz`.
