---
name: stained-glass-panels
description: Edit a two-piece stained-glass panel, validate material areas and export SVG/DXF design drawings. Derive a separate SVG cut guide with an explicit total gap at the shared straight seam while preserving the design revision.
license: Apache-2.0
---

# Edit two-piece stained-glass panels

Check for structured JSON with explicit millimetres, two tiling rectangles, one full-height vertical seam and declared material IDs. Choose another workflow for generic SVG/DXF import, curves, nesting, process-specific allowance recommendations, DXF cut guides or physical fabrication verification. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.5/packages/stained-glass/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.5/packages/stained-glass/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.11 or newer (3.12 tested). If this platform fits and installation is needed and authorized, download the [glass 0.1.0a4 release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.5/agent_domain_stained_glass-0.1.0a4-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.5/SHA256SUMS) and the expected digest `6301d84664eb999dc47c11d0fb87de25cc53589044f175f6d89f5f20866fa0f0`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-stained-glass capabilities`. The repository release is alpha.5; the glass package version is 0.1.0a4. Earlier glass 0.1.0a3 and Skill skills-v0.1.0 do not provide cut guides.

Inspect the local store and current revision. Choose a scale, seam or existing-material edit. Validate the exact candidate geometry and material areas before committing. Export the committed revision and independently inspect SVG or DXF units, geometry and material IDs. After interrupted delivery, query `status --operation-id ID` for `result.delivery.state` and the current path. Resolve the path issue and replay the exact export request and ID to restore the stored bytes.

## Derive a shared-seam cut guide

If the task supplies a total gap `G` in millimetres, confirm the installed capability lists `export-cut-guide`, then use `export-cut-guide --ref REV --gap-mm G --operation-id ID` on the current committed revision. Do not infer a suitable process gap when it is missing. Half of `G` is deducted from each facing edge. The original model, design area and ordinary SVG/DXF remain unchanged; the output is a separate `cut_guide` artifact with profile `straight-shared-seam-cut-guide-v1`, source revision/model hash, piece/material/seam identities, request parameters and verified SHA-256.

Require positive remaining piece widths and a representable positive clearance when `G > 0`. Explicit zero is allowed and remains distinct from a design export. `INVALID_CUT_GAP` and `CUT_GUIDE_PRECISION` require a corrected task value and a new operation ID. The same ID and normalized gap replay the original receipt; changed parameters conflict. A new export request for an old revision is rejected, while replay of a saved successful request may recover its historical file with `current:false`. Inspect freshness and delivery separately. [Runnable 2 mm example](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.5/packages/stained-glass/examples/cut-guide.py) demonstrates the digital geometry contract, not physical cutting suitability.
