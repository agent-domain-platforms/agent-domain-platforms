# Quilt cutting list and fabric yardage

The audit flags a purchase of 18 inches where 22½ are needed, then resizes the small quilt from 4×4 to 6×4, increasing its cutting list from 12 to 20 blocks and its fabric purchase from 22½ to 36 inches while preserving the large size.

From the central repository root, run with Python 3.12:

```sh
python tools/try_workflow.py quilting --out trial-quilting
```

The workflow uses the two bundled synthetic JSON patterns in `packages/quilting/examples/`, the installed `adp-quilting` CLI matching the version in `packages/quilting/pyproject.toml`, and a new writable output directory. Run `python -I -S -B tools/try_workflow.py quilting --plan` from the repository root to identify the package and archive before installation.

The runner checks the audit's `valid` and `findings` fields, then validates, selects, commits, and verifies the resized kit. Read `kit.json` for the confirmed cutting list and `audit-wrong-yardage.json` for the original discrepancy.

The example covers rectangular blocks, a fixed center panel, and quarter-inch seams. Use the [quilting package guide](../../../packages/quilting/README.md) for input requirements and additional workflows. This example uses structured JSON and does not require the optional PDF reader.
