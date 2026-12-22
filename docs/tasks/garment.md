# Check Sandy waistband height and export three skirt sizes

Use `adp-garment` to resize a half-circle skirt with a straight waistband from body measurements. Change the waist or the waist-to-floor measurement, regenerate both pattern pieces, and compare the waistband-to-skirt seam relationship before exporting SVG and geometry JSON.

## Workflows in 0.1.0-alpha.5

- Measure the reference rectangle in a Sandy SVG in document millimetres.
- **Experimental** - Change waist and waist-to-floor measurements together in a single candidate.
- Change a Sandy waistband to 40 or 50 mm while preserving waist and total length.
- **Experimental** — Check three explicit sizes together before exporting a pattern set.

Supported waistband settings or a complete table of three Sandy sizes in millimetres. See the [CLI examples and input constraints](../../packages/garment/README.md) before running. Choose another route for automatic size inference, unrestricted grading rules or arbitrary waistband heights.

## Inputs and limits

The `sandy-straight-v1` profile accepts complete settings in millimetres and intact schema-1 project state from the CLI. It uses one half-circle skirt panel, a natural waist, and a straight waistband without gathering. Supported edits are waist from 400–1600 mm, `waistToFloor` from 900–1200 mm, and seam allowance of 0 or 10 mm. The settings also require hips, waist-to-hips, and an allowed waistband overlap ratio. Output includes `pattern.svg`, `pattern.json`, and a manifest with the committed revision and file hashes. Choose another route for existing PDF, SVG or CAD pattern import, other garment profiles, automatic grading from one size, or physical fit and print-scale certification.

<a id="sandy-reference"></a>

## Why does a 100 × 50 mm reference measure 50 × 25 mm?

Run `adp-garment diagnose-scale --svg pattern.svg` on the Sandy export. Read `result.status` even when `ok` is true. In two controlled examples, doubling both viewBox spans or halving the reference path coordinates produced the same `mismatch`. Compare the viewport, viewBox and reference path with a trusted original before attributing the change.

Both viewport dimensions must use mm. A scaling transform on a parent group can yield `indeterminate` with a null `result.measured_mm`. Read `result.reason` and stop. A `pass` establishes the reference size in the document. Check the printer or projector separately. To compare file bytes with a committed export, supply `--state` and `--revision` and read `result.reference.matches_export`.

## Compose and check the edit

Use `inspect` to obtain the base revision, `edit` to propose a change, `regenerate` to draft both pieces, and `validate` to check the generated geometry, including the waistband connection. Use the candidate’s own passing evidence to commit it and export by revision ID. If the artifact or evidence belongs to an older candidate, regenerate and validate the intended edit. Exact retries use the stored receipt.

The CLI connects FreeSewing Sandy drafting, profile-specific seam checks, and local revision tracking. The caller can work with settings and validation references without directly assembling the FreeSewing rendering and geometry calls.

## Install 0.1.0-alpha.5 from alpha 10

Use Node.js 22 or later and npm in a consumer project. Installing dependencies requires network access or a populated npm cache. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent-domain-garment-0.1.0-alpha.5.tgz) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

```sh
npm install ./agent-domain-garment-0.1.0-alpha.5.tgz
npm exec --offline -- adp-garment capability
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/garment/capability.json) · [Setup and command examples for this release](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/garment/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/garment/examples/public-task.json) · [Platform overview](../platforms/garment.md)

## Historical consumer evidence

A fresh consumer installed the alpha.3 npm archive and completed one supplied synthetic pattern task. It independently compared SVG seam geometry and JSON, checked the manifest, and confirmed rejection of stale references. [Alpha.3 results](../alpha3-consumer-results.md#results)
