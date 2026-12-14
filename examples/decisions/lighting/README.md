# Find a DMX patch overlap hidden by an understated GDTF footprint

The same MVR and patch CSV passed the declared-width check but failed with GDTF checking enabled. The fixture at universe 1, slot 1 was listed as four slots wide. Its embedded `Tour8` mode reserves eight, so it overlaps the next fixture on slots **7–8**.

| Check | Footprints in universe 1 | Alpha 9 result |
| --- | --- | --- |
| Use the CSV widths | 1–4 and 7–14 | `valid: true`, 0 errors |
| Check embedded GDTF 1.2 | 1–8 and 7–14 | `valid: false`, width mismatch and overlap |
| Correct only the first width to 8 | 1–8 and 7–14 | `valid: false`, overlap remains |
| Also move the second fixture to start at slot 9 | 1–8 and 9–16 | `valid: true`, 0 errors |

The first two checks use the same `design-with-gdtf.mvr` and `field-understated.csv`. The only difference is whether `import-mvr` receives `--with-gdtf`. Slots 7–8 were the missed overlap in this fixture. False-warning rates on other files remain unmeasured.

For the checked conflict, `validate` returned a review successfully with `valid: false`. `commit` exited 2 and a retry with the same operation ID replayed that rejection. `status` and `verify-csv` confirmed that the earlier three-row handoff was preserved. The corrected candidate was validated and left uncommitted.

From the repository root, run with Python 3.12 and a fresh output directory on a local filesystem that supports hard links.

```sh
python -I -S -B examples/decisions/lighting/reproduce.py --out lighting-decision
```

The command uses the checkout's `tools/source_cli.py` and prints the comparison as JSON. Read `lighting-decision/declared-review.json`, `lighting-decision/gdtf-review.json`, `lighting-decision/width-corrected-review.json` and `lighting-decision/repaired-review.json` for candidate evidence. `lighting-decision/handoff.csv` is the retained baseline.

This offline example covers the default field CSV with synthetic MVR 1.6 single-break fixtures and a single physical GDTF break. Multipatch, geometry references, break overrides, and live console operations are outside scope. [Checked result](public-result.json) · [Package inputs and limits](../../../packages/lighting/README.md)
