# Resize one quilt size around a fixed center panel

A 5×4 grid leaves three columns to split around a fixed two-column center panel. `propose-grid` rejects it with exit code `2`, `grid_invalid`, and `panel_not_centered` at `/sizes/0/grid`. The original revision remains current. A 6×4 grid leaves two columns on each side and can be proposed, validated, selected, and committed.

| Small quilt | 4×4 original | 6×4 committed |
| --- | ---: | ---: |
| Blocks in the cutting chart | 12 | 20 |
| Block-fabric strips | 3 | 5 |
| Strip length before purchase rounding | 19.5 in | 32.5 in |
| Fabric yardage expressed in inches | 22.5 in | 36 in |

Four blocks fit across 40 inches of usable fabric. Each strip uses 6½ inches, including the quarter-inch seam allowance on both edges. Purchasing in 4½-inch increments adds 3 inches before resizing and 3½ inches afterward. The large size, 16×12-inch center panel, fabric specifications, and previous revision are preserved. Repeating the rejected proposal or the successful commit with its original operation ID returns the same receipt.

Run from the repository root with Python 3.12:

```sh
python -I -S -B examples/decisions/quilting/reproduce.py
```

The script uses `tools/source_cli.py quilting` with the synthetic `packages/quilting/examples/valid-original.json` and verifies the exported cutting list in a fresh temporary directory. Its JSON output matches [the checked result](public-result.json). Use this route for a two-size rectangular block grid with a fixed center panel and quarter-inch seams. Scans, curved pieces, and fabric nesting require a different workflow. [Package inputs and limits](../../../packages/quilting/README.md)
