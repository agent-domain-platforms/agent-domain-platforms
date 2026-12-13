# Platform architecture and first validation scope

## Product boundary

The final product in each domain is a composable platform selected and operated by external agents. Multiple operations share domain objects, revisions, artifact references and evidence. The agent can inspect an intermediate result, change its plan and continue from a valid state. Narrow alpha profiles are implementation and validation boundaries, not a change to the final product goal.

## Layers

| Layer | Responsibility | Alpha decision |
| --- | --- | --- |
| Discovery | Describe tasks, supported profiles, dependencies, limits and evidence | Repository index and per-package machine-readable capability cards |
| Domain state | Stable object identity, committed revisions and candidate revisions | Separate local store per domain; one writer |
| Operations | Inspect, edit, calculate/render, validate, commit, export and receipt lookup | Independently callable CLI operations with JSON inputs/outputs |
| Evidence | Bind checks to exact candidate/artifact inputs; reject stale evidence | Domain-specific checks plus independent output reread |
| Recovery | Preserve committed state and make retries inspectable | Operation IDs and request-payload conflict rejection; no claim of general distributed or power-loss safety |
| Extension | Add profiles, engines, formats and rules without hiding losses | Document boundaries now; no universal plugin system or shared runtime yet |

The invariant is shared state **within a domain**. The eight packages can differ in command names, implementation language and runtime. Adapters must disclose unsupported inputs, conversion loss and stale evidence.

## First validation for the original five domains

| Domain | First workflow A | First workflow B | Later scope |
| --- | --- | --- | --- |
| Publishing | Diagnose overflowing card text, choose an approved replacement, render, validate and commit | Compose text and asset edits in different orders; inspect invalidation and retry a lost commit response | Reflowing tables, folios, editions, more templates and interchange |
| Weaving | Try treadling edit, detect float violation, choose a valid alternative, commit and preserve WIF | Derive/reinspect drawdown; audit finite and repeating policies without changing the draft | More shafts, structures, yarn/loom profiles, generation and transformations |
| Garment | Change waist, regenerate pieces, verify seam relationships, commit and export | Change allowance, reject old geometry/evidence, regenerate, validate and export | More patterns, notch relationships, grading, material rules and layout |
| Packaging | Replace approved copy, detect safe-area failure, move it, rerender/recheck and commit | Query/retry output receipt, change candidate, reject old evidence and commit the new validated output | SKU variants, multiple panels, print profiles and interchange |
| Stained glass | Scale, validate, commit, calculate material areas and reread SVG/DXF | Move shared seam beyond a requested material-area cap, choose a valid alternative and export | More shapes, curves, split/merge, import adapters and process profiles |

Passing a first workflow authorizes a claim only about that profile and those observed invariants. Passing it does not establish general domain support or real-world agent adoption. Failed workflows lead to fixing the state/operation contract before expanding profiles.

## Alpha 2 increment

The second alpha extends each existing domain model and exercises the extension with another operation. It retains the same final platform boundary.

| Domain | Added operation | Composition and recovery case |
| --- | --- | --- |
| Publishing | Exchange the complete products occupying two fixed slots | Carry text and image edits through the exchange; reject overflow and pre-exchange evidence, correct the text and commit once |
| Weaving | Reassign one existing warp end to a shaft | Chain threading and treadling candidates, reject a repeating-float violation, branch to another treadle and preserve all unedited WIF bytes |
| Garment | Edit the constrained waist-to-floor measurement | Recalculate length, waist and allowance in successive revisions; reject artifacts and validation from another candidate |
| Packaging | Change a declared Helvetica field's effective page font size | Keep the required copy and anchor, recover from a safe-area violation and check the delivered PDF and barcode |
| Stained glass | Reassign one piece to a registered material | Retain the seam location from a failed candidate, preserve the original material caps and validate the combined edit before one commit |

Composition does not imply every operation accepts an uncommitted candidate. Garment composes successive committed revisions; other packages expose candidate chaining only where their capability cards declare it. These differences are part of the contract an agent must inspect.

## Additional workflows in the current catalog

| Domain | First check | Next operation | Key limit |
| --- | --- | --- | --- |
| Quilting | Audit the assembly, cutting and fabric purchase tables | Resize one grid and check the other size before exporting | Rectangular blocks and a fixed panel |
| Subtitles | Propose cuts against the original timeline for two SRT tracks | Resolve boundary cues, validate the revisions and recheck the exported pair | Known deletions and Korean and English tracks |
| Lighting | Match MVR fixtures and venue patch rows by UUID or explicit mapping | Validate DMX ranges, inspect collisions and preserve a previous handoff on failure | Offline, single-break fixtures |

Review the [first checks](first-checks/README.md) and [verified examples](../examples/verified/README.md) for the current input requirements.

## Release form

The canonical repository contains eight independently installable packages. The seven Python packages provide wheels and source distributions. The Node package provides a tarball. GitHub prerelease assets, versioned capability cards, reproducible examples and build checks accompany the [domain source distributions](domain-distributions.md).

## Immediate completion criteria

- All eight packages build from the public source tree without research-workspace dependencies.
- Each package can be installed in a fresh environment and execute its documented first workflows.
- Candidate/evidence linkage, failure preservation and operation-ID retries are observed, not only described.
- Unsupported cases and domain limitations are published alongside the capability claims.
- Bundled material has redistribution evidence; research corpora, credentials and local runtimes are excluded.
- A public repository and downloadable release assets are verified after upload.

The exact observed results belong in the release verification report. Planning a test or running an internal helper does not count as public deployment.
