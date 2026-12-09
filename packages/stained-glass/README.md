# Stained glass domain platform

A local CLI for external agents to inspect a structured glass-pattern model, propose an edit, validate that candidate, commit it, and export checked geometry. It does not establish whether glass can be cut, assembled safely, or manufactured successfully.

The release provides reusable state and stable references rather than a sequence of stateless drawing commands. It runs locally without a model provider, network service, GUI, or account. Its synthetic example is not a maker's production pattern.

## Platform goal

The intended platform lets external agents reuse domain objects and compose observation, partial edits, validation feedback, retries, and exports. The layers below distinguish that direction from what this alpha implements.

| Layer | Current alpha | Planned extension; not implemented |
| --- | --- | --- |
| Input adapters | Explicit JSON for the declared profile | PDF and source SVG/DXF adapters with unit, topology and conversion-loss diagnostics |
| Common domain objects | Panel, pieces, shared seam, material IDs, and revision/candidate references | Rich materials and a general `ShapeConstraint`/`Profile` model; today constraints are the fixed profile and caller-supplied area maxima |
| Edit, validate, material, export operations | Uniform scale, one vertical seam move, geometry checks, projected material area and checked SVG/DXF output | Curved boundaries, general local edits, piece split/merge, and maker-validated process profiles |
| State and receipts | Candidate-bound validation, optimistic commit, durable retry receipts and artifact freshness | Broader adapter and operation composition; no distributed collaboration promise |

Adding adapters or operations must preserve these shared objects, expose unsupported cases, and carry conversion/provenance information. An API or MCP wrapper alone is not the product goal. Agent discovery and autonomous tool selection have not been evaluated in this release.

## Current alpha profile

`two-rectilinear-pieces-mm-v1` accepts exactly two axis-aligned rectangles tiling one rectangular panel, one full-height vertical shared seam, and explicit millimeter units. General polygons, curves, holes, original PDF import, split/merge and physical process constraints are not supported. This small profile exercises the reusable state and validation contract; it is not evidence of general stained-glass file compatibility.

## Install and inspect capabilities

Use Python 3.11 or newer from this package directory. Install into a local environment:

```sh
python -m venv .venv
# Activate .venv/bin/activate on POSIX, or .venv\Scripts\Activate.ps1 in PowerShell.
python -m pip install -e .
adp-stained-glass capabilities
```

`capabilities` reports the installed version, operations, and supported profile without opening a store. Domain commands write machine-readable JSON to stdout. Successful operation values are under `.result`; errors use the top-level error envelope. `--help` prints human-readable help, and `--version` prints a small JSON name/version object rather than an operation receipt. Read the installed capability response before selecting the tool.

```text
adp-stained-glass [--store PATH] COMMAND

capabilities
init --model FILE --operation-id ID
inspect [--ref REV_OR_CAND]
scale --base REV --factor FLOAT --operation-id ID
move-seam --base REV --seam ID --x FLOAT --operation-id ID
validate --candidate ID [--material-max MATERIAL=AREA] --operation-id ID
commit --candidate ID --validation ID --operation-id ID
area --ref REV
export --ref REV --format svg|dxf --operation-id ID
status [--operation-id ID]
```

`--store` is required for stateful commands; `capabilities`, `--help` and `--version` do not require it. Use separate store directories for separate workflows. A revision is committed state; a candidate is a proposed model; validation is evidence bound to that candidate. IDs returned by `init`/`commit`, `scale`/`move-seam`, and `validate` are `.result.revision`, `.result.candidate`, and `.result.validation`, respectively. Export returns `.result.artifact` and `.result.path`.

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

**Reject a material overrun, then create a corrected candidate.** Start from the original model in a separate store. Moving the seam to x=80 mm makes amber area 4,800 mm², exceeding a caller-supplied maximum of 4,200 mm². Moving it to x=68 mm gives amber 4,080 mm² and blue 1,920 mm². The maximum is a synthetic acceptance condition, not a manufacturing standard or a stock-nesting calculation.

