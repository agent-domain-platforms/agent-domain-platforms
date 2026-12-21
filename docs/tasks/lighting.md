# Compare an MVR lighting design with a DMX patch CSV

Match stage fixtures by UUID or explicit mapping. Preserve design location references, use field addresses and block unresolved fixture or channel conflicts before CSV handoff.

## Workflows in 0.1.0a3

- Compare two patch validations against one MVR design.
- **Experimental** - Find contiguous free DMX slots within one universe.
- Reconcile a grandMA3 Patch2PDF CSV with MVR fixtures using explicit mapping.
- **Experimental** — Read single-break GDTF mode footprints to detect understated DMX ranges and hidden overlaps.

For Patch2PDF input, supply explicit mappings with compatible MVR fixture types and modes. See the [CLI examples and input constraints](../../packages/lighting/README.md) before running. Choose another route for physical transform merging, multi-break or multi-patch fixtures, unsupported modes or live console control.

## Check the inputs

- MVR 1.6 scene fixtures in the supported single-break profile.
- UTF-8 field CSV with field_id, uuid, name, universe, address and footprint, plus optional explicit mapping.
- Use another workflow if the task requires a physical transform merge, multipatch fixtures, multi-break fixtures or live console control.

## Did moving the fixture resolve the overlap?

1. Decide where widths come from. The default field check uses declared CSV footprints. For a mode check, import the MVR with `--with-gdtf`. Verify that the embedded GDTF resource and selected single-break mode are supported. Resolve missing resources or modes before proceeding.
2. Validate the original and revised field CSVs against the same GDTF-checked design revision. Match all fixtures by UUID or explicit mapping. Use the default field profile for both validations.
3. Run `compare-validations` with the two stored validation IDs. Review both resolved and new overlaps. A successful comparison can describe an invalid revised patch. Check the revised validation before committing.

The separate pymvr example checks fixture identity and location in a saved handoff. To detect an address edit, run `verify-csv` with the original store and committed revision.

## Try the example

Install `agent-domain-lighting 0.1.0a3` in a Python 3.11+ virtual environment. Match the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) digest against `SHA256SUMS`. Start at the checkout or extracted source distribution root. Use a fresh output directory on a local filesystem with hard-link support.

```sh
cd packages/lighting
adp-lighting capabilities
python examples/run_demo.py demo-output
```

For an extracted package source distribution, start in its root and skip the `cd`.

The default workflow matches an MVR 1.6 single-break scene to a UTF-8 CSV by UUID or an explicit mapping. The CSV uses `field_id,uuid,name,universe,address,footprint`. Addresses are one-based DMX slots, and footprint counts contiguous slots. The demo writes a verified three-row `demo-output/handoff.csv`. The design layer and position are retained, and `front-02` moves from universe 1 slot 25 to slot 30.

Open `demo-output/review-rejected.json`. CSV records 2 and 3 overlap at universe 1 slots 5–8. The validation command exits 0 with `ok: true` and `valid: false` in `receipts.json`. Commit only with `valid: true`. The rejected update leaves the earlier handoff intact.

Use the [command sequence](../../packages/lighting/README.md#reconcile-review-and-hand-off) for your own files. Keep a single writer per state file and reuse operation IDs only for identical requests. The separate [Patch2PDF profile](../../packages/lighting/README.md#read-a-grandma3-patch2pdf-csv-directly) requires explicit mapping and matching embedded GDTF type and mode. [GDTF checking](../../packages/lighting/README.md#check-a-field-csv-against-gdtf) is optional for the default CSV. Multipatch, multiple breaks, physical transforms and console control are outside scope.
