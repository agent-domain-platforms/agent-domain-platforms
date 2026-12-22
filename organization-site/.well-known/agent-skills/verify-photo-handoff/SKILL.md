---
name: verify-photo-handoff
description: Reconcile two customer photo selections against a JPEG-to-RAW map and verify a RAW and XMP handoff. Use when camera file numbers repeat, a client adds or withdraws selections, or a local delivery must be checked or safely retried.
license: Apache-2.0
---

# Verify a photo handoff

Use the published Photo Handoff `v0.1.0a1` wheel with Python 3.12 or newer in a separate environment. If installation is needed, use the approved local wheel or the pinned URL below.

```sh
python -m pip install --no-deps 'https://github.com/agent-domain-platforms/photo-handoff/releases/download/v0.1.0a1/agent_domain_photo-0.1.0a1-py3-none-any.whl#sha256=6d16e798d100ee4656b5aecbdac243f0ead1676258b9e72c138902e62c96be33'
adp-photo capabilities
```

Check the wheel against [SHA256SUMS](https://github.com/agent-domain-platforms/photo-handoff/releases/download/v0.1.0a1/SHA256SUMS). Use the [pinned capabilities](https://raw.githubusercontent.com/agent-domain-platforms/photo-handoff/b7b6117f70beee411a1e6e73bff29f944bd8a0c6/capabilities.json) for the released contract and the [pinned fixture generator](https://github.com/agent-domain-platforms/photo-handoff/blob/b7b6117f70beee411a1e6e73bff29f944bd8a0c6/examples/make_fixture.py) for synthetic inputs.

### Compare and review

Use a local source root and a separate workspace outside the source tree. Keep the originals and existing edits in place. Supply four UTF-8 CSVs with these headers and portable root-relative paths.

| Input | CSV header |
| --- | --- |
| Before and after, one CSV each | `session_id,selection_id` |
| Explicit JPEG–RAW mapping | `session_id,selection_id,asset_id,jpeg,raw` |
| XMP inventory, header only if empty | `session_id,asset_id,xmp` |

Use separate session IDs for cameras with overlapping file numbers. Reuse the same asset ID for old and new aliases when the mapping establishes they are the same photo.

1. Run `adp-photo --workspace WORK import --root SOURCE --before before.csv --after after.csv --mapping mapping.csv --xmp xmp.csv --operation-id IMPORT_ID`. Use the returned `source` in `propose --source SOURCE_REF --operation-id PROPOSE_ID` with the same workspace.
2. Review `delta.retained`, `added`, `withdrawn` and `unresolved`. Run `validate --candidate CANDIDATE_REF --operation-id VALIDATE_ID`. Report the changes and pending identifications before committing. Stop on invalid or stale evidence. Reimport corrected inputs and validate a fresh candidate.
3. After approval, run `commit --candidate CANDIDATE_REF --validation VALIDATION_REF --operation-id COMMIT_ID`. Add `--accept-unresolved` only when the user has approved proceeding with unresolved rows withheld.
4. Run `export --revision REVISION_REF --operation-id EXPORT_ID`, then `verify --revision REVISION_REF`. Keep `--workspace WORK` before every subcommand. Report the folder, verified media count and unresolved rows. Only confirmed additions and their listed XMP sidecars are copied. Withdrawn selections leave the source files and prior edits in place.

After an interruption, check `status --operation-id EXPORT_ID` and retry the same export with the same arguments and operation ID. Stop and report a verification mismatch or operation conflict before further delivery. A filename list alone needs a reviewed mapping first. This release works locally with opaque file bytes. It does not operate Lightroom or a gallery, identify photos from pixels, or validate RAW decoding.
