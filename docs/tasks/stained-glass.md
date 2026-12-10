# Move a stained-glass shared seam, check material area, and export SVG and DXF

Use `adp-stained-glass` to move the shared seam in a two-piece stained-glass pattern, check how much glass each material uses, and export the accepted panel with piece and material identities.

## Inputs and limits

The `two-rectilinear-pieces-mm-v1` profile accepts structured JSON in explicit millimetres. Two axis-aligned rectangles tile a rectangular panel along one full-height vertical seam, and material IDs are declared in the input. Supported edits are uniform scaling, moving the seam to an absolute x-coordinate, and assigning a piece to an existing material. Output includes projected areas and explicit-mm SVG and DXF. Choose another route for PDF or arbitrary SVG/DXF input, other panel shapes, curves, holes, new material registration, stock nesting, or fabrication checks.

## Compose and check the edit

Use `inspect` to obtain the current revision and IDs, then `move-seam` to propose the change. Use `validate` with the task’s material area limits. If the seam candidate exceeds a limit and the task permits a material change, apply `reassign-material` to that candidate so the seam edit carries forward. Revalidate with the same limits, commit using the new candidate’s passing evidence, and call `area` and `export` by committed revision. Both exports use the same panel state and stable piece and seam references.

The CLI connects rectangular geometry, material accounting, and SVG/DXF export. The caller can work with panel references without stitching separate format writers to a custom seam and material model.

## Install the public alpha.3 package

Use Python 3.11 or later in a local environment. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent_domain_stained_glass-0.1.0a3-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS)

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a3-py3-none-any.whl
adp-stained-glass capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.3/packages/stained-glass/capability.json) · [Tagged README and command examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/stained-glass/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/stained-glass/examples/material-recovery-task.md) · [Platform overview](../platforms/stained-glass.md)

## Public consumer evidence

A fresh consumer installed the alpha.3 wheel and completed one supplied synthetic panel task. Independent SVG and DXF parsing confirmed seam location, piece identities, tiling, and per-material areas. An exact export replay also recovered a deleted SVG. [Alpha.3 results](../alpha3-consumer-results.md#results)
