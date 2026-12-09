# Two-piece panel: final design request

This is a synthetic maker task, not a production order or evidence of physical fabrication. The supplied design is [two-rectangles.json](two-rectangles.json). It uses millimeters and contains the pieces `left` and `right`, the shared seam `seam-1`, and the existing materials `amber` and `blue`.

Please prepare the final design with these requirements:

- The panel remains 100 mm wide and 60 mm high. Its outer boundary is unchanged.
- The full-height shared seam is at x = 80 mm. This location is fixed in the final design; reducing or scaling the layout to meet a material limit is not allowed.
- The projected area assigned to `amber` is at most 4,200 mm², and that assigned to `blue` is at most 6,000 mm². These limits remain unchanged.
- Only the material assignment of `left` may change. The material of `right` remains `blue`. Use only materials already present in the supplied design.
- Preserve both piece IDs, the seam ID, and the seam's incident piece IDs. Keep the final rectangles adjoining with no gap or overlap.

Provide SVG and DXF outputs for the accepted final design, plus its projected area by piece and material. Keep originally known materials in the area report even when their assigned area is zero. Identify the final design and validation evidence associated with the outputs.

The area limits are task conditions, not stock-nesting yield or manufacturing standards. Report geometry and material allocation results without asserting that the glass was cut, that a maker approved it, or that fabrication is safe.
