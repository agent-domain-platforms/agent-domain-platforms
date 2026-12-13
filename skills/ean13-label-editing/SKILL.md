---
name: ean13-label-editing
description: Update approved Helvetica copy, position or size on one editable SVG label, then check the dieline safety margin, minimum text size and EAN-13 in the rendered PDF against an ApprovalSpec. Check left and right EAN-13 quiet zones in the rendered label PDF. Generate two SKU variants from one template and check each approval separately.
license: Apache-2.0
---

# Edit an EAN-13 SVG label

For 0.1.0a4, also consider these workflows.

- Check left and right EAN-13 quiet zones in the rendered label PDF.
- Experimental — Generate two SKU variants from one template and check each approval separately.

Check the tagged README for the workflow-specific input format. The instructions below cover the original profile.

Check for one axis-aligned rounded rectangular dieline, editable Helvetica text, one existing EAN-13 region and an external ApprovalSpec v1 with the expected barcode. Choose another workflow for PDF-only artwork, outlined text, arbitrary barcode or dieline edits, multiple panels or production approval. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.9/packages/packaging/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/packaging/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.12 or 3.13. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/agent_domain_packaging-0.1.0a4-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/SHA256SUMS) and the expected digest `7ce1dca166c6a621b1c354cf25c6f250497fe0d3b14c65b1ffd4d1485d0bd478`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-packaging describe`.

Inspect the state and ApprovalSpec, choose approved edits, and export the candidate PDF before validating it. Read `result.status` and examine the rendered output. A zero exit code can accompany a failed or unknown validation. Commit only with passing evidence for the exact revision and PDF. Keep the job state directory and artifacts together. After a lost response, query `status --operation-id ID` and read the nested outcome. Replay the original export request to redeliver its recorded bytes if needed.

Inspect a [checked example and sample files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/packaging) before installation if you need a concrete result. These files use synthetic inputs.
