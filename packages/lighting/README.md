# Agent Domain Lighting

`agent-domain-lighting` compares a design MVR with a field patch CSV. It
uses the MVR's logical layer and position and the field table's universe,
start address and channel footprint. The resulting CSV is an offline handoff.

## Quick start

From this directory, using Python 3.11 or later:

```sh
python -m pip install .
adp-lighting capabilities
python examples/run_demo.py demo-output
```

The demo uses a fresh output directory and writes `review-ok.json`,
`handoff.csv`, `review-rejected.json` and `receipts.json`. The original
synthetic inputs are in `examples/`. Regenerate them with
`python examples/make_fixtures.py`.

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
- The review reports unpaired objects, identity conflicts, duplicate UUIDs
  and field IDs, same-name records, and address changes. Overlap includes
  unpaired field records. Each reported overlapping row has an overlapping
  witness, so the report stays bounded even for a densely conflicting patch.
- Caps are 5,000 records per input, 128 MiB archive, 8 MiB scene XML,
  512 ZIP entries and 4 MiB each for input CSV and mapping. The reader rejects
  unsafe ZIP entries, DTD/entity declarations and formula-like cell prefixes.
  Archive resources are never extracted or interpreted.

Multi-break and multipatch fixtures, patched non-Fixture objects, world
coordinates and transforms, GDTF footprints, vendor-specific CSV formats,
console import, show editing and device control are outside this profile.
The synthetic examples exercise the exchange structure. External vendor
exports, console import, and comparisons with other products have yet to
be verified.

## Build and verify

```sh
python -m pip install build pytest
python -m pytest -q
python -m build
python -m pip install --no-deps dist/agent_domain_lighting-0.1.0a1-py3-none-any.whl
```
