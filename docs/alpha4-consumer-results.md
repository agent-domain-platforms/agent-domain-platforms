# Publishing alpha 4: fresh public consumer

**Passed.** One fresh `gpt-6.2-sol` Agent installed the public publishing `0.1.0a4` wheel and completed the supplied [slot-swap task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.4/packages/publishing/examples/slot-swap-task.json) using public documentation and the installed CLI. It had no implementation, test-suite, earlier-trial or other-chat context. This is a named-package execution trial, separate from discovery and selection.

[Final PDF](evidence/publishing-alpha4/catalog-final.pdf) · [Rendered preview](evidence/publishing-alpha4/catalog-final.png) · [Measured output checks](evidence/publishing-alpha4/independent-output-check.json) · [Machine-readable result](alpha4-consumer-results.json)

| Requirement | Observation |
| --- | --- |
| Public installation | Fresh non-editable Windows Python 3.12 environment; 44,951-byte wheel matches the public manifest, checksum list and index |
| Compose edits | Approved name and image change, complete-card swap, preferred description trial, then approved fallback |
| Reject overflow | Exact 100-character `W` string produced `DESCRIPTION_OVERFLOW`; commit returned `VALIDATION_FAILED` |
| Reject stale evidence | Reusing the previous candidate's validation returned `VALIDATION_STALE` |
| Preserve accepted state | Each rejection retained the initial revision and its exact PDF bytes |
| Accept and retry | Fresh current-policy validation committed revision 1 once; exact retry and status returned the saved receipt |
| Inspect final PDF | One A4 page; SKU-B left and SKU-A right; all expected text, unchanged card geometry and field font sizes, approved image pixels, and all ten sampled field ink envelopes inside their regions |

The final PDF is 23,533 bytes with SHA-256 `d5bb96af580e3f8e968b720d877a3ab301ca6341f1ed43a59c829cc52b48d0a7`. Its revision is `rev-d4d2d09d3893df5645f4311e850bf5c81216ad85f8e0354668b622bbe49ea26e`. The candidate, current validation policy, validation, committed artifact and exported bytes were cross-checked. A separate evidence audit checked all 11 retained output hashes and sizes without rerunning the workflow.

## Method and limits

The consumer inspected the PDF through pypdf/pdfplumber, decoded image XObjects with Pillow, and measured dark raster ink at **8 pixels per point**, threshold 142 and **0.12 pt tolerance**. The field rectangles came from the public validation receipt; card outlines, description frames, image frames, field text and font sizes were independently read from the PDF. All ten final measured envelopes had positive clearance; the smallest was approximately 0.432 pt. This is a fixture-specific local-crop check with a 0.15 pt guard, not certification of arbitrary detached paint. It is distinct from the product's 0.005 pt glyph-coordinate tolerance and the separate [old-state handoff oracle](verification-alpha4.md#actual-alpha-3-state-handoff).

Three consumer-side errors were retained: PowerShell path-list syntax, counting separate fill/stroke paints as separate cards, and including adjacent image pixels in the SKU scan. The consumer corrected its checker, retained both earlier versions, and verified that SKU text ended before the image-exclusion guard. No package code or state files were edited to pass the task.

This covers one supplied synthetic fixture in one Windows environment. The README overlaps the task. It does not establish unaided discovery, competitive selection, organic adoption, comprehensive interoperability or physical print readiness. The [original alpha 3 publishing trial remains partial](alpha3-consumer-results.md); the other four platforms retain their passing alpha 3 consumer results. The current set therefore has one passing named-package trial per platform across two package releases, rather than five alpha 4 trials.

The published preview and PDF contain original synthetic sample content covered by the package's CC0-1.0 sample-content notice.
