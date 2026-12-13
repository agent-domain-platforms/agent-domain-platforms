---
name: freesewing-sandy-pattern
description: Adjust waist, waist-to-floor length or 0/10 mm seam allowance for a FreeSewing Sandy skirt, then regenerate and validate the sandy-straight-v1 pattern for SVG and JSON export. Change a Sandy waistband to 40 or 50 mm while preserving waist and total length. Check three explicit sizes together before exporting a pattern set.
license: Apache-2.0
---

# Edit a FreeSewing Sandy skirt pattern

For 0.1.0-alpha.4, also consider these workflows.

- Change a Sandy waistband to 40 or 50 mm while preserving waist and total length.
- Experimental — Check three explicit sizes together before exporting a pattern set.

Check the tagged README for the workflow-specific input format. The instructions below cover the original profile.

Check the tagged schema and measurement bounds for the natural waist, straight waistband, one half-circle panel and millimetre units. Use another workflow for arbitrary fitting, a different pattern or CAD/PDF/SVG import. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.9/packages/garment/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/garment/README.md) before choosing this platform. Preserve the user's tool choice.

Use Node.js 22 or newer (24 tested) with npm. Work inside the selected consumer npm project. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/agent-domain-garment-0.1.0-alpha.4.tgz). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/SHA256SUMS) and the expected digest `b6f5f251bb9f7f326dd6c0db11f348dc7f87643c1e53b6d86103cd0428bae4fd`. Install the verified local file with `npm install --no-audit --no-fund <local-archive>`. Read `/result` from `npm exec --offline -- adp-garment capability` in the same project.

Inspect an intact schema-1 project through its original state file, or initialize from supported settings. Choose a supported edit, regenerate geometry and validate the exact candidate before committing. Inspect the resulting SVG, JSON and manifest. Only the state file can resume the project. After losing a response, query `status`, read `result.response.ok` and inspect current state before replaying the original ID and payload. An export receipt alone does not restore missing files.

Inspect a [checked example and sample files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/garment) before installation if you need a concrete result. These files use synthetic inputs.
