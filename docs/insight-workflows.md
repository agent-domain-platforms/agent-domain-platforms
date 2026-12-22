# Eleven workflows for real file handoffs

[Source release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/preview-20261222.2) · [Machine-readable commands](insight-workflows.json)

Choose a workflow by the input or decision below. The examples use synthetic data. This preview is pinned by the source tag `preview-20261222.2`. The previously published installers and package version numbers are unchanged.

## Run one workflow

1. Verify the ZIP against the release checksum. Extract it and enter the selected directory under `adp-source/packages`.
2. For a Python package, create and activate a fresh Python 3.12 environment and run `python -m pip install .`. Keep publishing and packaging in separate environments because their PDF dependencies differ. For garment, use Node.js 24 and `pnpm install --frozen-lockfile` in its directory.
3. Open the package instructions in the first column to prepare the example files and any saved revisions. Pass the argument list from the JSON index to the process directly. Substitute references from the earlier JSON responses.
4. Inspect the JSON result and the process exit code. A successful inspection may still report a failed fit, a reassignment or too little material. Confirm edits through the corresponding validation and approval steps.

For example, in `packages/quilting` after installation, run `adp-quilting check-cut-stock examples/cut-stock.json`. Inspect `capacity`, `required_count` and `shortfall` together. The same source archive also supports `python -I -S -B ../../tools/source_cli.py quilting check-cut-stock examples/cut-stock.json` without installation.

| Package and command | Decision | Result and limits |
| --- | --- | --- |
| [publishing](../packages/publishing/README.md) · `preflight-table` | Will an A4 table drop or reorder approved rows, or exceed its page budget? | Compare ordered row IDs and predicted pages before rendering. A 12th row starts page two. Exit 1 can carry TABLE_PREFLIGHT_BLOCKED. catalog-table-a4@1 only. This check cannot verify a rendered PDF. |
| [weaving](../packages/weaving/README.md) · `preview-direct-tie` | Which shafts rise when more than one treadle is pressed on a pick? | Inspect the drawdown, compare expected lifts and check floats across repeated edges. Four shafts, four direct-tied treadles and rising shed. Read-only preview. |
| [garment](../packages/garment/README.md) · `check-projection` | Will the full-size skirt pattern fit the measured projection area? | Distinguish pass, mismatch and indeterminate. Use the measured area and an unmodified SVG from the saved project. Sandy geometry only. Optical calibration and visibility of printed text require separate checks. |
| [packaging](../packages/packaging/README.md) · `check-sheet-layout` | Can one offset correct clipping on a sheet of labels? | Report clipped slots, overlapping artwork and the closest feasible translation. The sample calls for a 4 mm shift to the left. Axis-aligned grids only. Printer calibration, PDF imposition and barcode checks are separate. |
| [stained-glass](../packages/stained-glass/README.md) · `inspect-linework` | Does a region of a PDF pattern have duplicate lines, crossings or nearly connected ends? | Locate findings by segment ID and document coordinates. Review intentional openings before editing. Selected straight PDF paths only. No tracing, automatic repairs or assessment of cut safety. |
| [quilting](../packages/quilting/README.md) · `check-cut-stock` | Are there enough precut sheets for the required pieces? | Check capacity and shortage. One 18 by 21 inch sheet yields nine 5.5 inch squares. A tenth needs more stock. Uniform orientation per grid. No mixed nesting or scrap reuse. |
| [subtitles](../packages/subtitles/README.md) · `preflight-srt` | Which cues overlap, including cues nested inside a longer line? | Return original cue numbers and the intersections in milliseconds. Four pairs overlap in this sample. Only one has a trim suggestion. One UTF-8 SRT track. Touching endpoints are allowed. Original text and timings stay unchanged. |
| [lighting](../packages/lighting/README.md) · `audit-patch-identity` | Did a revised patch silently swap fixture identities? | Compare two validation receipts in the same store. Review changed associations and reciprocal swaps even when both patches validate. Requires the same MVR design revision and CSV profile. No console connection. |
| [archives](../packages/archives/README.md) · `propose-ocr` | Can I correct OCR text while retaining the original page images? | Bind corrections to the current image and text digests. Validate the candidate, approve it, export and verify the unchanged scans. Requires an existing page register and explicit replacement text. No OCR engine. |
| [genealogy](../packages/genealogy/README.md) · `preflight` | Did a media migration replace bytes at a familiar path? | Compare the received GEDCOM and media tree with a trusted baseline. Inspect counts for files elsewhere, missing bytes and path mismatches. Exit 1 can mean findings. Read-only comparison. Matching bytes alone cannot establish the intended person or event. |
| [photo](../packages/photo/README.md) · `match-filenames` | Which RAW files correspond to these client selection lists? | Distinguish unique, missing, ambiguous, conflicting and invalid selections before making a mapping. Scoped directories and portable ASCII names. Filename matches do not compare image content or copy files. |

For an end-to-end OCR example, install the archives package in its own environment and run `python examples/run_ocr_demo.py` in `packages/archives`. The example creates synthetic inputs and a temporary store. It verifies the corrected text and the unchanged scans.
