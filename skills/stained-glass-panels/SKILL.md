---
name: stained-glass-panels
description: Check straight PDF paths, find a feasible vertical seam range for a two-rectangle stained-glass panel, or export a separate SVG cut guide with individual gaps for three strips.
license: Apache-2.0
---

# Check rectangular stained-glass panels and export cut guides

Use `seam-range` to find the nominal range for a vertical seam in a committed two-rectangle panel under supplied material-area caps, then validate the proposed move. Use `export-strip-cut-guide` to produce a separate SVG guide from a committed three-strip panel with both vertical seam IDs, a finite nonnegative total gap in mm for each seam and an operation ID. These planar gaps cannot establish whether glass of a given thickness fits a frame channel.

For 0.1.0a6, also consider these workflows.

- Inspect straight PDF paths for open ends, closed contours and scale discrepancies.
- Experimental — Split a rectangular piece vertically and track the resulting three pieces.

Check the reviewed README for the workflow-specific input format. The instructions below cover the original profile.

For the two-piece panel, check for structured JSON with explicit millimetres, two tiling rectangles, one full-height vertical seam and declared material IDs. Choose another workflow for generic SVG/DXF import, curves, nesting, process-specific allowance recommendations, DXF cut guides or physical fabrication verification. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/stained-glass/capability.json) and [reviewed README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/stained-glass/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.11 or newer (3.12 tested). If this platform fits and installation is needed and authorized, download the [glass 0.1.0a6 release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_stained_glass-0.1.0a6-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `08156f6e22e15cdaaad32702cf4966f021c595860ce6b76b3b84f0b2315af5d9`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-stained-glass capabilities`. Expect package `0.1.0a6` from repository release `v0.1.0-alpha.10`. Earlier glass 0.1.0a3 and Skill skills-v0.1.0 do not provide cut guides.

Inspect the local store and current revision. Choose a scale, seam or existing-material edit. Validate the exact candidate geometry and material areas before committing. Export the committed revision and independently inspect SVG or DXF units, geometry and material IDs. After interrupted delivery, query `status --operation-id ID` for `result.delivery.state` and the current path. Resolve the path issue and replay the exact export request and ID to restore the stored bytes.

## Keep a moved seam when a material limit fails

This route fits two axis-aligned rectangles, one full-height vertical seam and an explicitly authorised reassignment to an existing material. Run `move-seam` and inspect `result.valid` and `result.violations` from `validate`. A completed check can return exit 0 with `result.valid: false`. For a material-only failure, use `reassign-material --base MOVED_CANDIDATE --piece PIECE --material MATERIAL --operation-id ID` to retain the edit. Choose the material from `inspect` at `result.objects.material_ids`. Check `result.source_candidate`, repeat the same caller-supplied caps on the repaired candidate, and commit with that candidate's passing validation.

In the Alpha 9 synthetic example, moving `seam-1` from x = 60 to x = 80 mm gave amber 4,800 mm² against a 4,200 mm² limit. Changing `left` to the existing `blue` material kept the seam at x = 80. The repaired candidate passed with amber 0 and blue 6,000 mm². Independent readback of the ordinary SVG and DXF measured 4,800 mm² for `left` and 1,200 mm² for `right`.

Read SVG piece `path` attributes `id` and `data-material-id`, and JSON `metadata.shared_seams` for seam identity and incidence. Read DXF `SGPROBE` XDATA on `SG_PIECE_OUTER` and `SG_SEAM`, and check the vertices and `$INSUNITS`. These labels are application metadata. Compare them with `inspect --ref REV`; use `area --ref REV` for registered materials with zero assigned area. Keep the receipts when validation history matters. Third-party re-export, generic file import and fabrication approval are outside the checked scope.

## Derive a shared-seam cut guide

If the task supplies a total gap `G` in millimetres, confirm the installed capability lists `export-cut-guide`, then use `export-cut-guide --ref REV --gap-mm G --operation-id ID` on the current committed revision. Do not infer a suitable process gap when it is missing. Half of `G` is deducted from each facing edge. The original model, design area and ordinary SVG/DXF remain unchanged; the output is a separate `cut_guide` artifact with profile `straight-shared-seam-cut-guide-v1`, source revision/model hash, piece/material/seam identities, request parameters and verified SHA-256.

Require positive remaining piece widths and a representable positive clearance when `G > 0`. Explicit zero is allowed and remains distinct from a design export. `INVALID_CUT_GAP` and `CUT_GUIDE_PRECISION` require a corrected task value and a new operation ID. The same ID and normalized gap replay the original receipt; changed parameters conflict. A new export request for an old revision is rejected, while replay of a saved successful request may recover its historical file with `current:false`. Inspect freshness and delivery separately. [Runnable 2 mm example](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/stained-glass/examples/cut-guide.py) demonstrates the digital geometry contract, not physical cutting suitability.

Inspect a [checked example and sample files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/stained-glass) before installation if you need a concrete result. These files use synthetic inputs.

[Reproduce the checks and review the limits](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/skills-v0.1.4/examples/decisions/stained-glass/README.md).
