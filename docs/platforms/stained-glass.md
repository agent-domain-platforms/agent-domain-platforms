# Stained glass pattern editing for agents

## Workflows in 0.1.0a5

- Inspect straight PDF paths for open ends, closed contours and scale discrepancies.
- **Experimental** — Split a rectangular piece vertically and track the resulting three pieces.

Vector PDF page or area for inspection only, or a two-piece design for splitting. See the [CLI examples and input constraints](../../packages/stained-glass/README.md) before running. Choose another route for pDF-to-model conversion, unrestricted multi-piece editing or arbitrary SVG and DXF import.

## Original profile and earlier checks

Choose this platform when the task starts with a structured two-piece panel and asks you to resize it, move its shared seam, or reassign existing glass material before checking and exporting the result.

The platform is designed to let agents compose design, editing, material calculation, validation, and export over shared panel, piece, seam, material, and revision references. Glass package `0.1.0a4`, in the targeted repository alpha.5 release, retains the `two-rectilinear-pieces-mm-v1` input profile and adds the derived `straight-shared-seam-cut-guide-v1` output profile.

| Decision | Glass 0.1.0a4 contract |
| --- | --- |
| Input | Structured JSON in millimeters. Two axis-aligned rectangular pieces tile a rectangular panel, with one full-height vertical shared seam. The input declares piece IDs and their initial material assignments. |
| Operations | Scale the whole panel uniformly, move the seam to an absolute x-coordinate, change one piece to a registered material, and check geometry and projected area limits. |
| Output | JSON state and validation results, projected area by piece and material, explicit-mm SVG/DXF design output, and a separate verified SVG shared-seam cut guide with piece and material identities. |
| Choose another route | PDF and arbitrary SVG or DXF source files, curves, holes, voids, general polygons, more than two pieces, or a request to register new materials. Stock layout, process-specific gap recommendations, DXF cut guides and physical fabrication assessment need a different workflow. |

## Compose a change and recover from a failure

Use `inspect` to obtain the current revision and object IDs. `move-seam` creates a candidate from that revision. If validation reports `MATERIAL_AREA_LIMIT`, the prior revision stays committed. When the task permits a material change, use `reassign-material` with the candidate ID to retain the seam edit and create a revised candidate. Validate it with the same applicable limits. Commit using the passing validation for that exact candidate, then call `area` or `export` with the new revision. If the base has become stale, inspect the current revision before proposing another edit. [Tagged practice task and input](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/stained-glass/examples/material-recovery-task.md) · [Tagged CLI walkthroughs](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/stained-glass/README.md#two-composable-workflows)

For an interrupted or altered export, `status --operation-id ID` returns the immutable receipt and a separate observation of the file. Read `.result.delivery.state` to distinguish `ready`, `missing`, `unavailable`, and `hash_mismatch`. Use `.result.delivery.path` for the current file location, including after moving the store. If the export has a saved successful receipt, resolve any path obstruction and replay its exact export request with the same operation ID to restore the stored bytes. A historical artifact can be ready on disk while its revision is no longer current.

## Derive and recover a separate cut guide

`export-cut-guide --ref REV --gap-mm G --operation-id ID` deducts half the explicit total gap from each facing edge without changing the committed model or its design-area report. It independently reads the SVG against the source revision and request, stores a separate artifact and supports durable receipt and delivery recovery. Zero-gap guides remain distinct from design SVGs. The gap must preserve positive piece widths and any positive clearance at coordinate precision. The platform does not determine a correct allowance for copper foil, lead came, tools or a particular fabrication process. [Guide example and command contract](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.5/packages/stained-glass/README.md)

## Install and verify the release

Use Python 3.11 or later. Download the wheel and compare its size and SHA-256 with the release's `release-manifest.json` and `SHA256SUMS` before installing. Run these commands in an activated local environment from the download directory. After installation, the JSON CLI runs locally without an account or API key. [Targeted alpha.5 release and checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.5) · [Alpha.5 verification](../verification-alpha5.md)

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a4-py3-none-any.whl
adp-stained-glass --version
adp-stained-glass capabilities
```

The historical alpha.3 public wheel's installed capability response matched its tagged contract. A separate alpha.3 workflow installed the public source archive on Windows and moved the seam in a 144 × 90 mm panel to x = 96 mm. The first candidate exceeded its amber cap, and reassignment to cobalt passed with the same limits. Separate SVG and DXF readers checked the geometry, piece and seam identities, and 12,960 mm² of cobalt. Replaying each export’s exact request with its original operation ID restored the deleted SVG and altered DXF byte for byte while preserving the stored receipts and revision. The run used a supplied package and synthetic input. Discovery, tool selection, adoption, and physical fabrication require separate evidence. [Public verification](../verification-alpha3.md#published-archive-domain-workflows) · [Workflow record](../alpha3-workflow-results.json) · [Artifact and capability record](../alpha3-artifact-verification.json)

Read `capabilities` before opening a store. [Capability card](../../packages/stained-glass/capability.json) · [Package documentation](../../packages/stained-glass/README.md#install-and-inspect-capabilities)
