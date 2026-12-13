# Verify a WIF treadling edit

The synthetic draft changes warp end 3 from shaft 3 to 1 and pick 2 from treadle 2 to 4, passing the three-crossing float limit on both faces with both axes repeated.
The search rejects treadle 1 for pick 2 because warp end 4 would float continuously on the face.
The workflow writes a new WIF and two JSON reports, checks the drawdown independently, and confirms that exactly two numeric bytes changed while the source stayed intact.

From the central repository root, run `python tools/try_workflow.py weaving --out trial-weaving` once the shared runner is integrated.
The direct runner needs Python 3.12, the bundled `packages/weaving/examples/repeat-boundary.wif`, and an installed `adp-weaving` matching `packages/weaving`. Supply absolute paths and a new output directory with an existing parent.

```sh
python examples/verified/weaving/run.py --package "$(pwd)/packages/weaving" --out "$(pwd)/trial-weaving-direct" --cli /absolute/path/to/adp-weaving
```

This is a fixed four-shaft digital example. The CLI runs locally in a temporary SQLite workspace under the output directory. No physical weaving or loom control is involved.
