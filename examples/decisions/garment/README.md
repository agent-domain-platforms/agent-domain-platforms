# Resize a Sandy waist and length with revision-bound checks

A synthetic Sandy pattern resized from **760 to 800 mm at the waist** and **1030 to 1160 mm waist-to-floor**. The final skirt stitching arc measured **800.001747 mm in JSON** and **799.979228 mm in SVG**. It joins the **800 mm waistband attachment**. The nominal skirt length changed from **515 to 580 mm**.

| Independent measurement | Before | After |
| --- | ---: | ---: |
| Skirt waist stitching arc, JSON | 760.001659 mm | 800.001747 mm |
| Skirt waist stitching arc, SVG | 760.010661 mm | 799.979228 mm |
| Waistband attachment | 760 mm | 800 mm |
| Nominal skirt length, including finished band | 515 mm | 580 mm |
| Radial skirt length / finished band height | 475 / 40 mm | 530 / 50 mm |

The geometry reader integrated the two inner cubic segments of the **stitching** path and doubled the result for the fold. The waistband attachment ends at `buttonNotch`, with the closure overlap beyond that point. The independent reader also verified both bundle hashes, dimensions and the 10 mm allowance geometry. The length edit crossed Sandy's automatic band-height boundary. Both body measurements were retained in the final revision through two single-field commits.

## Replay and refusal observed on the installed CLI

| Request | Result |
| --- | --- |
| Validate the length candidate with the preceding revision's artifact or a different candidate's artifact | `ok:false`, `ARTIFACT_STALE` |
| Commit the length candidate using the preceding revision's validation or a different candidate's validation | `ok:false`, `VALIDATION_MISMATCH` |
| Replay the successful length commit with the original operation ID and identical request | Same receipt and byte-identical state. The successful commit added one revision. |
| Reuse the commit ID with a different validation or commit the other candidate after HEAD changed | `OPERATION_ID_CONFLICT` or `REVISION_CONFLICT` |

The failed requests preserved the committed revisions and the original export. These are observed behaviors for the requests above. Replay returns the saved receipt. Use `status` and `inspect` to see the recorded outcome and current HEAD.

## Reproduce locally

Use Node.js 22+ and the installed `agent-domain-garment 0.1.0-alpha.4` from Alpha 9. Run from the folder containing [run.mjs](run.mjs). See the [recorded result](public-result.json). If the package is installed in a different project, substitute that project's absolute package path. Choose a new output directory.

```sh
node run.mjs --package "$PWD/node_modules/agent-domain-garment" --out "$PWD/choice-output"
```

The script copies the shipped synthetic input, drives the installed CLI, and uses the installed archive's independent Node geometry reader for JSON, SVG and the manifest. It writes the two bundles and a compact `public-result.json`. The `verification.json` transcript contains local command paths and should remain local. [Pinned package instructions and fixture](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/v0.1.0-alpha.9/packages/garment) · [Independent geometry reader](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/garment/test/geometry-oracle.mjs)

The checked profile is a single half-circle Sandy panel at the natural waist, with a straight waistband and millimetre inputs. Use another workflow for a different pattern or raw CAD/PDF/SVG import. The measurements establish digital geometry for this fixture. Fabric behavior, physical fit and external-agent adoption are outside the test.
