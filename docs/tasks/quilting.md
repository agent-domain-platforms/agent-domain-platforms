# Resize a quilt grid and check cutting rows against a text PDF

Reconcile quilt assembly counts, cutting quantities and fabric purchases. Resize one size while preserving the central panel, seam allowance and other size.

## Workflows in 0.1.0a2

- Recalculate cuts, assembly counts and purchases from a new quilt grid.
- **Experimental** — Extract cutting rows from a text PDF with page and line evidence for review.

Selected size and grid dimensions or supported text-based PDF cutting tables. See the [CLI examples and input constraints](../../packages/quilting/README.md) before running. Choose another route for scanned images, OCR or automatic approval of uncertain quantities.

## Check the inputs

- Structured rectangular quilt tables with two sizes, a fixed center panel and quarter-inch seams.
- Strip cuts with explicit fabric width and direction.
- Use another workflow for scanned image extraction, curves, motif matching or global fabric nesting.

For the optional PDF reader, install the wheel with its PDF extra or run `python -m pip install ".[pdf]"` from the package directory.

## Try the example

Use a new Python 3.11+ virtual environment. From the [package directory](../../packages/quilting/README.md) of the checkout, run the following commands.

```sh
python -m pip install .
adp-quilting capabilities
adp-quilting audit examples/valid-original.json
adp-quilting audit examples/wrong-yardage.json
```

Both checks exit with code 0. Read `valid` before using the table. In the second example, `valid` is false. The first entry in `findings` points to the small quilt's block fabric purchase. It lists 144 eighths of an inch (18 inches), while the cuts require 180 (22½ inches) after rounding to the purchase increment.

Start the [resize workflow](../../packages/quilting/README.md#resize-one-size-then-export) from the valid table. Check the exported kit and compare the entire unchanged size with its original record.

For a versioned installation, use the [release archives](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9) and compare the archive digest with SHA256SUMS. Examples are included in the source distribution. Keep a single writer per local state file and reuse a request identifier only for the same operation and payload.
