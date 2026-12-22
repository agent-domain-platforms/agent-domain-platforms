---
name: reconcile-gedcom-media
description: Check missing photos or swapped same-filename media after moving a GEDCOM 7 family tree. Compare person and event links, relative paths, and file digests against a trusted before-move baseline, then verify an approved repair in a new copy.
license: Apache-2.0
---

# Reconcile GEDCOM media after a move

Use Python 3.12 or later. When installation is needed and authorized, use an isolated environment and the published [v0.1.0a1 wheel](https://github.com/agent-domain-platforms/genealogy-media/releases/download/v0.1.0a1/agent_domain_genealogy-0.1.0a1-py3-none-any.whl). Verify the wheel against [SHA256SUMS](https://github.com/agent-domain-platforms/genealogy-media/releases/download/v0.1.0a1/SHA256SUMS) and the expected SHA-256 `5a006a6664cd1f8810db52f639e037ab05183e39f2b866aed94b2622893b6c54` before installing the local file with `python -m pip install --no-index --no-deps PATH_TO_WHEEL`. Confirm available commands with `adp-genealogy capabilities` from that environment. The source-preview `preflight` command belongs to a separate distribution.

## Check what arrived

Start with `adp-genealogy inspect --ged received/family.ged --media-root received`. Set `--media-root` to the local directory that the GEDCOM's relative media paths are based on. For `media/portrait.png`, point to the directory containing `media`. Review each file slot, paths, hashes, excluded entries, and its `attachments` record identifiers and tag paths. A file that is present can still contain the wrong bytes.

Use the sender's or custodian's trusted before-move baseline for comparison. If the trusted original GEDCOM and media are still available, capture `adp-genealogy baseline --ged original/family.ged --media-root original` as UTF-8 JSON from stdout. A baseline made from the received folder only describes what arrived. If original evidence is missing, use the inventory to report findings and leave identity and repair unresolved.

## Prepare, approve, and verify a repair

1. Use `import --ged` and `--media-root` on the received files. Pass its `revision` to `propose --revision` with `--baseline`. Use the same local `--store` outside the input and output folders and a distinct `--operation-id` for each mutating step. Read `plan` for the person/event attachment context, original path, expected digest, matching paths and unresolved reasons. If the baseline conflicts with the received tree's structure or IDs, stop and resolve the input mismatch. Leave missing or ambiguous evidence unresolved. To narrow a repair plan, repeat `--select SLOT` on `propose` for the permitted slots.
2. Run `validate --candidate` with the proposed ID. Review the findings and obtain explicit approval of the exact candidate when approval is still needed. Proceed only with `valid: true`. Use `commit --candidate CANDIDATE --validation VALIDATION --approve CANDIDATE`. Export its `revision` with `export --revision` and `--output` to a separate destination. Preserve both original inputs.
3. Run `verify --artifact` with the export's artifact ID and the same store. Summarize confirmed, repaired and unresolved links by person/event and relative path. A valid bundle can still report unresolved media. For validation and verification, exit 1 can carry findings and exit 2 indicates an error. Stop on a failed check. For uncertain mutations, read `status --operation-id ID --store FILE`, then retry the same request with the same ID or start a new reviewed request with a new ID if the inputs changed.

This release uses standalone UTF-8 GEDCOM 7 text, supported local relative paths, and stable record IDs. Its scope covers local file and relationship evidence. GEDZIP migration, remote file retrieval, Gramps database synchronization, thumbnail rendering, and third-party reimport verification require separate tools or checks.

[Released CLI contract](https://raw.githubusercontent.com/agent-domain-platforms/genealogy-media/f27be545baa2ca851a7d4d9115560a4d5831b940/capabilities.json) · [Pinned package guide](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/e0c9f3064580a10444c67069c8b7a80771e0f9d8/packages/genealogy/README.md) · [Pinned synthetic GEDCOM and media generator](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/e0c9f3064580a10444c67069c8b7a80771e0f9d8/packages/genealogy/examples/make_demo.py)
