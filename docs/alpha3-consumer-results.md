# Public alpha 3 independent consumer results

Five fresh `gpt-6.2-sol` consumers installed the named public alpha 3 archives in separate Windows environments and attempted the published synthetic tasks on December 10, 2026. **Four tasks passed; publishing was partial.** The publishing package accepted a PDF whose actual glyph ink crossed a declared field boundary. This result is preserved even if a subsequent version fixes the defect.

[Machine-readable evidence](alpha3-consumer-results.json) · [Publishing issue 1](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/1) · [Earlier implementer-run alpha 3 workflows](verification-alpha3.md)

**Subsequent correction:** publishing `0.1.0a4` is publicly available and passed a separate fresh consumer trial. See the [alpha 4 consumer report and actual PDF](alpha4-consumer-results.md) and [release verification](verification-alpha4.md). The alpha 3 outcome below remains partial; installing alpha 4 does not repair historical alpha 3 PDFs.

## Conditions

Each consumer began with no parent conversation and was given a domain name, the public alpha 3 release/index, and the public package README, capability card and task/input links. It could inspect installed CLI help, public contracts and dependency documentation, but not implementation source, package tests, previous reports or other agents' work. Each used a fresh non-editable package installation and separate output-check scripts. Package archive bytes, sizes and digests matched the published manifest and checksums. The Python consumers used wheels; garment used the npm archive.

All original attempts, command results, final outputs and checker corrections were retained. The machine-readable summary records their digests and provenance without exposing personal filesystem paths. One supplied-package task per domain is one trial; command counts, scanlines, coordinates and file hashes are supporting observations within a trial.

These are documented-package usability trials. The public READMEs and task examples overlap, including the same fixture and solution for some domains. No target-free discovery, competitive preference, adoption rate, physical production or broad interoperability is established. The scheduled name-free discovery comparison is a separate experiment.

## Results

| Domain | Result | Work and independent output evidence |
| --- | --- | --- |
| Publishing | **Partial** | Approved copy/image changes, card exchange, fallback, rejection preservation and exact retries worked. Content and image pixels matched, but actual description ink crossed the field top despite passing package validation. |
| Weaving | Passed | The first pick alternative produced an unbounded float and could not commit. The permitted alternative passed both repeating axes with a maximum run of three. The saved WIF changed exactly the two requested digits and retained all other bytes. |
| Garment | Passed | One project reached waist 780 mm, waist-to-floor 1160 mm and zero allowance in three separately auditable commits. An independent SVG/JSON comparison checked geometry, manifest links and retained fields. Stale references and conflicting operation IDs preserved the committed state. |
| Packaging | Passed | The approved 5 mm text exceeded the safe area and could not commit. The 4.6 mm repair retained the original (33, 28) mm anchor. Independent PDF text, drawing and raster checks confirmed the approved one-line Helvetica copy, unchanged other artwork and EAN-13 `2345678901234`. |
| Stained glass | Passed | The seam-only edit exceeded the amber cap; reassignment recovered without undoing the seam. Independent SVG/DXF parsing confirmed a 100 × 60 mm panel, seam x=80 mm, zero gap/overlap, piece areas 4,800/1,200 mm² and totals amber 0/blue 6,000 mm². |

### Publishing: accepted output failed the strict boundary condition

The verified 43,663-byte wheel had SHA-256 `52786f37849d1ccb5d13e4272f923b8873e83232b70de93140e3a1fc18747e45`. Typst 0.15.1 and the pinned Noto Sans KR font were installed from their documented public sources. The final PDF hash was `5359c60090ec63a462a981b36acc91b9ac1102ab64c6d636385937350ea23e99`, matching the earlier scripted workflow's output.

On page 1, measured from the upper-left corner, the dashed description-frame top is y=269.29138 pt. Independent rendering at 1440 dpi found dark glyph ink starting at y=268.40 pt for the left SKU-B description and y=268.45 pt for the right SKU-A description. The ink therefore crossed the top by approximately 0.89 and 0.84 pt. The initialized PDF showed the corresponding offsets. Text remained visible within the larger product cards, but the task required containment in the unchanged text regions.

The package's final validation returned `passed: true`. The maintainer reproduced the defect and found cap-height-based placement and an overly generous 2.5 pt upper-edge allowance in the post-render checker. This limits the earlier verification claims: successful rendering, complete visible text and fit diagnostics did not establish strict containment of actual glyph ink.

The consumer also confirmed exact approved fallback text, SKU identity/placement, image-pixel preservation, failed/stale validation and stale-base rejection, and exact commit/export receipt replay. Those observations do not cancel the unmet boundary requirement. A corrected-version check must be recorded separately; this original partial outcome must remain visible.

### Other domains and retained failures

Weaving's independent parser reconstructed the accepted drawdown and all reported periodic runs. Treadle 1's unbounded face warp at end 4 was reproduced; treadle 4 had no unbounded runs. The saved 1,035-byte WIF differs only at offsets 677 and 735. A failed web attachment read was recovered through the same public URL using another downloader. The first independent checker had a bytearray type error; its correction passed on the identical exports.

Garment's public archive hash was `0d368ee61e1087a093267f02e721a532e13ef7223416866a7ec9c6e900773630`. The initial npm executable lookup failed because npm was not on PATH; a local npm 11.6.2 installation resolved setup. The independent SVG estimate of the waistband connection was approximately 779.995 mm, with 530 mm radial skirt edges. Geometry and manifest checks are evidence for the synthetic task, not physical fit.

Packaging's actual PDF text measured 4.6000 mm at the required anchor and its rightmost dark raster ink was about 1.78 mm inside the safe edge. Four separate scanlines through the same barcode decoded the required value; these are not four independent trials. Reopened editable state matched the expected SVG. Stale revision, artifact and evidence references were rejected, and exact successful/failed requests reproduced their receipts. Two consumer checker errors were corrected and retained without changing the package.

Stained glass preserved piece IDs, seam identity and incidence. Both formats agreed with the requested material assignments and areas. The failed candidate remained inspectable, stale references were rejected, and retrying the original export restored a deliberately removed SVG to its original bytes. The README walks through this same fixture and recovery, which limits claims about unfamiliar task planning.

## Interpretation

The trials add evidence that fresh agents can install and use four public alpha 3 packages under their supplied task conditions. They also found a real publishing output/validation defect that earlier checks missed. Publishing remains partial for the original alpha 3 task. Installing and successfully using a named package is distinct from finding it, choosing it over alternatives, or using it in production.
