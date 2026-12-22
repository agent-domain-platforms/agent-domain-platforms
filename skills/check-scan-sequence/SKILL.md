---
name: check-scan-sequence
description: Check an archival scan batch against a trusted page list for missing, duplicate, mislabeled, or out-of-order pages. Use when asked to verify a scan sequence, approve identified rescans, or list existing OCR affected by image replacement.
license: Apache-2.0
---

# Check a scan sequence

Use the [Archive Scans v0.1.0a1 release](https://github.com/agent-domain-platforms/archive-scans/releases/tag/v0.1.0a1) with Python 3.12 or newer. In an isolated environment, install the [wheel](https://github.com/agent-domain-platforms/archive-scans/releases/download/v0.1.0a1/agent_domain_archives-0.1.0a1-py3-none-any.whl) using its pinned SHA-256. The release also provides [SHA256SUMS](https://github.com/agent-domain-platforms/archive-scans/releases/download/v0.1.0a1/SHA256SUMS).

```sh
python -m pip install --no-deps "https://github.com/agent-domain-platforms/archive-scans/releases/download/v0.1.0a1/agent_domain_archives-0.1.0a1-py3-none-any.whl#sha256=cadcf199977344924ca2563dfadcdd6b7eda3d40a346a585b0d0f04645e64232"
adp-archives capabilities
```

Check for domain `archive-scans` and profile `archive-scan-csv-v1`. Use the pinned [CLI contract](https://raw.githubusercontent.com/agent-domain-platforms/archive-scans/f475ab3910651c93589a862b242e391759de8814/capabilities.json), [input specification](https://github.com/agent-domain-platforms/archive-scans/blob/f475ab3910651c93589a862b242e391759de8814/README.md) and [40-page fixture generator](https://github.com/agent-domain-platforms/archive-scans/blob/f475ab3910651c93589a862b242e391759de8814/examples/make_fixture.py).

1. Keep the input read-only. Use a new local store outside the source, replacement, and delivery directories. Supply UTF-8 `expected.csv` (`page_id,kind`) in trusted physical order, `intake.csv` (`scan_id,page_id,kind,file`), and matching flat `scans/`. For OCR lineage, include `ocr.csv` (`page_id,image_sha256,file`) and its matching flat `ocr/` of UTF-8 text files.

   ```sh
   adp-archives --store state.sqlite import-batch --input source --operation-id intake
   adp-archives --store state.sqlite audit
   ```

2. Read `report.missing_page_ids`, `duplicate_claims`, `unexpected_scans`, and `kind_mismatches` even when counts agree. For sequence review, compare the intake row order of uniquely claimed, registered pages with the register restricted to those same IDs. Only interpret an order difference as an acquisition-order anomaly if the intake rows record acquisition order. The CLI normalizes approved output to register order. With no trusted register, report repeated claims and `needed_evidence` and hold approval.
3. Prepare a separate replacement directory with `intake.csv` and matching `scans/`. Supply fresh scan IDs for additions and exact `--remove` IDs for withdrawals. The fixture repair uses `--remove s13-extra --remove s22 --remove s30` and its generated `rework` directory. Replace the argument placeholders with the corresponding JSON references.

   ```text
   adp-archives --store state.sqlite propose --base <revision> --rework rework --remove s13-extra --remove s22 --remove s30 --operation-id repair
   adp-archives --store state.sqlite validate --candidate <candidate> --operation-id check
   adp-archives --store state.sqlite commit --candidate <candidate> --validation <validation> --operation-id approval
   adp-archives --store state.sqlite export --revision <committed-revision> --output delivery --operation-id deliver
   adp-archives --store state.sqlite verify-export --revision <committed-revision> --output delivery
   ```

4. Stop before commit unless `valid: true` and the specific repair is authorized. Reject stale evidence and leave the approved copy intact on errors. Use `status --operation-id <id>` with the same store to recover a successful receipt. Reuse an operation ID only for an identical request. Report the verified artifact and `ocr_rework_page_ids`. These IDs identify recorded OCR tied to replaced image bytes. Missing OCR is a separate condition.

The synthetic intake has 40 scans despite missing page `p12` and duplicate `p13`. The repair restores the foldout claim at `p30` using identical bytes and leaves only `p22` on the OCR rework list. The profile uses declared identities and byte hashes. Image reading, OCR generation or accuracy checks, and IIIF submission require other tools.
