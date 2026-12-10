# Redraft a validated Sandy revision with FreeSewing

Use this example when an agent needs to resize the supported Sandy half-circle skirt, preserve an audit trail, and hand off the final settings to a JavaScript application that already uses FreeSewing. It exercises the published garment CLI and loads native FreeSewing modules in a separate npm consumer script.

## Run the example

Use Node.js 22 or later and npm. Download `agent-domain-garment-0.1.0-alpha.3.tgz` and verify its SHA-256 against the release manifest and checksum file before installing. In a fresh consumer project, install both the verified archive and the two FreeSewing modules as direct pinned dependencies. Installation needs network access or a populated npm cache. [Release and checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3) · [Package capability](../../packages/garment/capability.json) · [Sandy on npm](https://www.npmjs.com/package/@freesewing/sandy/v/4.10.2) · [Theme plugin on npm](https://www.npmjs.com/package/@freesewing/plugin-theme/v/4.10.2)

Replace `/path/to/checkout` with the repository path and run from the consumer project containing the downloaded archive.

```sh
npm install --save-exact ./agent-domain-garment-0.1.0-alpha.3.tgz @freesewing/sandy@4.10.2 @freesewing/plugin-theme@4.10.2
cp /path/to/checkout/integrations/freesewing-sandy/run.mjs .
node run.mjs /path/to/checkout/packages/garment/examples/public-task.json sandy-demo
```

The script starts from the [synthetic measurements](../../packages/garment/examples/sandy.json) linked by the task fixture. It commits three individually checked changes in one project: waist to 780 mm, waist-to-floor to 1160 mm, then seam allowance to 0 mm. It attempts validation with the prior artifact and confirms that `ARTIFACT_STALE` leaves the active revision intact. Each commit is recovered with `status` and replayed with its original operation ID.

The script verifies the export manifest and file hashes. It maps the manifest's `sandy-straight-v1` settings to native Sandy settings, calls `new Sandy(settings).use(pluginTheme).draft()`, and compares both pieces' points, paths and snippets to the exported geometry. It calls FreeSewing's `render()` directly and checks that the SVG matches byte for byte. This tests the handoff against the same upstream engine, while the CLI's independent geometry validator checks the seam relationship.

| Output | Use |
| --- | --- |
| `project.json` | Local state with revision history, candidates, validation and receipts |
| `bundle/` | The committed `pattern.json`, `pattern.svg` and manifest |
| `native-sandy.svg` | SVG redrafted by the FreeSewing consumer |
| `evidence.json` | Version, revision, hash and seam-check results |

The run on Node.js 24.22.3 and FreeSewing 4.10.2 measured a 780.0017 mm assembled skirt waist and 780 mm waistband attachment, for a residual of about 0.0017 mm. These are numerical checks for synthetic inputs. Physical fit, fabric effects and printing require separate verification. [Recorded run](../../integrations/freesewing-sandy/evidence.json)

## FreeSewing extension points

`@freesewing/sandy` supplies the pattern design. `Pattern.use()` is the plugin hook exercised by the theme plugin in both draft paths. An existing FreeSewing npm application can use the revision manifest's settings with these same calls. Keep the garment project file for revision history and use the bundle for the handoff. The example stays local to the npm API and generated SVG. [FreeSewing developer documentation](https://freesewing.dev/) · [Sandy design](https://freesewing.eu/designs/sandy/)
