# Publishing alpha 4 correction verification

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

This source record is prepared before publication. Establish public availability from the [alpha 4 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.4), its external manifest and checksums, and subsequent live verification records. A prepared tag/index or local archive alone does not establish publication.

The publication gates are the exact final source commit passing Ubuntu and Windows checks; exact Git-byte comparison of the two publishing archives and full source ZIP; actual old-state handoff through fresh current-policy evidence; and upload/readback of exactly five assets: wheel, sdist, source ZIP, manifest and checksums. Public download/installation and an implementation-blind consumer recheck are distinct later observations. Original alpha 3 partial results must not be overwritten by the recheck.
