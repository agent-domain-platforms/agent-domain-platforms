# Inspect vector PDF paths and split rectangular stained-glass pieces

Use `adp-stained-glass` to move the shared seam in a two-piece stained-glass pattern, check how much glass each material uses, and export the accepted panel with piece and material identities.

## Workflows in 0.1.0a6

- Find seam positions within material limits for two rectangular pieces.
- **Experimental** - Generate a three-strip SVG guide with two specified seam gaps.
- Inspect straight PDF paths for open ends, closed contours and scale discrepancies.
- **Experimental** — Split a rectangular piece vertically and track the resulting three pieces.

Vector PDF page or area for inspection only, or a two-piece design for splitting. See the [CLI examples and input constraints](../../packages/stained-glass/README.md) before running. Choose another route for PDF-to-model conversion, unrestricted multi-piece editing or arbitrary SVG and DXF import.

## Inputs and limits

The `two-rectilinear-pieces-mm-v1` profile accepts structured JSON in explicit millimetres. Two axis-aligned rectangles tile a rectangular panel along one full-height vertical seam, and material IDs are declared in the input. Supported edits are uniform scaling, moving the seam to an absolute x-coordinate, and assigning a piece to an existing material. Output includes projected design areas, explicit-mm SVG/DXF design drawings, and a separate SVG cut guide with a caller-specified shared-seam gap. Choose another route for converting a PDF or arbitrary SVG/DXF to a panel model, other panel shapes, curves, holes, new material registration, stock nesting, DXF cut guides, or fabrication checks.

<a id="material-limits"></a>

## Can the seam move within the material limits?

Run `seam-range` on the current revision. If `result.nominal_range_mm` is null, no interval meets the area limits. Even with an interval, `result.suggestion` can be null when no tested position passes. Stop in either case. Otherwise, propose `result.suggestion.x_mm` and validate the candidate with the same material limits before committing.

Check the sheet dimensions separately. A 70 × 60 mm rectangle and a 100 × 42 mm sheet each cover 4,200 mm². The piece still cannot fit on the sheet, even when rotated. The area check leaves edge clearance and stock layout to the caller.

## Compose and check the edit

Use `inspect` to obtain the current revision and IDs, then `move-seam` to propose the change. Use `validate` with the task’s material area limits. If the seam candidate exceeds a limit and the task permits a material change, apply `reassign-material` to that candidate so the seam edit carries forward. Revalidate with the same limits, commit using the new candidate’s passing evidence, and call `area` and `export` by committed revision. Both exports use the same panel state and stable piece and seam references.

The CLI connects rectangular geometry, material accounting, and SVG/DXF export. The caller can work with panel references without stitching separate format writers to a custom seam and material model.

## Derive a guide without changing the design

After committing the intended design, call `export-cut-guide --ref REV --gap-mm G --operation-id ID`. The total gap is supplied by the task; the platform does not recommend a process allowance. For a 100 × 60 mm panel with a seam at x = 60 mm, a 2 mm gap gives facing edges at x = 59 and 61 mm. Guide area is 5,880 mm², while `area` still reports the original 6,000 mm² design. The SVG retains the source revision, model hash, piece/material identities, seam and gap. The returned artifact includes its verified digest and independent readback results.

The guide uses `straight-shared-seam-cut-guide-v1` and has a separate identity even for a zero gap. Requests must leave both pieces with positive width and preserve any positive gap at coordinate precision. Reusing the same operation ID and normalized gap replays the original receipt and can restore deleted or altered output. Changing the request requires a new ID. A new request for an old revision is refused; replaying its existing receipt remains possible. [Runnable guide example](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/stained-glass/examples/cut-guide.py)

## Install 0.1.0a6 from alpha 10

Use Python 3.11 or later in a local environment. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_stained_glass-0.1.0a6-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a6-py3-none-any.whl
adp-stained-glass capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/stained-glass/capability.json) · [Setup and command examples for this release](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/stained-glass/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/stained-glass/examples/material-recovery-task.md) · [Platform overview](../platforms/stained-glass.md)

## Verification and historical consumer evidence

[Targeted alpha.5 verification](../verification-alpha5.md) separates source tests, exact archives, old-state compatibility and public availability. The optional [skills-v0.1.1 guide](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/skills-v0.1.1/skills/stained-glass-panels/SKILL.md) selects the earlier glass 0.1.0a4 archive and includes the cut-guide workflow. [Skill route verification](../verification-skills-v011.md) checks preview, installation and the runnable guide. The older alpha.3 archive and skills-v0.1.0 do not provide cut guides. The [ezdxf integration](../integrations/ezdxf-stained-glass.md) uses 0.1.0a6 for new runs. Its recorded 0.1.0a5 and 0.1.0a3 runs check ordinary DXF exports.

A fresh consumer installed the alpha.3 wheel and completed one supplied synthetic panel task. Independent SVG and DXF parsing confirmed seam location, piece identities, tiling, and per-material areas. An exact export replay also recovered a deleted SVG. [Alpha.3 results](../alpha3-consumer-results.md#results)
