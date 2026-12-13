# Update approved copy and an image, swap the cards, and recover from overflow

In the released synthetic example, a 100-character description exceeded the right card's text width. Replacing just that description with the approved fallback preserved the approved name, alternate PNG and card swap. The final PDF puts SKU-B on the left and SKU-A on the right.

## When this workflow fits

Use `fixed-card-a4@2` for version-1 structured product JSON with `SKU-A` followed by `SKU-B`, two fixed slots on one A4 page, and separately approved 700 × 300 RGB PNGs. The published [slot-swap fixture](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/examples/slot-swap-task.json) provides the exact preferred and fallback text, replacement name, alternate image ID, and approval condition. The built-in example registers and approves the existing synthetic PNGs. For custom data, register PNG bytes and hashes and use the SKU's `approved_assets` entry.

This workflow does not convert image formats or resize assets. Choose a different workflow for arbitrary SKU sets, arbitrary layouts, existing PDFs or InDesign sources. The checks here cover digital output for the supplied fixture. Print certification and external adoption were not measured.

## Try your own fixed cards

[Check the product JSON and approved images locally](fit.md) before creating a project. This checks input structure. The CLI renders the cards and decides whether their contents fit.

## Reproduce

Use the [tagged publishing setup](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/README.md#install-locally). This run used the Alpha 9 wheel for `0.1.0a5`, Python 3.12, Typst CLI 0.15.1 and the pinned Noto Sans KR font in `ADP_FONT_DIR`. Run in the same environment as the installed CLI so Python can use its existing PDF inspection dependencies. The script reads the tagged example, assets and independent test oracle from the package checkout.

Run from the root of the central repository at `skills-v0.1.4` with the [reproduction script](reproduce.py). Start with an unused output directory.

```sh
adp-publishing --version
python -B examples/decisions/publishing/reproduce.py --package packages/publishing --out trial-publishing-cards
```

The script writes `before.pdf`, `after.pdf` and `public-result.json` beneath the output directory. Its working database is temporary. The [recorded result](public-result.json) includes the expected fields, artifact hashes and checks. The command requires no network access after setup.

## Observed sequence and checks

| Stage | What to check | Observed result |
| --- | --- | --- |
| Inspect and stage | From `init --example`, inspect `approved_assets`. Use `reference.request_field` and `reference.id` to patch the approved name, image and preferred description, then swap the complete cards. | The original PDF was one A4 page with SKU-A left and SKU-B right. The edit candidate used the registered `sku-a-alt.png`. |
| Reject overflow | Validate the swapped candidate and read `diagnostics[].code`, `sku`, `field` and `slot_id`. A failing validation cannot authorize a commit. | `DESCRIPTION_OVERFLOW` identified `SKU-A.description` in `card-B`. The 100 W characters measured 790.2 pt against 198.425 pt available. Commit returned `VALIDATION_FAILED`. The head and re-exported revision 0 PDF were unchanged. |
| Repair and validate | Patch only the description from the failed swapped candidate using its candidate reference. Validate the repaired candidate. Check `passed`, `validation_policy`, `candidate_sha256`, `slot_assignments` and `artifact_id`. | The fallback passed `fixed-card-ink@1`. The name, alternate PNG and swap were still in the candidate. The committed head was still revision 0. |
| Commit and export | Submit the exact `candidate_id` and its passing `validation_id` to `commit`. Pass the committed `revision_id` to `export` and compare its `artifact_id` and `sha256` with the checked PDF. | Commit advanced to revision 1 once. An exact retry returned the saved receipt. The exported bytes matched the passing validation. A fresh export of revision 0 still matched the original bytes. |
| Read back the PDFs | Verify the actual slot text and compare decoded RGB samples with the original PNG assets. Check paint containment separately from the CLI's geometry evidence. | Both PDFs had one A4 page. Each passed checks for 10 text regions and 2 source images. SKU-B's glyphs and image retained their card-relative placement after a 95 mm shift. SKU-A retained its original price and specification. |

The final PDF SHA-256 was `d5bb96af580e3f8e968b720d877a3ab301ca6341f1ed43a59c829cc52b48d0a7`. It matched the published [Alpha 4 fixture result](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/main/docs/alpha4-consumer-results.md). The current run rechecked the same path with the Alpha 9 wheel. The independent reader uses PDF text extraction, 576 dpi field raster checks and decoded image pixels. Its raster comparison allows one sampling pixel, 0.125 pt. The product's glyph-coordinate allowance is 0.005 pt.
