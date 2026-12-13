The synthetic Sandy waistband increased from 40 to 50 mm, the skirt's radial length decreased from 475 to 465 mm, and the nominal length and waistband attachment stayed at 515 and 760 mm.

From the repository root, run the verified workflow with the shared runner:

```sh
python tools/try_workflow.py garment --out trial-garment
```

To run it directly, use Python 3.12, Node.js on PATH, an installed garment package, and a new output directory whose parent already exists. Supply absolute paths:

```sh
python examples/verified/garment/run.py --package "<installed-package-root>" --cli "<installed-package-root>/bin/adp-garment.mjs" --out "<new-output-directory>"
```

The script reads the package's existing synthetic `examples/sandy.json` and calls the installed CLI for initialization, edit, regeneration, validation, commit and both exports. It verifies the export hashes, measures named JSON geometry, and independently parses the SVG stitching reference paths to check the unfolded waist and the band and skirt dimensions. Successful stdout is one JSON object with artifact paths relative to `--out`. A failed check or existing output directory returns a nonzero exit.

The example covers the shipped Sandy profile and fixture. It verifies drafted geometry only. A generic SVG, actual sewing, material behavior and fit are outside its scope.
