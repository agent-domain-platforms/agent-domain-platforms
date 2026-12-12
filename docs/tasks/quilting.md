# Audit quilt cutting tables and resize one quilt

Reconcile quilt assembly counts, cutting quantities and fabric purchases. Resize one size while preserving the central panel, seam allowance and other size.

## Check the inputs

- Structured rectangular quilt tables with two sizes, a fixed center panel and quarter-inch seams.
- Strip cuts with explicit fabric width and direction.
- Use another workflow if a pattern PDF or an image needs extraction or Curves, motif matching or a global fabric nesting solution are required.

## Try the example

Use a new Python 3.11+ virtual environment. From the [package directory](../../packages/quilting/README.md) of the checkout, run the following commands.

```sh
python -m pip install .
adp-quilting capabilities
adp-quilting audit examples/valid-original.json
adp-quilting audit examples/wrong-yardage.json
```

Compare the JSON valid flag for both tables. Use the paths in a failed audit to locate conflicting rows. Run the resize example to verify the other size is unchanged.

For a versioned installation, use the [release archives](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.7) and compare the archive digest with SHA256SUMS. Examples are included in the source distribution. Keep a single writer per local state file and reuse a request identifier only for the same operation and payload.
