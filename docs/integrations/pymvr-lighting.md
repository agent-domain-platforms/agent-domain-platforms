# Match an MVR design to a handoff CSV by UUID

Two fixtures in the [sample design](../../packages/lighting/examples/design.mvr) are both named Wash. This example opens the design with [pymvr](https://pypi.org/project/pymvr/) and matches the [handoff CSV](../../examples/verified/lighting/sample/handoff.csv) in reverse row order.

## Reproduce the check

Use a checkout of the main repository and a fresh Python virtual environment. From the repository root run the [example](../../integrations/pymvr-lighting/check.py).

```sh
python -m pip install pymvr==1.0.7
python integrations/pymvr-lighting/check.py
```

Expect `matched` to be 3, including both Wash fixtures and one Profile. Each UUID must appear exactly once with the expected name, layer and position UUID. Dropping a row, reusing a Wash UUID and changing the layer must give `invalid_handoffs_rejected` equal to 3.

## Scope

This offline example traverses layers and nested groups in one synthetic design. It checks fixture identity only. A field address may legitimately differ from the original design. Use the [lighting package](../../packages/lighting/README.md) to review patch changes, footprints and overlaps. The example sends no control data.
