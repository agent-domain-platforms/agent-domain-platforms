---
name: ean13-label-editing
description: Update approved Helvetica copy, position or size on one editable SVG label, then check the dieline safety margin, minimum text size and EAN-13 in the rendered PDF against an ApprovalSpec.
license: Apache-2.0
---

# Edit an EAN-13 SVG label

Check for one axis-aligned rounded rectangular dieline, editable Helvetica text, one existing EAN-13 region and an external ApprovalSpec v1 with the expected barcode. Choose another workflow for PDF-only artwork, outlined text, barcode or dieline edits, multiple panels or production approval. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.3/packages/packaging/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/packaging/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.12 or 3.13. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent_domain_packaging-0.1.0a3-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS) and the expected digest `c06c02e5081863d0fa012e6699a87fc69bbffcd65da59c43295b25a8002fb82e`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-packaging describe`.

Inspect the state and ApprovalSpec, choose approved edits, and export the candidate PDF before validating it. Read `result.status` and examine the rendered output. A zero exit code can accompany a failed or unknown validation. Commit only with passing evidence for the exact revision and PDF. Keep the job state directory and artifacts together. After a lost response, query `status --operation-id ID` and read the nested outcome. Replay the original export request to redeliver its recorded bytes if needed.
