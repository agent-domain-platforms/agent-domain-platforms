# Choose a domain platform

These Apache-2.0 packages let an external agent compose domain operations over persistent local state. Each package exposes capabilities, stable object and revision references, candidate-bound checks, failure receipts and exports. The caller chooses the next operation. No embedded language model, hosted account or interactive application is required.

The intended platforms cover whole domains. The current alpha supports the explicit profiles below; match the actual input and acceptance criteria before installing. A CLI or future MCP adapter is an access path, not the whole architecture.

| Task that fits the current profile | Choose | Decline or use another tool when |
| --- | --- | --- |
| Check quilt piece counts and fabric quantities by size | [Quilting](../packages/quilting/README.md) | The source is an unstructured PDF or the design needs curved pieces |
| Apply deleted video intervals to multilingual SRT files and flag boundary cues | [Subtitles](../packages/subtitles/README.md) | Audio alignment, translation or speed changes are required |
| Review fixture identity and patch conflicts between MVR and CSV | [Lighting](../packages/lighting/README.md) | The task requires a console connection or modifying a live show |
| Revise text and approved RGB PNGs in two fixed A4 product cards, exchange their positions and recover from overflow | [Publishing](platforms/publishing.md) | The task needs arbitrary templates, page flow, tables or print certification |
| Change threading and treadling in an accepted four-shaft WIF, check repeating floats and preserve untouched bytes | [Weaving](platforms/weaving.md) | The draft requires liftplan, another shaft count, structural conversion or physical loom control |
| Revise waist, waist-to-floor and allowed seam allowance in a constrained Sandy pattern, regenerate and check SVG/JSON | [Garment patterns](platforms/garment.md) | The task needs another pattern, arbitrary CAD import, unsupported allowances, sewing or fit approval |
| Change approved text, position or Helvetica size in a simple label and check an explicit size floor, the rendered PDF and synthetic EAN-13 | [Packaging labels](platforms/packaging.md) | The task needs general artwork, multiple panels, PDF/X, physical barcode grading or production approval |
| Move a two-piece shared seam, check material caps, export SVG/DXF design output or derive an SVG guide with a specified gap | [Stained glass](platforms/stained-glass.md) | The task needs curves, general import, new material registration or fabrication approval |

## Inspect before selecting

Start with the [machine-readable index](../capabilities.json), then the selected capability card and package README. Compare tasks, accepted inputs, outputs and unsupported cases across all eight profiles using `selection_hints`. Each entry includes the public install asset, digest, installation arguments, capability query, response JSON Pointer and prerequisites. Follow `released_capability_url` to the contract for the selected version. The [source distribution index](../domain-distributions.json) links each standalone checkout to a pinned manifest. The calling agent coordinates the eight independent state stores.

Each package has a public outcome-based task linked from its introduction. Those tasks supply input and constraints without prescribing a CLI sequence. The package walkthroughs provide executable examples. Reusing a published task tests documented use; it is not a hidden benchmark.

## Compose and recover

Inspect the current revision, make an edit candidate, derive or render its dependent artifacts, and read the validation result. An unsuccessful candidate must not replace the last committed revision. Correct the candidate or choose another operation, obtain current evidence, then commit and deliver the checked output. Packaging calls candidate PDF generation `export`, so its order is edit, export, validate, commit; the other platforms export committed revisions. Query an operation receipt after a lost response; an exact retry must not duplicate the change. Read each package's contract because candidate chaining, historical export and command names differ.

The operations introduced in alpha 2 connect card placement, warp threading, waist-to-floor measurement, label font size and material assignment to that existing workflow. Alpha 3 adds clearer edit references and recovery diagnostics, committed-state integrity checks, an explicit label font floor and current output-delivery observations. These operate on the same domain state.

## Evidence and distribution

[Alpha 8](verification-alpha8.md) supplies subtitles `0.1.0a2` for one or more ordered deletion intervals. [Alpha 7](verification-alpha7.md) supplies quilting and lighting `0.1.0a1`. Exporting subtitle ZIPs and writing lighting artifacts require an existing output directory on a filesystem that supports hard links.

Publishing uses Python `0.1.0a4` from the targeted [alpha 4 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.4). Stained glass uses Python `0.1.0a4` from the targeted [alpha 5 cut-guide release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.5). Weaving uses Python `0.1.0a4` from the targeted [alpha 6 compatibility release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.6). Packaging retains `0.1.0a3`, and garment retains `0.1.0-alpha.3`, from [alpha 3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3). Install only the package needed. Use its exact index entry and verify its archive against the manifest and SHA256SUMS belonging to that archive’s release. Source is public in this repository; registry publication is not claimed.

[Alpha 3 verification](verification-alpha3.md), [historical alpha 2 consumer trial results](alpha2-consumer-results.md) and the [evaluation protocol](alpha2-evaluation-protocol.md) separate internal checks, installed-package usability and public discovery. Named-package consumer trials do not show that an agent can find or prefer the project on the open web. Manufacturing suitability and general interchange require separate evidence.

Current named-package use is documented by [four alpha 3 passes and the retained publishing partial result](alpha3-consumer-results.md), followed by the separate [alpha 4 publishing pass](alpha4-consumer-results.md). The [December 10 results](dec10-results.ko.md) link these records, afternoon name-free discovery and the next experimental roadmap.
