---
name: stained-glass-panels
description: Scale a two-piece stained-glass panel, move its full-height vertical seam or reassign existing glass material. Use for rectangular geometry and material-area validation and SVG/DXF export in millimetres.
license: Apache-2.0
---

# Edit two-piece stained-glass panels

Check for structured JSON with explicit millimetres, two tiling rectangles, one full-height vertical seam and declared material IDs. Choose another workflow for generic SVG/DXF import, curves, nesting, cutting allowances or physical fabrication verification. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.3/packages/stained-glass/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/stained-glass/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.11 or newer (3.12 tested). If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent_domain_stained_glass-0.1.0a3-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS) and the expected digest `0f40cf18b8ad4cbfb23ef98e793c1a9499dba61955502fc02609b74d37daaa73`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-stained-glass capabilities`.

Inspect the local store and current revision. Choose a scale, seam or existing-material edit. Validate the exact candidate geometry and material areas before committing. Export the committed revision and independently inspect SVG or DXF units, geometry and material IDs. After interrupted delivery, query `status --operation-id ID` for `result.delivery.state` and the current path. Resolve the path issue and replay the exact export request and ID to restore the stored bytes.
