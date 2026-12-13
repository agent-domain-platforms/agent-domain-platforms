# Garment pattern operations for agents

## Workflows in 0.1.0-alpha.4

- Change a Sandy waistband to 40 or 50 mm while preserving waist and total length.
- **Experimental** — Check three explicit sizes together before exporting a pattern set.

Supported waistband settings or a complete table of three Sandy sizes in millimetres. See the [CLI examples and input constraints](../../packages/garment/README.md) before running. Choose another route for automatic size inference, unrestricted grading rules or arbitrary waistband heights.

## Original profile and earlier checks

Choose `adp-garment` to alter a supported half-circle skirt, validate the regenerated pieces, and export an auditable pattern revision. It fits tasks such as changing the waist, adjusting the waist-to-floor measurement, or preparing an export with no seam allowance while preserving the underlying seam geometry.

The platform direction is to combine drafting, alterations, grading, seam and notch checks, material constraints, layout, and format conversion over shared measurements, pieces, relationships, and revisions. Alpha.3 exposes one profile through a local JSON CLI. Regeneration calculates a full draft for the candidate.

## Check the input and the requested change

| Accept | Contract |
| --- | --- |
| New pattern | Complete `sandy-straight-v1` settings JSON with explicit millimetres. The profile uses a natural waist, straight waistband, and one half-circle skirt panel without gathering. |
| Existing project | A supported schema-1 state JSON from the CLI, with its saved revisions and receipts. |
| Edits | Waist 400–1600 mm, `waistToFloor` 900–1200 mm, or seam allowance of 0 or 10 mm. |
| Export | `pattern.json`, `pattern.svg`, and a `manifest.json` that identifies the committed revision and hashes the files. |

Ask for missing units or measurements before proceeding. Use another tool for arbitrary PDF, SVG, DXF, or Valentina pattern import, other skirt profiles, grading, full notch matching, or physical fit and print certification. See the [capability contract](../../packages/garment/capability.json) for all required fields and limits.

## Compose edits and recover by reference

Use `inspect` to read head, `edit` to create a candidate, `regenerate` to get its artifact, and `validate` to get evidence tied to that candidate and artifact. A passing check can authorize `commit`; `export` takes the resulting revision ID. Use that revision as the base for the next edit. The state file retains the candidate, revision, and operation receipts.

`ARTIFACT_STALE` and `VALIDATION_MISMATCH` leave the previous committed revision intact. Regenerate and validate the intended candidate with fresh operation IDs, then commit with its own passing evidence. Alpha.3 returns `INVALID_STATE` for a damaged committed revision record or a mismatched link to its candidate. Recover damaged committed state from a trusted backup. An exact retry of a recorded request returns its receipt. A changed payload under the same operation ID returns `OPERATION_ID_CONFLICT`.

Use the [tagged workflow examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/garment/README.md#workflow-1-edit-validate-commit-export) for command sequences, or the [tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/garment/examples/public-task.json) for a goal-based input.

## Install and see what was verified

Download the [alpha.3 npm archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent-domain-garment-0.1.0-alpha.3.tgz) and check it against the [release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/release-manifest.json) and [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS). In a consumer project with Node.js 22+ and npm:

```sh
npm install ./agent-domain-garment-0.1.0-alpha.3.tgz
npm exec --offline -- adp-garment capability
```

The public [verification report](../verification-alpha3.md) separates the [archive and install check](../alpha3-artifact-verification.json) from the [installed workflow](../alpha3-workflow-results.json). The latter continued a public alpha.2 state in alpha.3, changed the waist from 804 to 825 mm and waist-to-floor from 1080 to 1175 mm, then removed the 10 mm allowance. Independent SVG and JSON checks confirmed a 825 mm waistband connection, 587.5 mm nominal length, and removal of both allowance paths. Stale evidence and damaged committed settings were rejected. This is one supplied-package synthetic workflow. Independent discovery, voluntary selection, adoption, and physical fit remain unestablished.