```python
store = "runtime-state/demo-material"
base = call(store, "init", "--model", "examples/two-rectangles.json",
            "--operation-id", "material-init")["revision"]
bad = call(store, "move-seam", "--base", base, "--seam", "seam-1",
           "--x", "80", "--operation-id", "material-edit-80")["candidate"]
failed = call(store, "validate", "--candidate", bad,
              "--material-max", "amber=4200",
              "--operation-id", "material-check-80")
assert not failed["valid"]
assert any(v["code"] == "MATERIAL_AREA_LIMIT" for v in failed["violations"])

# Failed validation leaves the committed base intact. Make a new candidate;
# do not reuse an operation ID for a changed request.
good = call(store, "move-seam", "--base", base, "--seam", "seam-1",
            "--x", "68", "--operation-id", "material-edit-68")["candidate"]
passed = call(store, "validate", "--candidate", good,
              "--material-max", "amber=4200",
              "--operation-id", "material-check-68")
assert passed["valid"]
revision = call(store, "commit", "--candidate", good,
                "--validation", passed["validation"],
                "--operation-id", "material-commit")["revision"]
assert call(store, "area", "--ref", revision)["material_areas_mm2"] == {
    "amber": 4080.0, "blue": 1920.0,
}
print(call(store, "export", "--ref", revision, "--format", "svg",
           "--operation-id", "material-export")["path"])
```

## State, retries, and stale results

Commit uses optimistic compare-and-swap: the candidate's base must still be the current committed revision. A competing successful commit makes that base stale. Read the current state and create and validate a new candidate; the engine does not merge edits automatically.

| Condition | Behavior |
| --- | --- |
| Same operation ID and same payload | Replays its recorded receipt without duplicating effects. |
| Same operation ID and changed payload | `OPERATION_ID_CONFLICT`; choose a new ID for a genuinely new request. |
| Validation belongs to another candidate | `VALIDATION_MISMATCH`. |
| Validation rejects the candidate | Commit returns `VALIDATION_FAILED`; the committed model remains intact. |
| Candidate base is no longer current | `STALE_BASE`; rebase by making a new candidate from the current revision. |
| New export request names an old committed revision | `STALE_REVISION`; existing artifacts are retained. |
| Unsupported model or edit profile | Explicit refusal; no automatic geometry repair. |

`status --operation-id ID` returns the exact previous envelope at `.result.receipt`, allowing recovery after a lost response. A replay describes the earlier operation, not necessarily the current state. `inspect` and `status` let the caller observe current state. Historical `area` results and artifact entries in `status` expose `current: false` when stale. An artifact already created for an older revision is preserved; retention is not a claim that it is current.

## Supported scope and limitations

- Input: the explicit two-rectangle JSON model illustrated by `examples/two-rectangles.json`; millimeter coordinates, piece/material identities, and one declared full-height vertical seam. Each ring has four vertices with implicit straight closure. Panel dimensions must be positive and at most 1,000,000 mm. Extra fields, holes, panel voids, general polygon layouts and arbitrary PDF/SVG/DXF artwork are outside this release's input profile.
- Edits: positive uniform scale, and relocation of the single shared vertical seam between exactly two axis-aligned rectangles with matching full side extents. Other seam topology or orientation is unsupported.
- Validation: the declared geometry, panel coverage, overlap, shared-boundary consistency, and optional per-material area maxima. No silent repair, inferred physical units, curve flattening, or physical cutting approval.
- Output: explicit-mm SVG straight closed paths, or millimeter DXF straight polylines, with the package's piece/material/seam metadata. A separate reader compares exported coordinates, dimensions, areas and declared metadata against the model. This is a serialization check, not compatibility certification for every CAD/CAM application.
- Exported labels are model semantics. Process instructions, fabrication tolerances, glass strength, kerf, foil allowance, stock nesting, costs, physical cutting results and material provenance are outside this scope. Material names in the example are synthetic labels.
- Storage is local. Stable references and retry receipts support agent composition; they do not provide distributed collaboration, automatic conflict merging, a general plugin runtime, or an agent benchmark result.

## Reproducible checks

From this package directory in the activated local environment:

```sh
python -m unittest discover -s tests -v
```

Build using the same activated package-local `.venv`, so no global tools are installed:

```sh
python -m pip install build
python -m build
```

These commands produce local build artifacts; they do not publish a package. Original release code, documentation and the synthetic fixture use Apache-2.0. Dependency licenses and local code provenance are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
