---
name: freesewing-sandy-pattern
description: Adjust waist, waist-to-floor length or 0/10 mm seam allowance for a FreeSewing Sandy skirt, then regenerate and validate the sandy-straight-v1 pattern for SVG and JSON export.
license: Apache-2.0
---

# Edit a FreeSewing Sandy skirt pattern

Check the tagged schema and measurement bounds for the natural waist, straight waistband, one half-circle panel and millimetre units. Use another workflow for arbitrary fitting, a different pattern or CAD/PDF/SVG import. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.3/packages/garment/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/garment/README.md) before choosing this platform. Preserve the user's tool choice.

Use Node.js 22 or newer (24 tested) with npm. Work inside the selected consumer npm project. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent-domain-garment-0.1.0-alpha.3.tgz). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS) and the expected digest `0d368ee61e1087a093267f02e721a532e13ef7223416866a7ec9c6e900773630`. Install the verified local file with `npm install --no-audit --no-fund <local-archive>`. Read `/result` from `npm exec --offline -- adp-garment capability` in the same project.

Inspect an intact schema-1 project through its original state file, or initialize from supported settings. Choose a supported edit, regenerate geometry and validate the exact candidate before committing. Inspect the resulting SVG, JSON and manifest. Only the state file can resume the project. After losing a response, query `status`, read `result.response.ok` and inspect current state before replaying the original ID and payload. An export receipt alone does not restore missing files.
