# Publishing alpha 4 correction verification

For a new catalog, [check the inputs for fixed cards or paginated tables](tasks/publishing.md). The [publishing Skill](../skills/pdf-product-cards/SKILL.md) explains how to compare two price lists or move a row. The measurements below apply to Alpha 4.

For the earlier examples, [check the card layout](../examples/decisions/publishing/fit.md) or [build a four-column table from CSV](../examples/decisions/publishing/table-csv/README.md).

This targeted release changes publishing to Python `0.1.0a4`. Weaving, garment, packaging and stained glass retain their exact alpha 3 archives and contracts. The newest repository release is not a shared version for all five packages; resolve each archive through its own index entry and release manifest.

## Defect and correction

A fresh public alpha 3 consumer found that Korean glyph ink crossed the description-field top by approximately 0.84–0.89 pt even though package validation passed. The maintainer also found the problem in the initial output and other text fields. The [original partial trial](alpha3-consumer-results.md) and [issue 1](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/1) remain part of the record.

The correction applies the same ascender/descender text-edge settings to Typst measurement and rendering while retaining font sizes and field rectangles. Final validation reads PDFium's conservative glyph boxes and checks all four field edges, allowing only 0.005 pt for coordinate rounding. `pypdfium2>=5.15.2,<6` is now declared directly; it was already an indirect dependency of the PDF inspection stack.

New commits require validation policy `fixed-card-ink@1`. A missing or earlier policy produces `VALIDATION_STALE` for a new commit. Revalidate with a new operation ID, then commit with the new validation ID and another new operation ID. Historical receipts replay their original responses, and historical PDFs retain their original bytes. Installing the correction does not repair already committed alpha 3 PDFs.

## Local correction preflight

Before the alpha 4 version bump, the maintainer built the corrected source into local candidate wheel/sdist files that still carried the alpha 3 package identity. Those private candidates are not the immutable public alpha 3 archives and are not evidence of public alpha 4 installation.

On Windows, the corrected sdist's six publishing tests passed after a fresh non-editable install. Independent 1440 dpi raster and outline checks found all ten initial and all ten final fields inside their rectangles; the corresponding original alpha 3 PDFs failed those strict checks. Final description ink was approximately 0.41–0.46 pt below the top boundary. SKU content, placement and source image pixels remained correct.

The regression cases accept five description lines, 25 unbroken `W` characters and two specification lines, then reject the adjacent six-line, 26-character and three-line cases while preserving the committed state. A persisted policy fixture tests missing/different policy evidence, historical receipt preservation, fresh validation and a single commit. A separate actual public-alpha-3 state handoff is recorded independently from that fixture.

## Release gates

The immutable [alpha 4 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.4) was published at **2026-12-10 13:44:36 KST**. It resolves to source commit `eee8986010183f4d560b5c9d9a46ac2b2a05fad7`. [Machine-readable verification](alpha4-verification-results.json) binds the release, archive hashes, source CI, public installation and state-handoff evidence.

| Check | Observed result |
| --- | --- |
| Exact-source hosted CI | [Ubuntu and Windows passed](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48473343822), with 43 top-level tests and archive builds on each OS |
| Archive/source audit | Wheel and sdist source files match Git; the source ZIP contains all 151 tracked files byte for byte |
| Versioned sdist preflight | Fresh non-editable install; six publishing tests passed |
| Publication | Exactly five assets: publishing wheel, sdist, source ZIP, manifest and checksums |
| Public availability | All five downloaded without authentication; sizes, hashes, manifest, checksums and tag resolution matched |
| Public sdist installation | Fresh Windows Python 3.12 environment; version, installed capability, archive provenance and dependency check passed at 13:48 KST |
| Fresh public consumer | [Passed the supplied slot-swap task](alpha4-consumer-results.md) in a fresh wheel installation; separate implementation-blind named-package trial |

## Actual alpha 3 state handoff

A real state was created through the immutable public alpha 3 CLI, including historical receipts, its original PDF and a pending candidate with an old passing validation. A fresh environment using the frozen alpha 4 wheel replayed the old receipts, rejected a new commit using the old validation with `VALIDATION_STALE`, then revalidated the same candidate under `fixed-card-ink@1` and committed one new revision. The wheel's hash matches the subsequently published asset.

The original state files and historical PDF were preserved. Exact commit retry preserved response bytes and all logical SQLite records; two administrative SQLite header bytes changed on reopening, so this is not a claim that the reopened database file was byte-identical. Independent MuPDF rendering at 40 pixels per point found all ten corrected fields inside their rectangles, with a minimum edge clearance of approximately 0.382 pt. The old PDF failed all ten corresponding field checks. The new PDF changed the requested specification to `300 ml` and preserved the remaining content and source image pixels.

Two verifier mistakes were retained and corrected: an assumption about nested error fields and an assumption about whole-file SQLite byte identity. The final run used a fresh copy of the same original state and the same frozen wheel; these are not three independent product trials. This handoff is distinct from the [fresh public consumer](alpha4-consumer-results.md), and the original alpha 3 partial result remains unchanged.
