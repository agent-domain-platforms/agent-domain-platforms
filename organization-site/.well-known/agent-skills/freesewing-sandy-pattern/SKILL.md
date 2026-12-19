---
name: freesewing-sandy-pattern
description: Check a FreeSewing Sandy SVG reference box, update skirt measurements together, change a straight waistband or seam allowance, and validate single sizes or a three-size batch before SVG and JSON export.
license: Apache-2.0
---

# Edit a FreeSewing Sandy skirt pattern

Use `diagnose-scale` to check the 100 × 50 mm reference box in a Sandy SVG. Read `result.status` for the document scale. Check physical output separately. To change waist and waist-to-floor together, pass JSON containing just `waist` and `waistToFloor` in mm to `edit-measurements` for one `sandy-straight-v1` candidate, then regenerate, validate and commit before export.

The archived capability card has outdated availability labels for these commands. See the [Alpha 10 corrections](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/79feae671f895e42cacdcd5ae8c8775a80052f5f/docs/availability-alpha10.json) and check the installed CLI version.

For 0.1.0-alpha.5, also consider these workflows.

- Change a Sandy waistband to 40 or 50 mm while preserving waist and total length.
- Experimental — Check three explicit sizes together before exporting a pattern set.

## Choose the waist-and-length workflow

Initialize a new pattern with four numeric body measurements in millimetres, waist 400–1600, hips 400–2000, waistToFloor 900–1200, and waistToHips 100–400. Set seam allowance to 0 or 10 mm, and overlap to 0 or 0.03. Keep the synthetic fixture and any user input unchanged. An omitted finished waistband height uses Sandy’s automatic 40/50 mm selection.

In the checked Alpha 9 fixture, waist 760 → 800 mm and waistToFloor 1030 → 1160 mm produced a 580 mm nominal skirt. The final skirt stitching arc is 800.001747 mm in geometry JSON and 799.979228 mm in SVG, against an 800 mm waistband attachment. The measurements exclude the cut edge and waistband overlap. The two changes used successive single-field commits.

Check the tagged schema and measurement bounds for the natural waist, straight waistband, one half-circle panel and millimetre units. Use another workflow for arbitrary fitting, a different pattern or CAD/PDF/SVG import. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/garment/capability.json) and [reviewed README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/garment/README.md) before choosing this platform. Preserve the user's tool choice.

Use Node.js 22 or newer (24 tested) with npm. Work inside the selected consumer npm project. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent-domain-garment-0.1.0-alpha.5.tgz). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `e8f2de63226641d7d30febf693a0337e99db2ab0300c57ca26234988d0f521e6`. Install the verified local file with `npm install --no-audit --no-fund <local-archive>`. Read `/result` from `npm exec --offline -- adp-garment capability` in the same project.

## Edit, validate and recover

Use the original schema-1 state file or run init with a supported settings JSON. Inspect HEAD and run edit with the current --base, a --field (waist or waistToFloor), and a numeric --value. Use --state and a distinct --operation-id for each write.

Pass the candidate ID to regenerate. Send that candidate and its regenerated artifact ID to validate, then check result.passed. Commit with the same candidate and its returned validation ID. Inspect the new HEAD before editing the other field. Export the final revision to SVG, geometry JSON and its manifest.

On ARTIFACT_STALE, use the artifact for the target candidate. On VALIDATION_MISMATCH, validate the exact candidate and artifact. Both rejection codes were observed for prior-revision and other-candidate evidence. On REVISION_CONFLICT, inspect the current head and make a new candidate if the change is still needed.

If a response is lost, query status and read result.response.ok. The checked commit replay with the same operation ID and payload returned the same receipt and added no duplicate revision. OPERATION_ID_CONFLICT identifies a changed request under an existing ID. Use a new ID for a corrected request. Only the original state file resumes the project. An export receipt alone does not restore missing files.

For matching, use the assembled skirt stitching arc and the band from bottomLeft to buttonNotch. Check both SVG and JSON. Geometry checks cover the pinned profile and do not verify physical fit, fabric behavior or projector scale.

Inspect a [checked example and sample files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/garment) before installation if you need a concrete result. These files use synthetic inputs.

[Reproduce the checks and review the limits](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/skills-v0.1.4/examples/decisions/garment/README.md).
