# Stained glass domain platform

[stained-glass-design](https://github.com/agent-domain-platforms/stained-glass-design) is the domain source repository. Install the Python package `agent-domain-stained-glass` and run `adp-stained-glass` to propose a shared-seam move on a two-rectangle panel, validate it against material area limits, and export the committed design as checked SVG or DXF.

GitHub prerelease `v0.1.0-alpha.10` provides package version `0.1.0a6`. [GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_stained_glass-0.1.0a6-py3-none-any.whl) · [Source distribution](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_stained_glass-0.1.0a6.tar.gz) · [Manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

After installing the wheel, run `adp-stained-glass --version` in its virtual environment. Expect `name` to be `agent-domain-stained-glass` and `version` to be `0.1.0a6`. Confirm the same version in `result.version` from `adp-stained-glass capabilities`.

The Alpha 9 wheel predates `seam-range`. Alpha 10 includes both the seam range query and the three-strip cut guide. [Seam range example](#compare-a-seam-range-with-material-reassignment) · [Three-strip cut guide example](#export-a-three-strip-svg-cut-guide)

The CLI does not establish whether glass can be cut, assembled safely, or manufactured successfully.

The release provides reusable state and stable references rather than a sequence of stateless drawing commands. It runs locally without a model provider, network service, GUI, or account. Its synthetic example is not a maker's production pattern.

## Platform goal

The intended platform lets external agents reuse domain objects and compose observation, partial edits, validation feedback, retries, and exports. The layers below distinguish that direction from what this alpha implements.

| Layer | Alpha 10 | Planned extensions |
| --- | --- | --- |
| Input adapters | Explicit JSON for the declared profile and read-only straight-vector PDF inspection | PDF, SVG and DXF pattern import with unit, topology and conversion-loss diagnostics |
| Common domain objects | Panel, pieces, shared seam, a stable registry of material IDs, and revision/candidate references | Rich materials and a general `ShapeConstraint`/`Profile` model; today constraints are the fixed profile and caller-supplied area maxima |
| Edit, validate, material, export operations | Uniform scale, one vertical seam move, seam range queries, material reassignment, geometry checks, projected material area, checked SVG/DXF design output, SVG cut guides for two or three strips, and an experimental vertical split | Curved boundaries, general local edits, arbitrary splits and merges, and maker-validated process profiles |
| State and receipts | Candidate-bound validation, optimistic commit, durable retry receipts and artifact freshness | Broader adapter and operation composition; no distributed collaboration promise |

Adding adapters or operations must preserve these shared objects, expose unsupported cases, and carry conversion/provenance information. An API or MCP wrapper alone is not the product goal. Agent discovery and autonomous tool selection have not been evaluated in this release.

## Current alpha profile

`two-rectilinear-pieces-mm-v1` accepts exactly two axis-aligned rectangles tiling one rectangular panel, one full-height vertical shared seam, and explicit millimeter units. General polygons, curves, holes, native pattern import, merging and physical process constraints are outside this profile.

Alpha 2 introduced material reassignment from a committed revision or an existing candidate. An agent can retain an uncommitted seam edit, change one piece's assignment, obtain fresh validation, and commit the combined result once. The initial piece assignments register the available material IDs.

Alpha 3 adds delivery status and recovery to the same profile. An agent can check whether the output file matches its stored digest, find its current path, and replay the original export after resolving a delivery failure. The receipt and revision references stay the same. [Release notes](release-notes.md)

Python `0.1.0a4` adds `export-cut-guide`. It applies a caller-specified total gap at the shared seam and provides a verified SVG artifact alongside the original design outputs.

Python `0.1.0a5` adds a read-only straight-vector PDF report and an experimental split from a two-rectangle revision to a three-strip candidate. PDF measurements and editable project revisions use separate contracts.

## Install and inspect capabilities

Use Python 3.11 or newer. Download the wheel from the GitHub release and match its filename, size and package version to the release manifest. Compare its SHA-256 with both the manifest and `SHA256SUMS`. Stop before installing if any value differs. Run these commands from the directory containing the downloaded wheel.

```sh
python -m venv .venv
# Activate .venv/bin/activate on POSIX, or .venv\Scripts\Activate.ps1 in PowerShell.
python -m pip install ./agent_domain_stained_glass-0.1.0a6-py3-none-any.whl
adp-stained-glass --version
adp-stained-glass capabilities
```

`capabilities` reports the installed version, operations, and supported profile without opening a store. Domain commands write machine-readable JSON to stdout. Successful operation values are under `.result`; errors use the top-level error envelope. `--help` prints human-readable help, and `--version` prints a small JSON name/version object rather than an operation receipt. Read the installed capability response before selecting the tool.

```text
adp-stained-glass [--store PATH] COMMAND

capabilities
inspect-pdf --pdf FILE --page N --region-mm X0 Y0 X1 Y1 [--scale FACTOR] [--outline ID --reference-mm WIDTH HEIGHT]
inspect-linework --pdf FILE --page N --region-mm X0 Y0 X1 Y1 [--scale FACTOR] --near-mm MM
init --model FILE --operation-id ID
inspect [--ref REV_OR_CAND]
scale --base REV --factor FLOAT --operation-id ID
move-seam --base REV --seam ID --x FLOAT --operation-id ID
seam-range --base REV --seam ID --material-max MATERIAL=AREA [--material-max MATERIAL=AREA ...] [--target-x FLOAT]
split-piece --base REV --piece ID --x FLOAT --left-id ID --right-id ID --seam-id ID --operation-id ID
reassign-material --base REV_OR_CAND --piece ID --material ID --operation-id ID
validate --candidate ID [--material-max MATERIAL=AREA] --operation-id ID
commit --candidate ID --validation ID --operation-id ID
area --ref REV
export --ref REV --format svg|dxf --operation-id ID
export-cut-guide --ref REV --gap-mm G --operation-id ID
export-strip-cut-guide --ref REV --seam-gap SEAM=MM --seam-gap SEAM=MM --operation-id ID
status [--operation-id ID]
```

`--store` is required for stateful commands; `capabilities`, `--help` and `--version` do not require it. Use separate store directories for separate workflows. A revision is committed state; a candidate is a proposed model; validation is evidence bound to that candidate. IDs returned by `init`/`commit`, candidate-producing edits, and `validate` are `.result.revision`, `.result.candidate`, and `.result.validation`, respectively. Export returns `.result.artifact` and `.result.path`.

`reassign-material` returns `candidate`, `base_revision`, `model_hash`, `changed_pieces`, `operation`, and `source_candidate` under `.result`. Its operation record contains `command: reassign-material`, `piece`, `from_material`, and `to_material`. `source_candidate` is null when based on a revision and is the supplied candidate ID when composing with an earlier edit. `changed_pieces` describes this operation relative to its immediate source, not every prior change in the candidate chain. In both cases `base_revision` identifies the committed parent used for the eventual compare-and-swap. Inspect a reference to discover `objects.material_ids` and its `available_operations`; registered material IDs remain available even after their assigned area becomes zero. Only `reassign-material` accepts a candidate as `--base` in this version; `scale` and `move-seam` still require a current revision.

## Two composable workflows

Run these Python examples from this directory after activating the environment. They invoke the public CLI and consume returned references. Each workflow uses its own store; the operation IDs are unique within that workflow. The helper raises on command errors, while a completed validation can return `valid: false` as a successful diagnostic operation.

```python
import json
import subprocess

def call(store, *args):
    process = subprocess.run(
        ["adp-stained-glass", "--store", store, *args],
        text=True, capture_output=True, check=False,
    )
    receipt = json.loads(process.stdout)
    if process.returncode:
        raise RuntimeError(receipt)
    return receipt["result"]
```

**Scale, validate, commit, measure, export.** The example starts with a 100 × 60 mm panel, a vertical seam at x=60 mm, and two synthetic materials. Scaling by 0.75 gives a 75 × 45 mm panel: amber area 2,025 mm² and blue area 1,350 mm². These are coordinate-derived areas, excluding stock layout, waste, foil and solder.

```python
store = "runtime-state/demo-scale"
base = call(store, "init", "--model", "examples/two-rectangles.json",
            "--operation-id", "scale-init")["revision"]
candidate = call(store, "scale", "--base", base, "--factor", "0.75",
                 "--operation-id", "scale-edit")["candidate"]
validation = call(store, "validate", "--candidate", candidate,
                  "--operation-id", "scale-check")
assert validation["valid"]
revision = call(store, "commit", "--candidate", candidate,
                "--validation", validation["validation"],
                "--operation-id", "scale-commit")["revision"]
areas = call(store, "area", "--ref", revision)["material_areas_mm2"]
assert areas == {"amber": 2025.0, "blue": 1350.0}
for fmt in ("svg", "dxf"):
    artifact = call(store, "export", "--ref", revision, "--format", fmt,
                    "--operation-id", "scale-export-" + fmt)
    print(artifact["artifact"], artifact["path"])
```

**Keep the seam edit and change the material before one commit.** Start from the original model in a separate store. The required seam at x=80 mm makes amber area 4,800 mm², exceeding its maximum of 4,200 mm². Reassigning `left` to the already registered `blue` material retains that seam location and gives amber area 0 mm² and blue area 6,000 mm². Both original caps are supplied unchanged for validation. They are synthetic acceptance conditions, not manufacturing standards or stock-nesting calculations.

```python
store = "runtime-state/demo-material"
base = call(store, "init", "--model", "examples/two-rectangles.json",
            "--operation-id", "material-init")["revision"]
bad = call(store, "move-seam", "--base", base, "--seam", "seam-1",
           "--x", "80", "--operation-id", "material-edit-80")["candidate"]
failed = call(store, "validate", "--candidate", bad,
              "--material-max", "amber=4200", "--material-max", "blue=6000",
              "--operation-id", "material-check-80")
assert not failed["valid"]
assert any(v["code"] == "MATERIAL_AREA_LIMIT" for v in failed["violations"])

# Compose from the uncommitted candidate, retaining x=80 and the same parent.
reassigned = call(store, "reassign-material", "--base", bad, "--piece", "left",
                  "--material", "blue", "--operation-id", "material-reassign")
good = reassigned["candidate"]
assert reassigned["source_candidate"] == bad
assert reassigned["base_revision"] == base
assert reassigned["changed_pieces"] == ["left"]
assert reassigned["operation"] == {
    "command": "reassign-material", "piece": "left",
    "from_material": "amber", "to_material": "blue",
}
passed = call(store, "validate", "--candidate", good,
              "--material-max", "amber=4200", "--material-max", "blue=6000",
              "--operation-id", "material-check-reassigned")
assert passed["valid"]
revision = call(store, "commit", "--candidate", good,
                "--validation", passed["validation"],
                "--operation-id", "material-commit")["revision"]
assert call(store, "area", "--ref", revision)["material_areas_mm2"] == {
    "amber": 0.0, "blue": 6000.0,
}
for fmt in ("svg", "dxf"):
    print(call(store, "export", "--ref", revision, "--format", fmt,
               "--operation-id", "material-export-" + fmt)["path"])
```

The public [material recovery task](examples/material-recovery-task.md) contains the synthetic maker request and acceptance constraints without CLI commands, a prescribed order, or a suggested solution. It is a separate consumer task fixture; the walkthrough above is documentation, not a blinded agent evaluation. This README does not claim a new agent evaluation or fabrication result.

## Compare a seam range with material reassignment

`seam-range` reads the current committed two-rectangle revision and the seam ID. Supply at least one material cap in mm². An omitted cap leaves that material unrestricted. The query preserves the base's material assignments and takes an optional preferred x in mm strictly inside the panel. The default preference is the current seam. A historical base returns `STALE_BASE`. The query creates no candidate, validation receipt, or artifact and can be repeated without an operation ID.

Before calculation, the query checks that the revision ID matches the hash of the saved revision and that its model hash matches the saved model. Malformed revision JSON, missing model data or inconsistent hashes return `STORE_INTEGRITY_ERROR` and a nonzero exit. Use an intact copy of the project store if this occurs.

`result.nominal_range_mm` gives exact rational bounds as strings, using the decimal representations of the parsed inputs. An endpoint may be a fraction such as `211/3`. Read the accompanying inclusion flags. The panel edges are excluded because each rectangle needs positive width. If both pieces use one material, that material's area is constant across the range. A null range means the nominal constraints are infeasible.

`result.suggestion` contains a usable numeric `x_mm` when a probe within the interval passes the existing move and model checks. Probes try the target clamped to the interval, neighboring floating-point positions and the midpoint. A nonempty nominal interval can still yield a null suggestion, for example when the remaining width is too small for the editor. The nominal bounds exclude the point validator's numerical area tolerance. Treat the suggestion as a proposed position and validate the actual candidate with the same caps.

With the same synthetic 100 × 60 mm panel, target x=80 mm and caps of amber 4,200 mm² and blue 6,000 mm², the query returns `(0,70]` mm and suggests x=70 mm. That move keeps both material assignments and uses 4,200 mm² of amber and 1,800 mm² of blue. The point x=71 mm uses 4,260 mm² of amber and fails. If keeping x=80 mm is required and reassignment is permitted, the previous workflow keeps the seam and uses 6,000 mm² of blue.

```python
store = "runtime-state/demo-seam-range"
base = call(store, "init", "--model", "examples/two-rectangles.json",
            "--operation-id", "range-init")["revision"]
caps = ["--material-max", "amber=4200", "--material-max", "blue=6000"]
report = call(store, "seam-range", "--base", base, "--seam", "seam-1", "--target-x", "80", *caps)
suggestion = report["suggestion"]
if suggestion is None:
    raise ValueError(report["nominal_range_mm"])
candidate = call(store, "move-seam", "--base", report["base_revision"], "--seam", report["seam"],
                 "--x", str(suggestion["x_mm"]), "--operation-id", "range-move")["candidate"]
passed = call(store, "validate", "--candidate", candidate, *caps, "--operation-id", "range-check")
if not passed["valid"]:
    raise ValueError(passed["violations"])
revision = call(store, "commit", "--candidate", candidate, "--validation", passed["validation"],
                "--operation-id", "range-commit")["revision"]
```

These are projected design areas for one vertical seam. The query does not assess whether pieces fit on a stock sheet or can be fabricated.

### Compare options before approving a move

Run the [comparison example](examples/compare-seam-options.py) with a fresh store and a Python environment whose installed CLI lists `seam-range`. The synthetic panel is 120 × 50 mm with an original seam at x=61 mm. Compare a requested x=76 mm against amber and blue caps of 3,100 and 2,980 mm², respectively.

```sh
python examples/compare-seam-options.py glass-options-example
```

| Candidate | Amber / blue area (mm²) | Deficit (mm²) | Validation |
| --- | ---: | --- | --- |
| Keep x=76 mm and retain both materials | 3,800 / 2,200 | Amber 700 | Fails |
| Keep x=76 mm and reassign the left piece to blue | 0 / 6,000 | Blue 3,020 | Fails |
| Keep both materials and move to x=62 mm | 3,100 / 2,900 | None | Passes |

The suggested x=62 mm is inside the inclusive nominal interval [60.4, 62] mm. The example also stops on two separate responses. A null `nominal_range_mm` means the caps have no feasible nominal position. A nonempty interval with a null `suggestion` means the probes found no tested position. Read `suggestion.x_mm` only when the suggestion exists. The example validates each draft against the same original caps and leaves the original revision current. Commit a passing draft only after approval.

### Check why equal stock area can give different results

Run the [synthetic clearance comparison](examples/compare-stock-clearance.py) with an installed Alpha 10 CLI or a compatible source environment. Supply a fresh store path.

```sh
python examples/compare-stock-clearance.py glass-stock-example
```

The projected-area check passes for both stock choices. The 40 × 30 mm amber piece uses 1,200 mm² and each amber sheet has 1,680 mm². The example rereads the piece from the design SVG, centers its declared orientation on each sheet and checks the same placement against a symmetric inset on all four edges. It leaves the blue control at a 1 mm inset.

| Amber sheet | Usable dimensions at a 1 mm inset | Fixed-placement result |
| --- | --- | --- |
| 48 × 35 mm | 46 × 33 mm | Fits |
| 56 × 30 mm | 54 × 28 mm | 2 mm short on the 30 mm axis |

Both placements fit at zero inset. The 56 × 30 mm sheet already falls short by 0.02 mm at a 0.01 mm inset. On the 48 × 35 mm sheet the piece fits at 2.49 and 2.50 mm, with exact edge contact allowed, and falls short by 0.02 mm at 2.51 mm.

Use `projected_area.valid` for the CLI design check and the per-sheet `fits` values for this separate planar example. The package CLI accepts area caps and has no stock sheet or outer-edge inset input. Its seam-gap guide offsets facing pattern edges. The example uses one centered piece per rectangular sheet with no rotation. Physical cutting, stock defects and process clearances require separate checks.

## Export a shared-seam cut guide

Use version `0.1.0a4` or an installation whose `capabilities` lists `export-cut-guide`. Earlier `0.1.0a3` archives predate the command. Start with a current committed two-rectangle revision and provide a finite decimal total gap `G` in mm. The guide deducts `G/2` from each facing edge. With panel width `W` and seam at `s`, the valid range is `0 ≤ G < 2 × min(s, W−s)`. The gap is required. Explicit zero produces a separate guide and its two outlines coincide along the original seam. An input whose requested offset or remaining width vanishes at binary64 coordinate precision returns `CUT_GUIDE_PRECISION`. Use `INVALID_CUT_GAP` details to identify a geometric range error.

With the package installed, run the [synthetic example](examples/cut-guide.py) from the source distribution or package checkout. Supply a fresh store path.

```sh
python examples/cut-guide.py glass-guide-example
```

The sample commits the 100 × 60 mm input through `init` and requests a 2 mm total gap at the seam at x = 60 mm. The SVG paths run at x = 59 and 61 mm through the seam-facing edges. Their combined area is 5,880 mm² and the committed design area remains 6,000 mm². The guide follows the latest scale, seam position, and material assignment when its source revision has those edits committed. The gap is always in the physical mm of the requested revision.

The receipt and SVG metadata identify the source revision and model hash, seam, original piece and material IDs, and the guide profile `straight-shared-seam-cut-guide-v1`. The receipt includes `artifact_kind: cut_guide`, the file SHA-256 and the independent verification summary. `parameters.gap_mm` and `deduction_per_piece_mm` are decimal strings. The verification summary reports areas from the two actual contours and groups material area by assigned IDs. The design `area` operation and candidate material limits retain their original meaning.

The guide uses the same durable delivery contract as the design export. For example, replaying a successful `2` request as `2.0` with the same revision and operation ID returns the same receipt and can restore a deleted or changed file. A fresh operation ID for an old revision returns `STALE_REVISION`. Replaying an already successful old request can restore its stored bytes, and artifact inspection still reports `current: false`.

## Inspect a straight-vector PDF page and region

`inspect-pdf` reads a local PDF without a project store. Select a one-based page and give the region in millimeters from the bottom-left of its MediaBox, after applying the caller's scale factor. The default factor is 1. The report includes the PDF user-unit conversion, document digest, path coordinates and their source operation indexes. These are the PDF's document coordinates. Printer output requires separate measurement.

Run the [synthetic example](examples/pdf-preflight.py) from a source checkout or unpacked source distribution with `0.1.0a6` installed. Use a fresh directory.

```sh
python examples/pdf-preflight.py glass-pdf-example
adp-stained-glass inspect-pdf --pdf glass-pdf-example/synthetic-panel.pdf --page 1 --region-mm 0 0 110 70 --outline closed-1 --reference-mm 51 50.8
```

The example has two neighboring 50.8 × 50.8 mm outlines. The first outline's reference minus measured width is 0.2 mm. In another document, get the outline ID from the report before asking for a reference comparison.

`target.fit` reports `requires_piece_and_material_mapping` when the selected outlines match the geometry of two touching full-height rectangular strips. Use `outside_profile` for observed vector geometry outside that shape and `inconclusive` for unsupported content or reader warnings. The command reads explicit open and closed painted paths; it leaves open endpoints and nested shapes as drawn. Partial bounds at the region edge, painted curves, clipped paths and unread form objects can limit the report. Text and styling are outside the geometry check. Encrypted, rotated or differently cropped pages are refused. The input budget is 32 MiB and 100,000 operations on the selected page. Native import, OCR and fabrication checks are outside this operation.

## Inspect connections in straight PDF linework

Run the [synthetic example](examples/linework-pdf.py) from the package directory with its runtime dependencies and a CLI whose `capabilities` lists `inspect-linework`. Choose a new PDF filename.

```sh
python examples/linework-pdf.py glass-linework.pdf
adp-stained-glass inspect-linework --pdf glass-linework.pdf --page 1 --region-mm 0 0 60 44 --near-mm 0.5
```

The example returns one reverse-drawn duplicate spanning about 42.33 mm, one interior crossing and two unconnected endpoint observations for a single 0.353 mm gap. The frame and the lines that meet it at exact T junctions keep their original coordinates. Each finding references `segments[].id` and gives its location, with the shared span and length for overlaps or nearest point and distance for gaps. The segment records retain the PDF path IDs, operation indexes, original endpoints and lengths in scaled mm. Use `inspect-pdf` when the task is to compare the dimensions of a closed outline.

Read `result.assessment` to distinguish `clear`, `issues_found` and `inconclusive` after a successful CLI call. Use `source_findings` and `reader_warnings` to explain skipped content. An empty selection is also inconclusive. Exact endpoint contact, including an endpoint on another segment's interior, counts as connected. With `--near-mm 0`, unconnected ends are still reported and proximity tagging is disabled. A connected crossing represented by explicit vertices is accepted as drawn. Unconnected ends can be intentional and need review.

The command reads only the straight painted paths supported by the PDF preflight. It uses a selected region within 1,000,000 mm, at most 512 segments and at most 1,024 findings. No project store, path repair, SVG/DXF import, tracing from an image, or cutting assessment is performed. The distance threshold is for reporting in document coordinates.

## Split one rectangle into two strips

Run the [experimental split example](examples/split-piece.py) with a fresh store path.

```sh
python examples/split-piece.py glass-split-example
```

The example calls `split-piece` on the 100 × 60 mm model at x = 25 mm. The command returns a candidate with the retired parent piece ID, two caller-assigned child IDs, a new seam ID and the inherited material. The original seam's ID and coordinates stay attached to the adjacent child. The example repeats the request with the same operation ID, then validates, commits and exports the candidate. Expected piece areas are 1,500, 2,100 and 2,400 mm² with a total of 6,000 mm². A boundary or outside cut is rejected. Both child IDs must be new and distinct and the seam ID must be new within the seam list.

The committed `three-vertical-rectangles-mm-v1` profile supports area reporting, checked design SVG/DXF export, scale and material reassignment. Use `inspect` on the revision and its candidate for lineage. Direct three-strip initialization, further splitting, merging and seam movement are outside the experiment. Historical revisions and artifacts follow the existing freshness and replay rules.

## Export a three-strip SVG cut guide

With the Alpha 10 wheel installed, run `export-strip-cut-guide` on a current committed three-strip mm revision. Pass exactly one finite nonnegative total gap for each seam returned by `inspect`. Each facing edge moves inward by half that seam's gap. Use an explicit zero to leave a seam's edges in place. The guide preserves the source revision and ordinary SVG/DXF design outputs.

For the [split example](examples/split-piece.py) with the two seam IDs `seam-split` and `seam-1`, substitute the committed revision for `REV` and use its store.

```sh
adp-stained-glass --store glass-split-example export-strip-cut-guide --ref REV --seam-gap seam-split=2 --seam-gap seam-1=2 --operation-id two-gap-guide
```

The 100 × 60 mm source has seams at x=25 and x=60 mm. With two total gaps of 2 mm, the guide's facing edges run at 24/26 mm and 59/61 mm. The three paths cover 5,760 mm². The design area remains 6,000 mm². The SVG and receipt record `three-strip-cut-guide-v1`, the source revision and model hash, both seams, and the per-seam gaps. The `verification` result reports both measured gaps, piece areas and the total area.

Missing, duplicate or unknown seam IDs and gaps that leave a piece with zero or negative width return `INVALID_CUT_GAP`. Widths or positive offsets that disappear at binary64 precision return `CUT_GUIDE_PRECISION`. A new request uses the current revision. Replaying the same operation ID and equivalent arguments restores its verified bytes. Flag order and equivalent decimal spellings are interchangeable.

## State, retries, and stale results

Commit uses optimistic compare-and-swap: the candidate's base must still be the current committed revision. A competing successful commit makes that base stale. Read the current state and create and validate a new candidate; the engine does not merge edits automatically.

A candidate derived from another candidate retains the original committed parent. The parent candidate and its validation remain immutable; their validation does not authorize the new candidate. A material change requires fresh validation with the intended limits, even when geometry is unchanged. Limits are optional caller input for each `validate` call and are recorded with that validation; they are not silently inherited from an earlier validation or stored as an enforced global policy. Material area reports include registered but unused materials with zero area.

| Condition | Behavior |
| --- | --- |
| Same operation ID and same payload | Replays its recorded receipt without duplicating effects. |
| Same operation ID and changed payload | `OPERATION_ID_CONFLICT`; choose a new ID for a genuinely new request. |
| Validation belongs to another candidate | `VALIDATION_MISMATCH`. |
| Target material was not registered by the initial assignments | `UNKNOWN_MATERIAL`. |
| Referenced object or piece does not exist | `REFERENCE_NOT_FOUND`. |
| Reassignment requests the piece's current material | `EDIT_REJECTED`; this is a no-op, not a new candidate. |
| Validation rejects the candidate | Commit returns `VALIDATION_FAILED`; the committed model remains intact. |
| Candidate base is no longer current | `STALE_BASE`; rebase by making a new candidate from the current revision. |
| New export request names an old committed revision | `STALE_REVISION`; existing artifacts are retained. |
| Unsupported model or edit profile | Explicit refusal; no automatic geometry repair. |

`status --operation-id ID` returns the stored operation receipt at `.result.receipt`. An export saves its verified bytes and receipt before writing the output file. The receipt can therefore exist after an interrupted delivery. Export status also reports `.result.delivery.state`, and artifact inspection and listing report the same delivery state alongside revision freshness. `ready` means the file matched its recorded SHA-256 when checked. `missing`, `unavailable`, and `hash_mismatch` identify an output that needs attention. When an export returns `LOCAL_IO_ERROR` with `receipt_saved: true`, resolve the output-path issue and repeat the same request with the reported operation ID. Replay restores the stored bytes and returns the original receipt. An older artifact keeps `current: false` even if its file is ready, and historical `area` results remain separately marked as stale.

Status observes the file without changing it. It checks after the database transaction ends and uses nonblocking and no-follow open flags where the OS provides them. A symlink or other non-regular output reports `unavailable`. An exact export retry replaces a symlink at the output filename with the stored regular file, even when the link target has matching bytes. The link target stays untouched. If the store has been copied or moved, use `.result.delivery.path` from the operation status or artifact inspection for the current location. The immutable receipt keeps the absolute path from the original export.

## Supported scope and limitations

- Input: the explicit two-rectangle JSON model illustrated by `examples/two-rectangles.json`; millimeter coordinates, piece/material identities, and one declared full-height vertical seam. Each ring has four vertices with implicit straight closure. Panel dimensions must be positive and at most 1,000,000 mm. Extra fields, holes, panel voids, general polygon layouts and arbitrary PDF/SVG/DXF artwork are outside this release's input profile.
- Edits: positive uniform scale, relocation of the single shared vertical seam between exactly two axis-aligned rectangles with matching full side extents, and reassignment of one piece to a registered material. Reassignment preserves geometry and IDs and can extend a candidate while its committed parent is current. Other seam topology or orientation, new material registration, and generic candidate chaining are unsupported.
- Validation: the declared geometry, panel coverage, overlap, shared-boundary consistency, and optional per-material area maxima. No silent repair, inferred physical units, curve flattening, or physical cutting approval.
- Output: explicit-mm SVG straight closed paths, or millimeter DXF straight polylines, with the package's piece/material/seam metadata. A separate reader compares exported coordinates, dimensions, areas and declared metadata against the model. This is a serialization check, not compatibility certification for every CAD/CAM application.
- SVG cut guides cover one seam in a two-rectangle revision or both seams in a committed three-strip revision. The independent reader checks document coordinates, dimensions, gaps and areas against the request and original model. DXF cut guides, asymmetric deductions and fabrication require separate tooling.
- Exported labels are model semantics. Process instructions, fabrication tolerances, glass strength, kerf, foil allowance, stock nesting, costs, physical cutting results and material provenance are outside this scope. Material names in the example are synthetic labels.
- The persistent material registry and receipt history belong to the local store. A geometry export is not a complete portable copy of that store; an unassigned material may have no piece label in the exported geometry.
- Storage is local. Stable references and retry receipts support agent composition; they do not provide distributed collaboration, automatic conflict merging, a general plugin runtime, or an agent benchmark result.

## Reproducible checks

For a source checkout, run these commands from this package directory in an activated local environment.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

Build using the same activated package-local `.venv`, so no global tools are installed:

```sh
python -m pip install build
python -m build
```

Building version `0.1.0a6` writes `dist/agent_domain_stained_glass-0.1.0a6-py3-none-any.whl` and `dist/agent_domain_stained_glass-0.1.0a6.tar.gz` locally. Publication uses a separate release step.

Original release code, documentation and the synthetic fixture use Apache-2.0. Dependency licenses and local code provenance are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
