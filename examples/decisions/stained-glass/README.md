# Keep a moved seam after a material limit fails

In the Alpha 9 synthetic trial, the seam moved from x = 60 mm to x = 80 mm. Reassigning the left piece to the already registered blue material let the new seam position pass the original limits. The ordinary SVG and DXF each measured 4,800 mm² for `left` and 1,200 mm² for `right`.

## Run the Alpha 9 example

With Alpha 10 installed, use the [current two-rectangle workflow](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/#workflows) or inspect the [Alpha 10 replay](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/material-limit/#replay). The historical script below checks for version `0.1.0a5` and stops when it sees `0.1.0a6`.

Use the installed Alpha 9 wheel for stained-glass `0.1.0a5`. The inputs are the repository's [tagged two-rectangle fixture](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/stained-glass/examples/two-rectangles.json) and explicit synthetic limits of `amber=4200` and `blue=6000` mm². Run [reproduce.py](reproduce.py) from the root of the central repository at `skills-v0.1.4`. Choose a fresh output directory.

```sh
adp-stained-glass --version
python -B -O examples/decisions/stained-glass/reproduce.py --fixture packages/stained-glass/examples/two-rectangles.json --out choice-trial
```

The script uses the console executable beside the active Python interpreter. Supply `--cli` with its absolute path if needed. It prints a JSON report and writes `panel.svg`, `panel.dxf` and a project store under the trial directory. [Observed public result](public-result.json)

Compare the parsed geometry, assignments and seam IDs between runs. The DXF digest identifies one exported file. Timestamps, generated identifiers and the order of class declarations can vary across exports.

## CLI sequence and expected replies

Run each command below after `adp-stained-glass --store choice-trial/store` for a separate manual trial. Replace the capitalised references with the indicated values from preceding JSON replies.

| Action | Command | Reply to check |
| --- | --- | --- |
| Initialise | `init --model packages/stained-glass/examples/two-rectangles.json --operation-id init` | `BASE = result.revision` |
| Move the seam | `move-seam --base BASE --seam seam-1 --x 80 --operation-id move` | `MOVED = result.candidate` |
| Check the requested limits | `validate --candidate MOVED --material-max amber=4200 --material-max blue=6000 --operation-id verify-move` | `BAD = result.validation`. Exit 0 reports a completed check. `result.valid` is false and `result.violations` records `MATERIAL_AREA_LIMIT` for amber, 4,800 against 4,200 mm². |
| Observe refusal | `commit --candidate MOVED --validation BAD --operation-id decline-invalid` | Exit 1, `VALIDATION_FAILED`. `status` still reports `BASE` as `result.head`. |
| Keep the edit and change the assignment | `reassign-material --base MOVED --piece left --material blue --operation-id reassign` | `REPAIRED = result.candidate`. `result.source_candidate` is `MOVED` and `result.base_revision` is `BASE`. |
| Obtain current validation | `validate --candidate REPAIRED --material-max amber=4200 --material-max blue=6000 --operation-id verify-repair` | `GOOD = result.validation`. `result.valid` is true. |
| Commit the repaired candidate | `commit --candidate REPAIRED --validation GOOD --operation-id commit-repair` | `FINAL = result.revision`. A separate check with `REPAIRED` and `BAD` returned `VALIDATION_MISMATCH`. |
| Read area | `area --ref FINAL` | `result.piece_areas_mm2` is left 4,800 and right 1,200. `result.material_areas_mm2` is amber 0 and blue 6,000. |
| Export ordinary SVG | `export --ref FINAL --format svg --operation-id export-svg` | Read `result.path` and compare its bytes with `result.sha256`. |
| Export ordinary DXF | `export --ref FINAL --format dxf --operation-id export-dxf` | Read `result.path` and compare its bytes with `result.sha256`. |

Use `inspect --ref MOVED` to confirm `result.objects.material_ids` includes blue. The trial explicitly authorises that assignment. If the caller has supplied another constraint or withheld permission to change material, request the needed input. Repeat the same caps on revalidation. Each call has its own `--material-max` values.

## What the files carry

| Format | Geometry and units | Identity stored in the file |
| --- | --- | --- |
| SVG | `width` and `height` in mm with a 100 × 60 `viewBox`. Two closed straight piece paths meet at x = 80. | Each piece `<path>` has an `id` and `data-material-id`. The `<metadata>` JSON has `shared_seams[]` with `id`, `left_piece`, `right_piece` and `points_mm`. This export represents the seam through the meeting boundaries and metadata. |
| DXF | `$INSUNITS=4`. Closed `LWPOLYLINE` entities on `SG_PIECE_OUTER` and an open seam polyline on `SG_SEAM` from (80, 0) to (80, 60). | `SGPROBE` XDATA has `piece_id` and `material_id` on each outer contour, and `id`, `left_piece` and `right_piece` on the seam entity. |

Both files resolve to `left → blue`, `right → blue` and seam `seam-1` between those two pieces. The script independently reads the contours and compares them against the known task coordinates, material mapping and seam incidences. Grouping the measured contours by assigned material gives `blue=6000`. Use `inspect --ref FINAL` for the registered material IDs and `area --ref FINAL` for the zero-area amber entry. Keep the store's validation and operation receipts alongside the drawings when approval history matters.

This trial covers two axis-aligned rectangles and one full-height vertical seam. It uses ordinary design exports and checks the original generated files. Generic CAD re-export may strip the application-specific fields. Third-party round trips, DXF cut guides, material suitability and physical fabrication are outside the check. The numerical limits represent this synthetic task.
