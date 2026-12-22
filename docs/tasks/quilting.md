# Audit a quilt cutting list and fabric yardage by size

Reconcile quilt assembly counts, cutting quantities and fabric purchases. Resize one size while preserving the central panel, seam allowance and other size.

### Can the panel stay centered?

For a fixed center panel that replaces two columns of whole blocks, a five-column grid leaves three columns to divide between the sides. The CLI rejects that proposal before it changes either cutting chart. A six-column grid leaves two columns on each side.

The [worked resize example](../../examples/decisions/quilting/README.md) shows how the quilt yardage calculator rounds five strips to one yard of block fabric with quarter-inch seams. Run the [offline check](../../examples/decisions/quilting/reproduce.py) from the source root and compare its [result](../../examples/decisions/quilting/public-result.json).

## Workflows in 0.1.0a3

- Compare alternative column counts around a fixed center panel.
- **Experimental** - Compare cutting rows and purchase lengths at different usable fabric widths.
- Recalculate cuts, assembly counts and purchases from a new quilt grid.
- **Experimental** — Extract cutting rows from a text PDF with page and line evidence for review.

Choose a size and grid dimensions, or supply a supported text-based PDF cutting table for review. See the [CLI examples and input constraints](../../packages/quilting/README.md) before running. Choose another route for scanned images, OCR or automatic approval of uncertain quantities.

## Check the inputs

- Structured rectangular quilt tables with two sizes, a fixed center panel and quarter-inch seams.
- Strip cuts with explicit fabric width and direction.
- Use another workflow for scanned image extraction, curves, motif matching or global fabric nesting.

For the optional PDF reader, install the wheel with its PDF extra or run `python -m pip install ".[pdf]"` from the package directory.

Use the [alpha 10 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) for the wheel and matching source examples. Verify SHA256SUMS before installation. Keep a single writer per state file and reuse a request ID only for an identical operation.

<a id="usable-width"></a>

## How much fabric can I cut across?

Give `compare-fabric-widths` two measured usable widths in eighths of an inch. Exclude unusable edges before converting. Keep the same cutting list, grain direction and seam allowances in both scenarios. With 8½-inch cuts, a 34-inch width fits four cuts across. At 33⅞ inches only three fit.

Check `scenarios[].feasible` for each width even when the command exits successfully. For an infeasible width, report the finding and leave the purchase length unknown. For a feasible width, compare the strip count and the rounded `purchase_ticks` separately. Divide ticks by eight for inches. A change in usable width alone does not authorize resizing the center panel.

## Try the example

Check the cutting list and fabric yardage for two quilt sizes, then resize only the small one. Use Python 3.11+ in a virtual environment with `agent-domain-quilting 0.1.0a3` installed. Start in `packages/quilting` in the checkout. The quilt pattern uses JSON, rectangular blocks, a fixed center panel, quarter-inch seams, and an explicit usable fabric width and cut direction.

```sh
adp-quilting audit examples/valid-original.json
adp-quilting audit examples/wrong-yardage.json
```

Both commands exit with code 0. Read `valid` and `findings` to determine whether the audit passed. The original returns `valid: true`. The second returns `valid: false` at `/sizes/0/purchases/0/length`: the small size lists 18 inches of block fabric, but three 6½-inch strips round up to **22½ inches** in 4½-inch purchase increments.

In a POSIX shell, use a fresh writable SQLite file with one writer. Reuse an operation ID only for the same request.

```sh
base=$(adp-quilting --store quilt-demo.sqlite init examples/valid-original.json --operation-id init | python -c 'import json,sys; print(json.load(sys.stdin)["revision"])')
adp-quilting --store quilt-demo.sqlite propose-grid "$base" small 6 4 --operation-id resize
```

The small grid grows from **4×4 to 6×4**, with **12 → 20 blocks** and **22½ → 36 inches** of block fabric. The large size stays at 32 blocks and 54 inches. Follow the [package guide](../../packages/quilting/README.md#resize-one-size-then-export) to validate, select, commit, and verify the exported cutting list.
