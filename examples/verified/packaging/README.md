# Catch EAN-13 quiet-zone intrusions in a label PDF

The marked PDF passed a decode-only check and failed the quiet-zone check on both sides, while the previously confirmed clean PDF stayed unchanged.

Use Python 3.12 and the installed `adp-packaging` CLI matching the version in `packages/packaging/pyproject.toml`. Run `python -I -S -B tools/try_workflow.py packaging --plan` from the repository root to identify the package and archive before installation. The driver rejects a mismatched version.

```console
python tools/try_workflow.py packaging --out trial-packaging
```

To call the example directly from the repository root in PowerShell:

```powershell
$root = (Get-Location).Path
python examples/verified/packaging/run.py --package (Join-Path $root 'packages/packaging') --out (Join-Path $root 'trial-packaging') --cli (Get-Command adp-packaging -CommandType Application).Source
```

Use a fresh output directory. The script reads the packaged [synthetic input generator](../../../packages/packaging/examples/alpha4/prepare.py) and writes its inputs, local job states and PDFs under that directory. Its JSON result lists `clean.pdf` and `blocked.pdf`. Both read as `1234567890128`. The marked PDF has identical bytes under both policies, but specifying the approved quiet zones identifies the two intrusions and blocks confirmation. The clean and marked outputs are evaluated in separate label jobs.

This covers one upright, black-on-white standalone EAN-13 within the supported SVG/PDF profile. The synthetic marks are measured digitally. Physical print grade and production approval remain outside the example's scope.
