# Which edits survive a failed check?

Each row links to a reproducible example. Start with the input requirements. The measurements come from synthetic files and the Alpha 9 release. Keep the original project and a separate output directory for each run. Review scripts before running them.

| Task | What went wrong | What survived |
| --- | --- | --- |
| [Replace copy and an image, then swap two PDF cards](publishing/README.md) | A 790.2 pt line exceeded the 198.425 pt box. | The old PDF stayed intact. Approved shorter copy kept both the image and the swap. |
| [Make an A4 price list from CSV](publishing/table-csv/README.md) | An extra image column failed conversion. A wide cell passed conversion but failed layout. | The valid sample preserved row `007` and its leading zeros through an approved price change. |
| [Change WIF threading and test two treadles](weaving/README.md) | Treadle 1 created an unbounded repeat. | Treadle 4 passed at three crossings. Only two bytes of the original draft changed. |
| [Check a resized Sandy skirt](garment/README.md) | An artifact from an older revision did not match the candidate. | With current evidence, the SVG stitching arc measured 799.979 mm against an 800 mm band. A repeated commit added no revision. |
| [Fit a longer line on an EAN-13 label](packaging/README.md) | The 5 mm line ran past the safe edge. A 4 mm line fell below the approved minimum. | At 4.25 mm the anchor stayed fixed and the exported PDF barcode decoded. |
| [Keep a moved stained-glass seam](stained-glass/README.md) | The left piece exceeded its amber allowance by 600 mm². | An approved material reassignment kept the seam at 80 mm. SVG and DXF retained the same piece and seam IDs. |
| [Resize a quilt around a fixed center panel](quilting/README.md) | Five columns left an odd number of blocks for the two sides. | Six columns fit. The small size needed 20 blocks and 36 inches of block fabric. The large cutting chart stayed intact. |

For subtitle recuts, [see why one cue shifts and another needs review](subtitles/README.md) when the same cut list is applied to two SRT files.

For installation, CLI contracts and the other domains, see the [eight worked examples](../verified/README.md) and the [task directory](https://agent-domain-platforms.github.io/agent-domain-platforms/).
