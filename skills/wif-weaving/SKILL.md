---
name: wif-weaving
description: Edit four-shaft WIF 1.1 threading and treadling while preserving metadata, derive a drawdown and check finite or repeat-boundary floats.
license: Apache-2.0
---

# Edit four-shaft WIF drafts

Check for explicit four-shaft WIF 1.1, dense single assignments and an unambiguous shed direction. Choose another workflow for liftplans, other shaft counts, draft generation or loom control. Read the [tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.6/packages/weaving/src/agent_domain_weaving/capability.json) and [tagged README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.6/packages/weaving/README.md) before choosing this platform. Preserve the user's tool choice.

Use Python 3.10 or newer (3.12 tested). Export to an existing parent directory on a local filesystem that supports hard links. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.6/agent_domain_weaving-0.1.0a4-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.6/SHA256SUMS) and the expected digest `5b44644c0f97f2c3e21b5dc12bbe8ab5091ee0cee081cc6ea46e53792e6b337f`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-weaving capabilities`.

Inspect the draft and current head. Choose threading or treadling edits, derive the candidate drawdown, and apply the intended finite or repeating float policy. Validate evidence against the exact candidate before committing. Export the committed revision to a new file and independently check the edited tokens and preservation of surrounding WIF bytes. After an interrupted export, consult the tagged recovery instructions and retry the exact original arguments and ID. A damaged staging file requires a fresh operation ID.

Each axis needs a valid default color or a complete explicit color list. Omit a default only when every end or pick has a valid palette entry; do not infer missing colors. Supplied defaults are validated even with complete lists. The package is 0.1.0a4 in repository release alpha.6. A stored failed import from alpha3 retains its original receipt under the same operation ID; use a new ID to retry the now-supported input. All other WIF identity and structural requirements still apply.
