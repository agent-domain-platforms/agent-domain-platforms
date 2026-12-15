# Redraft a validated Sandy revision with FreeSewing

Use the [current runner](../../integrations/freesewing-sandy/run.mjs) from the main checkout with the Alpha 9 package. The runner in the release source ZIP predates support for explicit band height. To check a resized waist against the exported SVG, [compare the skirt and band measurements](../../examples/decisions/garment/README.md).

Use this example when an agent needs to resize the supported Sandy half-circle skirt, preserve an audit trail, and hand off the final settings to a JavaScript application that already uses FreeSewing. It exercises the published garment CLI and loads native FreeSewing modules in a separate npm consumer script.

## Run the example

Use Node.js 22 or later and npm. Download `agent-domain-garment-0.1.0-alpha.4.tgz` and verify its SHA-256 against the release manifest and checksum file before installing. In a fresh consumer project, install both the verified archive and the two FreeSewing modules as direct pinned dependencies. Installation needs network access or a populated npm cache. [Release and checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9) · [Package capability](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/garment/capability.json) · [Sandy on npm](https://www.npmjs.com/package/@freesewing/sandy/v/4.10.2) · [Theme plugin on npm](https://www.npmjs.com/package/@freesewing/plugin-theme/v/4.10.2)

Replace `/path/to/checkout` with the repository path and run from the consumer project containing the downloaded archive.

```sh
npm install --save-exact ./agent-domain-garment-0.1.0-alpha.4.tgz @freesewing/sandy@4.10.2 @freesewing/plugin-theme@4.10.2
cp /path/to/checkout/integrations/freesewing-sandy/run.mjs .
node run.mjs /path/to/checkout/packages/garment/examples/public-task.json sandy-demo
```

The sample task retains a historical package label. Its measurements and targets are unchanged. The runner checks the installed CLI for `0.1.0-alpha.4` before creating the output directory.

The script starts from the [synthetic measurements](../../packages/garment/examples/sandy.json) linked by the task fixture. It commits three individually checked changes in one project: waist to 780 mm, waist-to-floor to 1160 mm, then seam allowance to 0 mm. It attempts validation with the prior artifact and confirms that `ARTIFACT_STALE` leaves the active revision intact. Each commit is recovered with `status` and replayed with its original operation ID.

The script verifies the export manifest and file hashes. It maps the manifest's `sandy-straight-v1` settings to native Sandy settings, calls `new Sandy(settings).use(pluginTheme).draft()`, and compares both pieces' points, paths and snippets to the exported geometry. It calls FreeSewing's `render()` directly and checks that the SVG matches byte for byte. This tests the handoff against the same upstream engine, while the CLI's independent geometry validator checks the seam relationship.

| Output | Use |
| --- | --- |
| `project.json` | Local state with revision history, candidates, validation and receipts |
| `bundle/` | The committed `pattern.json`, `pattern.svg` and manifest |
| `native-sandy.svg` | SVG redrafted by the FreeSewing consumer |
| `evidence.json` | Version, revision, hash and seam-check results |

The earlier run on Node.js 24.22.3 and FreeSewing 4.10.2 measured a 780.0017 mm assembled skirt waist and 780 mm waistband attachment, for a residual of about 0.0017 mm. These are numerical checks for synthetic inputs. Physical fit, fabric effects and printing require separate verification. [Earlier 0.1.0-alpha.3 run](../../integrations/freesewing-sandy/evidence.json) · [Original Alpha 3 capability contract](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/garment/capability.json)

## Check an explicit waistband height

Use fresh copies of `public-task.json` and `sandy.json` together. Add only `"waistband_finished_height_mm": 40` at the top level of the settings in `sandy.json`. Run the example with the copied task and a new output directory.

The native draft uses a width ratio of 0.04 when height is absent. For an explicit height, it divides the requested millimetres by the current `waistToFloor` measurement. Recalculate the ratio after a change to that measurement.

| Synthetic input | Finished band | Skirt panel | Total |
| --- | ---: | ---: | ---: |
| Automatic height | 50 mm | 530 mm | 580 mm |
| Explicit 40 mm | 40 mm | 540 mm | 580 mm |

Both runs matched the native FreeSewing geometry and SVG bytes. Checking only the total length would miss the 10 mm difference in each part.

## Which edges to measure for the waist join

Match the two **stitching segments** defined by `sandy-straight-v1`. Each piece's `paths.seam` describes its whole reference outline. Select the following geometry for the join.

| Geometry | Location in the exported bundle |
| --- | --- |
| Skirt waist stitching arc | In `pattern.json`, use the two cubic segments in `parts["sandy.skirt"].paths.seam.ops` that join `points.in2 → points.in1 → points.in2Flipped` (operations 4 and 5, zero-based, in the example). Sum their lengths and multiply by **2** to unfold the single panel. |
| Waistband stitching segment | In `parts["sandy.waistband"]`, measure `points.bottomLeft → points.buttonNotch` along `paths.seam`. The rest of that edge, from `buttonNotch` to `bottomRight`, is the closure overlap. |
| Cut outlines with 10 mm allowance | Read `parts["sandy.skirt"].paths.sa.ops` and `parts["sandy.waistband"].paths.sa.ops` separately. The skirt outline is open along the fold and its inner waist uses operations 7 and 8 in the example. The waistband outline is a closed, eight-vertex polygon with beveled corners. |
| SVG equivalents | Inside `g[id$="-part-sandy.skirt"]` and `g[id$="-part-sandy.waistband"]`, the direct child `path[class="fabric"]` is the reference outline and `path[class="fabric sa"]` is the optional cut outline. The waistband's `path[class="fabric dashed"]` marks its fold. Use the named JSON points for the exact waistband attachment endpoints. |

`seam_pair.residual_mm` subtracts `waistband.attachment_mm` from `skirt.assembled_waist_mm`. It compares the stitching lengths with a numerical tolerance of `max(0.2 mm, waist × 0.0005)`. The CLI checks allowance geometry separately and checks the SVG waist stitching arc against the JSON arc within 0.05 mm. With 0 mm allowance, both pieces retain their seam paths and omit `paths.sa` and the corresponding SVG paths. With 10 mm allowance, the inner waist cut radius is the stitching radius minus 10 mm. The hem has its own allowance of 2% of the nominal skirt length.

### Measured example

Both committed bundles came from one earlier public alpha.3 archive run on Windows x64 with Node.js 24.22.3, npm 11.6.2 and Sandy/FreeSewing 4.10.2. The synthetic waist was 825 mm, hips 1,010 mm, waist-to-floor 1,175 mm, waist-to-hips 215 mm and closure overlap 3%. The manifest settings differed only in allowance. A fresh read of the retained JSON and SVG verified both file hashes and integrated the cubic geometry independently of the drafting engine. The two versions had identical seam operations and identical SVG seam path `d` values for both pieces. [Bundle and measurement evidence](../../integrations/freesewing-sandy/seam-allowance-evidence.json) · [Public archive workflow](../verification-alpha3.md#published-archive-domain-workflows)

| Observed value | 0 mm allowance | 10 mm allowance |
| --- | ---: | ---: |
| Assembled skirt waist stitching arc, JSON / SVG | 825.0018 / 825.0109 mm | 825.0018 / 825.0109 mm |
| Waistband attachment / full reference edge, JSON | 825 / 849.75 mm | 825 / 849.75 mm |
| CLI stitching residual / tolerance | 0.0018 / 0.4125 mm | 0.0018 / 0.4125 mm |
| Assembled inner waist cut arc, JSON / SVG | No separate cut path | 793.5858 / 793.5966 mm |

For the 10 mm bundle, comparing the skirt cut arc with the 825 mm attachment would create an apparent 31.41 mm mismatch. The actual stitching residual is 0.0018 mm. This check covers drafted geometry. Physical fit, fabric stretch or deformation, sewing success and complete notch pairing are outside its scope.

### Repeat the comparison

After running the example above, read the `waistToFloor` entry's `revision_id` from `sandy-demo/evidence.json`. That revision still has 10 mm allowance. Export it beside the final 0 mm bundle, replacing `REVISION_ID` with the recorded ID.

```sh
npm exec --offline -- adp-garment export --state sandy-demo/project.json --revision REVISION_ID --out sandy-demo/bundle-sa10 --operation-id seam-comparison-export
```

The stock example has a 780 mm waist. To repeat the 825 mm settings above, place copies of the task and input JSON in a fresh consumer folder, set the input's hips to 1,010 and `waistToHips` to 215, and set the task targets to waist 825 and `waistToFloor` 1,175. Keep the task's 0 mm allowance target and the input's 10 mm allowance and 3% overlap. Use the copied task with `run.mjs`, then run the same export command. Read the two bundles' `manifest.json` files and measure the paths above. The existing [geometry reader](../../packages/garment/test/geometry-oracle.mjs) exports `verifyExport` to check each bundle and `segments` and `segmentLength` to integrate the two cut cubics.

## FreeSewing extension points

`@freesewing/sandy` supplies the pattern design. `Pattern.use()` is the plugin hook exercised by the theme plugin in both draft paths. An existing FreeSewing npm application can use the revision manifest's settings with these same calls. Keep the garment project file for revision history and use the bundle for the handoff. The example stays local to the npm API and generated SVG. [FreeSewing developer documentation](https://freesewing.dev/) · [Sandy design](https://freesewing.eu/designs/sandy/)
