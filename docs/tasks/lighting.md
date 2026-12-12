# Compare an MVR lighting design with a venue patch CSV

Match stage fixtures by UUID or explicit mapping. Preserve design location references, use field addresses and block unresolved fixture or channel conflicts before CSV handoff.

## Check the inputs

- MVR 1.6 scene fixtures in the supported single-break profile.
- UTF-8 field CSV with field_id, uuid, name, universe, address and footprint, plus optional explicit mapping.
- Use another workflow if the task requires a physical transform merge, multipatch fixtures, extracting a GDTF footprint or live console control.

## Try the example

Use a new Python 3.11+ virtual environment. From the [package directory](../../packages/lighting/README.md) of the checkout, run the following commands.

```sh
python -m pip install .
adp-lighting capabilities
adp-lighting --store rig.sqlite import-mvr --file examples/design.mvr --operation-id design-1
adp-lighting --store rig.sqlite import-patch --file examples/field-ok.csv --operation-id patch-1
```

Pass the two revision IDs to `propose` with the example mapping. Run `validate` and check `valid` before committing. With `field-rejected.csv`, the check returns `ok: true` and `valid: false`. Review the six errors with [export-review and write-artifact](../../packages/lighting/README.md#reconcile-review-and-hand-off). Two address ranges overlap on channels 5 through 8 in universe 1.

For a valid candidate, verify the CSV against the committed revision and compare the layer and position of each fixture with the design.

For a versioned installation, use the [release archives](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.7) and compare the archive digest with SHA256SUMS. Examples are included in the source distribution. Keep a single writer per local state file and reuse a request identifier only for the same operation and payload.
