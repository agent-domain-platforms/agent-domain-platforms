# Check Sandy SVG scale before projector use

A synthetic Sandy SVG exported with `agent-domain-garment 0.1.0-alpha.4` from Alpha 9 contains a metric reference rectangle **100 mm wide by 50 mm high** in document space. Its root dimensions are `1538.02mm × 741.22mm` and its `viewBox` is `0 0 1538.02 741.22`. Both axes map one SVG unit to one document millimetre.

| File | Root width × height | viewBox width × height | Units per mm on each axis | Metric rectangle in document space |
| --- | --- | --- | --- | --- |
| Original export | 1538.02 × 741.22 mm | 1538.02 × 741.22 | 1 | 100 × 50 mm |
| ViewBox doubled | 1538.02 × 741.22 mm | 3076.04 × 1482.44 | 2 | 50 × 25 mm |

The metric path carries the `scalebox` and `metric` classes. Its corners span x = −50 to 50 and y = 430.67 to 480.67 SVG units. The counterexample changes only the root `viewBox`. Its aspect ratio, dimensions in mm and reference path coordinates stay the same. Each document length is the path's coordinate span multiplied by the viewport length in mm divided by the corresponding `viewBox` span. The independent XML measurement found the values in the table. The installed Sandy verifier passed the original and flagged `svg.scale_x` and `svg.scale_y` on the altered copy.

## Check the file in an editor

1. Open a copy of the SVG and set the editor's document units to mm. Compare the page size with the SVG root dimensions.
2. Select the built-in metric rectangle. Use geometric bounds or measure between its corners to check **100 mm across and 50 mm down**. Read both axes from the editor's measurement tools. A displayed zoom percentage describes the view.
3. If either dimension differs, check the document dimensions, `viewBox` and object transforms. Keep the original export and remeasure any edited or converted copy.

The public package checks SVG geometry produced by its supported Sandy profile. The altered copy was tested directly with the installed verifier. A separate on-surface measurement is needed before relying on a projector for cutting. This experiment covers document geometry. It did not test an editor, PDF conversion, projected size, or physical calibration.

[Measured values and verifier checks](verification.json)
