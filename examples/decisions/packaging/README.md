# Verify longer copy on an editable EAN-13 label

On the Alpha 9 packaging build (`0.1.0a4`), the approved line overflowed at its original 5.0 mm size and passed at 4.25 mm with its original anchor. A later overflowing candidate could not replace the confirmed proof.

The tagged synthetic work order supplies the exact text, one 120 × 100 mm SVG, an approved EAN-13, and a 4.25 mm minimum. The reproduction writes the stated minimum to `copy[].min_font_size_mm` in a new copy of ApprovalSpec. The same approval applies throughout this job. [Tagged work order and inputs](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/v0.1.0-alpha.9/packages/packaging/examples/consumer)

## What changed

| Trial for `BOTANICAL HAND SOAP REFILL` | Actual PDF evidence and outcome |
| --- | --- |
| Original 5.0 mm | The rightmost glyph ink reached x=110.345 mm against the safe right edge of 106 mm. Validation returned `fail` with `TEXT_UNSAFE`. |
| 4.0 mm | The SVG and PDF both returned `FONT_TOO_SMALL` against the approved 4.25 mm floor. |
| Caller-selected 4.25 mm | The PDF ink bounds were [33.310, 24.902, 98.743, 28.047] mm. The nominal effective PDF font size was 4.2500005 mm. The CLI returned `pass`. |

The same accepted one-page PDF was read independently with PyMuPDF. Its Helvetica span ran from [33.000, 23.431] to [98.892, 29.271] mm at the original (33, 28) mm anchor. Span extents and PDFium glyph ink bounds describe different geometries. ZXing-C++ read `2345678901234` from the 600 dpi PyMuPDF raster of the approved barcode region. At 300 dpi, the pixels outside the product field were identical before and after. The comparison covers the quantity, barcode, and unmasked parts of the dieline and background.

After confirming the 4.25 mm proof, the reproduction set the same approved line back to 5.0 mm in a new candidate and rendered it again. Validation failed and `commit` returned `VALIDATION_FAILED`. The earlier confirmed revision and PDF SHA-256 remained identical. Discarding the failed candidate restored the confirmed revision as the active one. [Machine-readable result](public-result.json)

## Reproduce and decide

Use the installed packaging CLI from the [pinned Alpha 9 distribution](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9) and a Python 3.12 environment with PyMuPDF, Pillow and `zxing-cpp` available for the independent readback. From the root of the central repository at `skills-v0.1.4`, run the PowerShell example in a fresh output folder.

```powershell
$cli = (Get-Command adp-packaging -CommandType Application).Source
& $cli describe
python examples/decisions/packaging/reproduce.py --repo . --cli $cli --out label-fit-trial
```

The [reproduction script](reproduce.py) uses the exact approved line from the fixture. The CLI sequence to adapt to a supported input is:

1. `init --svg INPUT.svg --spec APPROVAL.json --operation-id import`. Call `inspect --revision REV` and read `objects.copy_fields` for `x_mm`, `y_mm` and `font_size_mm`. Use the work order's minimum in `copy[].min_font_size_mm`.
2. `patch --base-revision REV --field product --text "BOTANICAL HAND SOAP REFILL" --operation-id approved-copy`. Use the returned revision in `export --revision REV --operation-id pdf-long` and `validate --revision REV --artifact ARTIFACT --operation-id check-long`. Read `result.status`, even when validation exits zero. For overflow read `issues[].bbox_mm` and `pdf.observations.safe_bbox_mm`.
3. Choose a size outside the CLI. For this start-aligned line, a horizontal trial ceiling is `5.0 × (106 − 33) / (110.345 − 33) ≈ 4.72 mm`. This estimates right-edge fit at a fixed anchor, so the caller still checks the complete box after rendering. Here the caller chose the approved 4.25 mm floor as the trial. Use `patch --base-revision REV --field product --font-size-mm 4.25 --operation-id fit-copy` with no coordinate flags. Export and validate its new revision and artifact, with fresh operation IDs.
4. Read `pdf.observations.text[].bbox_mm` and `font_size_check` for the selected field and `pdf.observations.barcode_decoding.decoded` for the rendered crop. Confirm with `commit --revision REV --validation CHECK --operation-id confirm` only after `result.status=pass`. Use `status` to verify the confirmed revision before and after a failed candidate.

Pass `--state DIRECTORY` before each stateful command and use that same state directory throughout. Revision, artifact and validation IDs come from the preceding JSON responses. The CLI provides explicit edits and validation evidence. It has no automatic font-size search or guarantee that any allowed size fits. If the line still fails at the approved minimum, ask for approved wording or a layout change.

## Profile limits

Use one self-contained SVG in millimetres, one axis-aligned rounded rectangular cut path, ordinary editable Helvetica and an external ApprovalSpec v1. The package renders its supported SVG subset with svglib and ReportLab, and its validator binds the PDF generated from the exact source revision. Unsupported fonts or transforms, outlined or hidden copy, and arbitrary external or multi-page PDFs require a different workflow. The font floor measures effective em size, while legibility depends on more than glyph bounds. The barcode result is a digital decode inside the declared region at the configured resolution. Quiet-zone measurement is a separately enabled rule and was outside this fitting trial, as were physical print grade, GS1 allocation, and production approval.
