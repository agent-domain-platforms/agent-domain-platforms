# Choose an Agent Skill by input

Choose the input you have before installing a tool. Each Skill describes one CLI and identifies the release it supports.

## Tabletop RPG campaigns

Use the [Tablebranch session guide](trpg-session-prep/SKILL.md) to plan for an absent player, rehearse a branch, check delivery records or move one Foundry journal text page after GM approval. Keep the campaign database and working files private. The guide covers offline text exchange only.

This [MIT-licensed guide](https://github.com/agent-domain-platforms/tablebranch/blob/5992a787c357f56175a33dc736e752efeca636f2/skills/trpg-session-prep/SKILL.md) targets [Tablebranch v0.2.0a1](https://github.com/agent-domain-platforms/tablebranch/releases/tag/v0.2.0a1). The independent project maintains its own [commands and sample inputs](https://agent-domain-platforms.github.io/tablebranch/agent.json).

## Independent releases

These three guides use the individual repositories’ `v0.1.0a1` wheels. Check the wheel digest and installed commands in each guide. The [source preview](../site/insight-workflows.json) has additional commands that require a separate installation.

| Skill | Use it when | Check before proceeding |
| --- | --- | --- |
| [check-scan-sequence](https://github.com/agent-domain-platforms/archive-scans/blob/cc7bec12684ff43ecb581c328bfb1b5680d06430/skills/check-scan-sequence/SKILL.md) `0.1.0a1` | A 40-page scan batch can still have one missing page and one duplicate. | Compare the page register and intake list. Use image digests to identify OCR affected by rescans. |
| [reconcile-gedcom-media](https://github.com/agent-domain-platforms/genealogy-media/blob/d1c888fb69d8e591b038795fff05a99e431a652c/skills/reconcile-gedcom-media/SKILL.md) `0.1.0a1` | Photos with the same filename may have changed places after a GEDCOM 7 migration. | Obtain a trusted baseline from before the move. Verify person and event links on the exported copy. |
| [verify-photo-handoff](https://github.com/agent-domain-platforms/photo-handoff/blob/1d981a7c2109bf267df0bf4ec7f2dff1ba9c999c/skills/verify-photo-handoff/SKILL.md) `0.1.0a1` | A client revises a selection and different cameras reused the same file numbers. | Use both selections and a JPEG-to-RAW map. Hold ambiguous rows and verify the RAW and XMP delivery. |

## Alpha 10

The eight guides below use the package versions in the [Alpha 10 bundle](../docs/verification-alpha10.md).

| Skill and package version | Inputs and limits | Workflow | Experimental workflow |
| --- | --- | --- | --- |
| [pdf-product-cards](pdf-product-cards/SKILL.md) `0.1.0a6` | [A4 product cards or tables](../docs/tasks/publishing.md). Card JSON and approved PNGs, or four-column tables. Compare ordered snapshots or move a saved row. Existing PDFs cannot be edited. | `plan-table-edits` | `move-row` |
| [wif-weaving](wif-weaving/SKILL.md) `0.1.0a6` | [Treadled WIF 1.1](../docs/tasks/weaving.md). Four or eight shafts. One shaft per warp end and one treadle per pick. Multi-shaft tie-ups work. Liftplans are unsupported. | `compare-edits` | `search --protect` |
| [freesewing-sandy-pattern](freesewing-sandy-pattern/SKILL.md) `0.1.0-alpha.5` | [Sandy skirt](../docs/tasks/garment.md). Use an exported Sandy SVG for the scale check. Update a saved straight-waistband pattern with waist and waist-to-floor measurements in mm. | `diagnose-scale` | `edit-measurements` |
| [ean13-label-editing](ean13-label-editing/SKILL.md) `0.1.0a5` | [Product labels](../docs/tasks/packaging.md). Use editable SVG and approval data for font proofs. The duplicate barcode check takes just two SKU approval JSON files. | `compare-font-sizes` | `audit-sku-ean13` |
| [stained-glass-panels](stained-glass-panels/SKILL.md) `0.1.0a6` | [Stained-glass panels](../docs/tasks/stained-glass.md). Use two rectangles and area limits for seam placement. Three strips need two explicit gaps for a guide. Frame fit is outside scope. | `seam-range` | `export-strip-cut-guide` |
| [quilt-cutting-list](quilt-cutting-list/SKILL.md) `0.1.0a3` | [Quilt pattern](../docs/tasks/quilting.md). Use a fixed-panel grid and a size ID. Supply row and column counts to resize, or two usable widths in integer eighth-inches to compare yardage. | `propose-grid` | `compare-fabric-widths` |
| [retime-srt-cuts](retime-srt-cuts/SKILL.md) `0.1.0a4` | [Korean and English subtitles](../docs/tasks/subtitles.md). Use paired SRTs and ordered source-time deletions. Short-cue warnings cover retained cues shortened by these edits. | `review` | `review --min-duration-ms` |
| [mvr-dmx-patch](mvr-dmx-patch/SKILL.md) `0.1.0a3` | [Stage lighting](../docs/tasks/lighting.md). Compare two default field CSV validations of one MVR design. Slot search reads a stored patch or validation and reserves nothing. | `compare-validations` | `suggest-free-slots` |

Read the [workflow index](../site/workflows.json) for required state, stop conditions and results to inspect. The experimental column follows the workflow index. A package can also group these commands under its general alpha status.

Use the [selection index](../site/selection.json) to match the Skill name, guide digest and installer digest. If a directory offers an older copy, [compare its file or installer hash](../docs/discovery.md#check-a-skill-from-a-directory) and check the installed CLI version before applying changes.
