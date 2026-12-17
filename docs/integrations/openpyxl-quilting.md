# Check a quilt cutting list in an Excel workbook

A corrected pattern can still reach the cutting table with an old block count. This example uses [openpyxl](https://openpyxl.readthedocs.io/) to reopen an XLSX workbook and compare every cut with the [verified kit](../../examples/verified/quilting/sample/kit.json).

## Reproduce the check

Use a checkout of the main repository and a fresh Python virtual environment. From the repository root run the [example](../../integrations/openpyxl-quilting/check.py).

```sh
python -m pip install openpyxl==3.1.5
python integrations/openpyxl-quilting/check.py
```

The script checks the kit digest and revision against its [receipt](../../examples/verified/quilting/sample/verified-kit.json). It writes one sheet in memory, converting width and length from eighths of an inch to inches. The reopened sheet must retain all four rows across two sizes. The first row calls for 20 small-size blocks cut at 8.5 by 6.5 inches. Changing the count to 21 must set `count_change_rejected` to `true`.

## Check a new kit

The example above reads a saved kit. For a new export, use the [quilting workflow](../../packages/quilting/README.md) and run the following command on the exact JSON file you plan to use.

```sh
adp-quilting verify-export kit.json
```

Continue only if the process exits with code 0 and the JSON field `valid` is `true`. Keep the returned artifact ID and revision with the kit. The command checks the contents and recalculates the tables. To trace the kit to a particular store, look up the artifact ID with `inspect`.

We exported a new synthetic kit with CLI 0.1.0a3 and reopened the workbook with openpyxl 3.1.5. All four rows matched. Changing only `Cuts!D2` from 20 to 21 failed the workbook comparison. A mismatched verification receipt stopped the example before it created a workbook. Altering the kit digest made the CLI exit with code 2 and `export_invalid`.

In the [task catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json), use `integration_example.fresh_export_check` for the separate command. Replace each placeholder with one argument and check both the exit status and the JSON value.

## Scope

The example uses the repository's synthetic kit and writes no files. It checks cell values and units. It does not check print scaling, generate formulas or modify a pattern. To review a size change before exporting a kit, see the [quilting package](../../packages/quilting/README.md).
