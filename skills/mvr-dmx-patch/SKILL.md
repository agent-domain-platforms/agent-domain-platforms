---
name: mvr-dmx-patch
description: Match MVR stage fixtures to a DMX patch CSV by UUID or explicit mapping, diagnose address overlaps, and verify an offline handoff. Use for single-break MVR 1.6 and supported field or Patch2PDF CSV inputs. Live console control, show-file editing, and physical transform merging are outside this workflow.
license: Apache-2.0
---

# Reconcile MVR and DMX patch data

Respect the user's tool choice. If they choose this CLI and installation is authorized and needed, use the [Alpha 10 wheel for 0.1.0a3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_lighting-0.1.0a3-py3-none-any.whl) and verify its digest against [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS). Use Python 3.11+ and a local output filesystem with hard-link support.

- **Field CSV:** Use `field_id,uuid,name,universe,address,footprint`. Map field IDs to MVR UUIDs explicitly when UUIDs are absent. Locations come from MVR and addresses from the field patch. Names are review hints.
- **Patch2PDF:** Use `import-patch --profile ma3-patch2pdf-v1`, explicit decimal FID-to-UUID mapping, and `import-mvr --with-gdtf`. Fixture types and modes must match. Embedded single-break GDTF 1.2 supplies footprints. For field CSV, `--with-gdtf` additionally detects understated footprints and hidden overlaps. Missing or unknown modes block commitment when GDTF checking is required or enabled.

Put one local `--store` before each workflow command. After `import-mvr` and `import-patch`, pass their `/revision` values to `propose` with `--mapping` if needed. For updates, use `status` `/head` as `--base`. Pass `/candidate` to `validate`. Exit 0 with `/ok` true means a review was recorded. Commit the same candidate with `/validation` only when `/valid` is true. Otherwise use `export-review` and `write-artifact`, then inspect `/report/issues` in the review JSON.

Recover an uncertain request with `status --operation-id` and read `/receipt`. Retry identical commands and payloads with the same operation ID and check `/replayed`. Use a new ID for changed inputs.

For an authorized handoff, pass `export-csv` `/artifact` to `write-artifact` and run `verify-csv`. The optional synthetic example verifies three rows and rejects a follow-up at universe 1, slots 5–8, while preserving the previous CSV.

[CLI contract](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/lighting/src/adp_lighting/capabilities.json) · [Package README](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/lighting/README.md) · [Optional example](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/lighting)
