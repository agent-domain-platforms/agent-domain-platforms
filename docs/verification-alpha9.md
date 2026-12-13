# Alpha 9 verification and limits

Eight separate CLI packages are distributed through the [GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9). Check the [manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.9/release-manifest.json) for the exact source commit, CI run, sizes and SHA-256 digests. Verify the selected archive against SHA256SUMS before installation. There is no release to the Python or npm package registries.

## Reproduce the checks

From the tagged source, read the [package index](../capabilities.json), select a profile and use the linked README for setup. Run `python tools/release.py check` on Python 3.12 with Node.js 24, npm and the publishing prerequisites. Pass a directory name such as `quilting` after `check` for an individual package. Python packages use isolated environments because PDF dependencies differ. Set the publishing font directory as specified in the publishing instructions.

The coordinator checked the installation archives against the package files and matched the installed CLI capability results to their published contracts. For lighting the success envelope adds `ok: true`. Install the quilting PDF extra to inspect text tables. Examples, tests and source materials in the public release use redistributable inputs. Local third-party evaluation files stay out of the distribution.

## What the checks establish

| Package | Workflow evidence | Limits |
| --- | --- | --- |
| [Publishing](../packages/publishing/README.md) | Checked row insertion and page movement, the repeated header, accepted and rejected card layouts and a budget that leaves options untested. | Four fixed columns on A4 and approved card alternatives. No unrestricted document reflow or print certification. |
| [Weaving](../packages/weaving/README.md) | All 64 alternatives agreed with an independent enumeration. A synthetic eight-shaft draft preserved every byte except the two edited digits. A four-shaft external input round-tripped unchanged. | An external eight-shaft WIF lacked the required Developers field and was rejected. No successful eight-shaft field example or loom test. |
| [Garment](../packages/garment/README.md) | Checked the 40 and 50 mm waistband settings, skirt measurements and three-size export. A failed size blocks the set. Tested a project created by the previous release. | Explicit Sandy measurements, synthetic examples and digital geometry. No physical fitting or inferred grading. |
| [Packaging](../packages/packaging/README.md) | Compared a readable barcode with a quiet-zone violation against a clean PDF. Checked separate approval, text and barcode bindings for two SKUs. | Opt-in horizontal EAN-13 inspection and two approved variants. Digital checks only. |
| [Stained glass](../packages/stained-glass/README.md) | Read two closed contours and four open diagonals from one external vector PDF. Checked a vertical split and reread the three-piece SVG and DXF. | PDF inspection is read-only. A split has a narrower operation set. No fabrication check. |
| [Quilting](../packages/quilting/README.md) | A 4×4 to 6×4 grid changed the block count from 12 to 20 and the purchase from 22½ to 36 inches. Two synthetic text PDFs exercised matched, inconsistent and uncertain rows. | Review extracted rows before editing. No scanned images or OCR. |
| [Subtitles](../packages/subtitles/README.md) | Converted four cuts, blocked six unresolved cues, checked 26 timing endpoints and detected a transition from +100 to +700 ms with supplied anchors. | Synthetic 25 fps non-drop video-only CMX 3600, one source and straight cuts. No eligible real Premiere export in this trial. Timing diagnostics are read-only. |
| [Lighting](../packages/lighting/README.md) | Tested explicit mapping, understated widths, hidden collisions and two external GDTF fixtures. | Patch2PDF uses source-defined columns with synthetic rows. No direct console export or live control. |

The checks are maintainer-run. They measure reproducible behavior within these profiles. They provide no evidence of independent discovery, adoption or repeat use.
