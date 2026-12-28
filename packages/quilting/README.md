# Quilt pattern audit

The [quilting-patterns](https://github.com/agent-domain-platforms/quilting-patterns) source repository contains the Python 3.11+ package `agent-domain-quilting`. Its `adp-quilting` command reports in JSON whether assembly counts, cutting lists, and fabric purchase lengths agree for grids of identical rectangular blocks around a fixed rectangular center panel.

## Install

The GitHub prerelease `v0.1.0-alpha.10` includes Python package `agent-domain-quilting` version `0.1.0a3`. [Alpha 10 prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Python wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_quilting-0.1.0a3-py3-none-any.whl) · [Source archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_quilting-0.1.0a3.tar.gz) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

Match the wheel filename and package version to the manifest, then compare its SHA-256 with the manifest and `SHA256SUMS`. Stop if any value differs. Install the verified wheel in your virtual environment with `python -m pip install ./agent_domain_quilting-0.1.0a3-py3-none-any.whl`. Run `adp-quilting capabilities` from that environment and stop unless the JSON reports `package: "agent-domain-quilting"` and `version: "0.1.0a3"`.

For local development, run `python -m pip install .` from this package directory or install a wheel built from your checkout. Use `python -m pip install ".[pdf]"` for optional PDF review. The base CLI and Python API use the standard library. PDF review uses pypdf and runs offline after installation. The examples are included in the source distribution.

## Audit the tables

```sh
adp-quilting capabilities
adp-quilting audit examples/valid-original.json
adp-quilting audit examples/wrong-count.json
adp-quilting audit examples/wrong-yardage.json
adp-quilting audit examples/wrong-size.json
```

`audit` derives all three tables from the grid, panel, seams, and fabrics. Compare each finding's `path`, `size_id`, `expected`, and `observed` against the submitted row. Paths index the original JSON arrays starting at zero. A well-formed disagreement returns exit code 0 and `"valid": false`, so an automated caller can read the findings. Invalid arguments and unsupported input return exit code 2 and an `error` object on stdout.

## Compare usable fabric widths

From the package directory, run this example with the installed Alpha 10 CLI. The Alpha 9 wheel predates the comparison command.

```sh
adp-quilting compare-fabric-widths examples/valid-revised.json small blocks 272 271
```

The last two arguments are usable widths in integer eighth-inches. For 20 cuts measuring 8½ × 6½ inches and a 4½-inch buying increment, 34 inches yields 5 strips, 32½ consumed inches and 36 purchase inches. At 33⅞ inches, read 7 strips, 45½ consumed inches and 49½ purchase inches. The JSON reports both scenarios in input order. When a cut cannot fit across the width, that scenario has `feasible: false` and `findings`; the other scenario can still be evaluated. Invalid arguments and an unusable grid produce JSON errors with exit code 2.

The calculation derives cuts from the specified size's grid and fabric. Each piece group uses its own strips in the declared direction. The command reads the JSON and prints a report. You can repeat it with the same inputs without a store or operation ID. Use `audit` separately to check the pattern's published tables. The comparison assumes one continuous usable width per scenario and excludes rotation, nesting, offcut reuse, and physical fabric behavior.

A scenario that would emit an integer above 9,007,199,254,740,991 is reported as infeasible with `derived_integer_out_of_range`. Its `paths` identify the affected fields relative to that scenario. The other width is still evaluated.

### Use measured width for the same cutting list

From the package directory, use the published Alpha 10 CLI to compare the same 12 block cuts at two hypothetical usable widths:

```sh
adp-quilting compare-fabric-widths examples/valid-original.json small blocks 408 407
```

Enter the measured usable width after excluding selvage and any unusable edges. A nominal 51-inch width can have only 50⅞ inches available for cutting. The original pattern calls for 8 × 6 inch finished blocks. A ¼-inch seam on each edge gives 8½ × 6½ inch cuts. Six cuts fit across 51 inches, and five fit across 50⅞ inches.

| Usable width | Cuts per strip | Strips | `consumed_ticks` | `purchase_ticks` after rounding up |
| --- | ---: | ---: | ---: | ---: |
| 51 in (408 ticks) | 6 | 2 | 104 (13 in) | 108 (13½ in) |
| 50⅞ in (407 ticks) | 5 | 3 | 156 (19½ in) | 180 (22½ in) |

One tick is ⅛ inch. Both scenarios have `feasible: true`. Each purchase rounds up to the smallest multiple of 4½ inches that covers the consumed length. Confirm `feasible` before reading the lengths and counts. The comparison leaves the pattern, center panel and other size unchanged.

## Check cuts against fabric on hand

In a development checkout that declares `check-cut-stock` in `adp-quilting capabilities`, run this from the package directory:

```sh
adp-quilting check-cut-stock examples/cut-stock.json
```

One 18 × 21 inch sheet fits nine 5½-inch squares in a 3 × 3 grid. For ten requested pieces the report has `sufficient: false` and `shortfall: 1` even on exit 0. Two sheets of that type would cover the full requirement, or one more sheet would cover the shortfall.

Use integer eighth-inches and group identical sheets under unique stock IDs. Width and length are the actual measured dimensions before deducting `edge_trim` once per edge. Use zero if the measurements are already usable. Supply a seam-inclusive piece with `basis: "cut"`, or use `basis: "finished"` and give the per-edge `seam_allowance`. Use `fixed` for directional cuts. `uniform-quarter-turn` checks both orientations and uses the better regular grid on each sheet, keeping the given direction on a tie.

The report sums capacity across independent sheets. Each group's sheet estimates are alternatives for covering either the full requirement or the remaining shortfall. When a piece cannot fit, the group contributes zero capacity and both estimates are `null`. The calculation covers the declared grid and measurements and excludes mixed orientations or sizes on one sheet, arbitrary nesting, pooled scraps, and stretch. Invalid requests exit 2 with a JSON error. Pass `-` to read JSON from stdin. The command writes no state.

## Check measured block dimensions

Run this read-only check from the package directory with the installed Alpha 10 CLI. The Alpha 9 wheel predates this command.

```sh
adp-quilting check-trim examples/trim-measurements.json
```

Use integer eighth-inches throughout. Set `target.basis` to `finished` and provide `width`, `height`, and the per-edge `seam_allowance`. The command adds that allowance once on each opposing edge. For `basis: "trim"`, give the seam-inclusive width and height and omit the allowance. List each measured block once with a unique ID and both axes. Pass `-` as the file argument to read JSON from stdin.

The sample's 12-inch finished target and ¼-inch allowance give a 12½-inch trim target. A block measured at 10½ × 11 inches has shortfalls of 2 and 1½ inches. The report returns `measured` and `shortfall` per axis. A zero shortfall means the measurement equals or exceeds the target on that axis. Exit code 0 means the comparison ran. Ambiguous or invalid inputs return a JSON error with exit code 2. The check uses dimensions only. It leaves the input and stored revisions untouched.

In a development checkout whose capabilities list `check-trim.exact_option`, request an exact dimensional check:

```sh
adp-quilting check-trim --exact examples/trim-exact.json
```

Each block adds `excess` by axis in eighth-inches and `exact_match`, which is true only when both measured axes equal the seam-inclusive target. For example, a 16 × 12 inch finished rectangle with a ¼-inch allowance on each edge needs a 16½ × 12½ inch cut. One tick over still gives zero shortfall, but `exact_match` is false. Use explicitly measured width and height in the intended orientation. An exact match checks dimensions for retaining the whole rectangle. It does not infer rotation, prescribe cutting, or guarantee sewing or fabric fit. The default response is unchanged. The published Alpha 10 wheel does not have this option.

## Resize one size, then export

This shell example uses a new local SQLite file. Each receipt supplies a reference to the next command. A file argument of `-` reads UTF-8 JSON from stdin.

```sh
field() { python -c "import json,sys; print(json.load(sys.stdin)[sys.argv[1]])" "$1"; }
adp-quilting --store quilt.sqlite init examples/valid-original.json --operation-id init > init.json
base=$(field revision < init.json)
adp-quilting --store quilt.sqlite propose-grid "$base" small 6 4 --operation-id resize > candidate.json
candidate=$(field candidate < candidate.json)
adp-quilting --store quilt.sqlite validate "$candidate" --operation-id audit-resize > validation.json
validation=$(field validation < validation.json)
adp-quilting --store quilt.sqlite select "$candidate" "$validation" --operation-id select-resize
adp-quilting --store quilt.sqlite commit "$candidate" "$validation" --operation-id commit-resize > commit.json
revision=$(field revision < commit.json)
adp-quilting --store quilt.sqlite status commit-resize
adp-quilting --store quilt.sqlite export "$revision" --operation-id export-resize > kit.json
adp-quilting verify-export kit.json
```

`propose-grid BASE SIZE_ID COLUMNS ROWS --operation-id ID` generates the assembly, cutting and purchase tables for one size. Its `generation` record shows the before/after tables, pieces per strip, strip counts, fabric widths and purchase increments, seam allowance, and center panel. In the example the block count goes from 12 to 20 and the block fabric purchase from 22½ to 36 inches. A candidate must still pass validation and be selected before commit.

The Alpha 10 CLI includes alternatives in the centering error. The Alpha 9 wheel reports the centering error without previews.

Before proposing the valid 6×4 grid above, you can try `adp-quilting --store quilt.sqlite propose-grid "$base" small 5 4 --operation-id try-odd-grid`. Exit code 2 and `error.code: grid_invalid` indicate that the proposed grid cannot center the panel. Read `error.alternatives` for the nearest feasible narrower and wider grids at the requested row count, in that order when both exist. Each preview lists the block count, strip plan and rounded purchases in eighth-inches. In this example, 4×4 is the current grid and 6×4 previews 20 blocks and 36 inches of block fabric. If the row count prevents centering, the list is empty. A size or numeric limit can leave only one option.

The rejection records a receipt and leaves the candidate list, selection and committed revision intact. Replay the same request with its original operation ID to recover that receipt. To apply 6×4, submit it as a new proposal with a new operation ID on the current base, then follow the validation and commit sequence above. A preview marked `is_current_grid` already matches the committed size.

`propose-grid` checks that the stored base revision matches its content reference before it computes a candidate or alternatives. A missing, malformed or mismatched base record returns `base_integrity_error` with exit code 2. Inspect or restore the store before retrying. This error creates no candidate or receipt. Replaying a saved candidate or alternatives also checks the referenced base, including a historical base.

Use `propose "$base" examples/resize-small.json --operation-id manual-resize` with the same `--store` prefix if you have an independently authored replacement row. The commit records its parent, candidate, validation, and changed size. The shared panel, blocks, fabrics and seam allowance and the other size are preserved. Use `inspect [ref]` with the store to retrieve historical records or omit the reference to read the head.

Retry a request with the same operation ID and JSON payload to get its original result or rejection. Use a new ID for an altered request. A validation against an older base cannot be used after the head advances. An invalid candidate cannot enter the committed history.

The export contains the committed pattern and per-size assembly, cut, strip and purchase tables. `verify-export` reopens the JSON, recomputes the tables, and checks the revision and artifact content IDs. It checks internal consistency. Provenance from a specific local store can be checked by retrieving the artifact reference with `inspect`.

The same operations are available in Python through `from adp_quilting import audit, QuiltStore, review_pdf, verify_export`. Call `QuiltStore(path).run("init", "operation-id", pattern=pattern)` and pass the named references to later commands.

## Check a maximum finished width before widening the grid

From a source checkout that includes this example, use an environment with the quilting package installed, then run from the package directory:

```sh
python -B examples/check-symmetric-width.py examples/valid-original.json small 383
```

The final argument is an upper limit on **finished quilt width**, in integer eighth-inches. Starting with an audited 4 × 4 grid, the smallest wider symmetric grid keeps the panel and rows fixed and adds one block column to each side. It needs 384 ticks (48 inches). A cap of 383 ticks returns `over_cap`, exit 1 and `shortfall: 1`. A cap of 384 returns `within_cap` and exit 0. Invalid input exits 2.

This example only reads the pattern. `minimum_wider_grid` describes the geometric threshold. It does not save a proposal, change the center panel, calculate new fabric purchases, or approve a resize. A subsequent resize still requires its own validation.

## Check equal finished borders around an existing top

In a source checkout that contains this standalone example, run from the package directory with Python 3.11 or newer:

```sh
python -I -S -B examples/check-finished-border.py examples/finished-border.json
```

The example grows a 60 × 72 inch top to 76 × 89 inches. In the same fixed orientation, enter the finished width and height of both rectangles as integer eighth-inch ticks. The JSON reports `added` as 128 width ticks and 136 height ticks. The finished widths in `per_side` are 64 ticks (8 inches) on each side and 68 ticks (8½ inches) at the top and bottom.

A smaller target, an odd increase in ticks, or missing or ambiguous measurements require review and exit with code 2. This source example needs no installed package or store. It checks only finished dimensions and leaves the input untouched. The quilt CLI's grid resize changes a structured grid. Use this example to keep an existing rectangular top in place. It gives no cut dimensions, seam allowances, fabric purchase quantities, or construction approval.

## Check a directional scrap against one measured QST template

From the package directory in a checkout containing this standalone example, run `python -I -S -B examples/check-qst-template.py --demo`. Save the returned `input` object as `measurements.json` and run `python -I -S -B examples/check-qst-template.py measurements.json` with your measurements.

The synthetic Ohio Star has a 9-inch finished block and three equal cells per axis (72 and 24 eighth-inch ticks). Measure the paper template's enclosing rectangle with seams and extra margins already included. Measure the usable scrap in the same fixed print direction. The demo uses a 32 × 28 tick template. A 28 × 32 tick scrap gives `quarter_turn_only: true` and exits 2 for review. A fit in the original orientation gives `dimensional_candidate` only. This check does not draft triangles, derive seam allowances, match motifs, or guarantee cutting or sewing results.

## Review cuts from a text PDF

```sh
python -m pip install ".[pdf]"
adp-quilting review-pdf examples/cuts-pipe.pdf examples/valid-original.json > pipe-review.json
adp-quilting review-pdf examples/cuts-columns.pdf examples/valid-original.json > column-review.json
```

The pipe fixture starts with `Size | Piece | Fabric | Count | Width (in) | Length (in)`, with the size on each row. The fixed-column fixture starts each page with `Size: small` (or another exact size ID), then `Units: in`, then `Piece  Fabric  Count  Width  Length` across visually separate columns. Use one table per page and repeat its header on continuation pages. Size, piece and fabric IDs must match the pattern. Inches may be integers, decimals or fractions on the eighth-inch grid.

Each result includes the original PDF and reference-pattern fingerprints, a 1-based page and extracted line, raw row text, and the header for recognized tables. Extraction line numbers can include layout spacers. The pipe fixture matches four reference rows. The column fixture reports a wrong block count on page 1 and holds pages 3–5 for ambiguous size, units and header. Check `rows[].status`, `rows[].differences` and `missing_rows`; a successful command can return mismatches or held rows and always returns `requires_review: true`.

Compare the flagged row to the visible PDF and the reference cuts. After a person resolves the discrepancy, use an explicitly authored JSON input with `audit` or a replacement size with `propose` and `validate`. Review creates no candidate and writes neither a store nor the source PDF. Coverage is limited to upright unencrypted text PDFs up to 8 MiB and 32 pages. OCR, scanned or rotated tables, merged headers, and arbitrary PDF layouts are outside the profile.

## Profile and calculation

- Pattern data consists of `id`, `profile`, `units`, `seam_allowance`, a shared `block` and `panel`, `fabrics`, and two entries in `sizes`. Use the field names and integer units in [the original example](examples/valid-original.json).
- All lengths are integer eighth-inches. Width runs across the bolt and length runs along it. The quarter-inch seam allowance is `2` per edge. For a 40-inch usable bolt width use `320`, and for a one-eighth-yard purchase increment use `36`.
- The panel replaces a centered rectangle of whole grid cells with at least one block to each side. Block count is total grid cells minus the cells replaced by the panel. Cut dimensions add the fixed seam allowance on both sides of each axis.
- Each piece group has its own full-width strips. Divide usable width by cut width and round down to get pieces per strip. Round required strip count up, multiply by cut length, sum lengths by fabric, and round the sum up to the declared purchase increment. The purchase table is checked against that exact result. Sizes represent alternative builds with separate requirements.
- The revision workflow uses authored or generated structured tables. The profile covers quilt tops with whole-cloth rectangular blocks and a single rectangular panel. Quilting-tool import, rotated cuts, multi-piece blocks, curved cuts, print matching, shrinkage, scrap reuse, backing and binding are outside its scope. Physical cutting, sewing feasibility and compatibility with other quilting products have not been measured.

## Reproduce the checks

```sh
python -m pip install ".[test]" build
python -m pytest -q
python -m build
```

The JSON patterns and the two text PDFs are original synthetic fixtures. They are redistributable under Apache-2.0.
