# Match an MVR design to a handoff CSV by UUID

Two fixtures in the [sample design](../../packages/lighting/examples/design.mvr) are both named Wash. This example opens the design with [pymvr](https://pypi.org/project/pymvr/) and matches the [handoff CSV](../../examples/verified/lighting/sample/handoff.csv) in reverse row order.

## Reproduce the check

Use a checkout of the main repository and a fresh Python virtual environment. From the repository root run the [example](../../integrations/pymvr-lighting/check.py).

```sh
python -m pip install pymvr==1.0.7
python integrations/pymvr-lighting/check.py
```

Expect `matched` to be 3, including both Wash fixtures and one Profile. Each UUID must appear exactly once with the expected name, layer and position UUID. Dropping a row, reusing a Wash UUID and changing the layer must give `invalid_handoffs_rejected` equal to 3.

## Check the patch addresses separately

The example above reads a saved CSV. Matching UUIDs can miss an address change. In a separate synthetic run with CLI 0.1.0a3 and pymvr 1.0.7, the approved field patch moved `front-02` from address 25 to 30 in universe 1. A copy with address 31 still passed the identity check.

For a new export, compare the CSV with the committed patch. Use the original store and replace `REVISION` with the committed revision from the [lighting workflow](../../packages/lighting/README.md).

```sh
adp-lighting --store rig.sqlite verify-csv --revision REVISION --file handoff.csv
```

Continue only if the process exits with code 0 and the JSON field `ok` is `true`. The CLI accepted all three original rows. It rejected the copy with address 31 at row 3 with exit code 2 and preserved the committed revision and original file.

In the [task catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json), use `integration_example.fresh_export_check` for the separate command. Replace each placeholder with one argument and check both the exit status and the JSON value.

## Scope

This offline example traverses layers and nested groups in one synthetic design. It checks fixture identity only. A field address may legitimately differ from the original design. Use the [lighting package](../../packages/lighting/README.md) to review patch changes, footprints and overlaps. The example sends no control data.
