The trial changes a synthetic panel from two pieces of 3,600 and 2,400 mm² to three pieces of 1,500, 2,100, and 2,400 mm², preserving the 6,000 mm² total and both material areas.

From the repository root, run the shared launcher.

```sh
python tools/try_workflow.py stained-glass --out trial-stained-glass
```

The trial uses Python 3.12, the matching installed stained-glass CLI, and the package fixture at `packages/stained-glass/examples/two-rectangles.json`. Use a fresh output directory. The runner verifies the committed geometry, then reads both exported files independently to check millimeter units, piece coordinates, areas, materials, and shared seams. It returns one JSON object and saves `panel.svg` and `panel.dxf` under the output directory.

This result covers the synthetic full-height vertical split of two rectangles. Curved geometry, source-pattern import, and physical fabrication are outside the trial.
