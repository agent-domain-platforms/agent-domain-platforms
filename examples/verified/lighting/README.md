# Compare MVR fixtures with a DMX patch CSV

The example verifies a three-fixture handoff, then blocks a follow-up patch that overlaps at universe 1, slots 5–8, and verifies the preserved handoff again.

From the repository root after integration:

```sh
python tools/try_workflow.py lighting --out trial-lighting
```

The standalone runner uses Python 3.12, an installed `adp-lighting` CLI matching the version in `packages/lighting/pyproject.toml`, and a writable local filesystem with hard-link support. It reads the synthetic `design.mvr`, two field patch CSVs and `mapping.json` from `packages/lighting/examples/`. The default profile uses MVR 1.6 single-break fixtures, explicit UUID or field ID-to-UUID matches, and the CSV’s declared contiguous DMX footprints. It makes no console connection and uses no vendor files or GDTF checks.

The runner writes `handoff.csv` and both JSON reviews under the new output directory and prints one JSON result with relative artifact paths. The accepted patch uses two UUIDs and one explicit mapping. The rejected patch leaves the accepted revision and CSV intact.

For direct invocation use `examples/verified/lighting/run.py` with absolute paths for `--package` (the `packages/lighting` directory), `--cli` (the installed executable), and `--out` (a directory that does not yet exist). The parent of the output directory must exist.
