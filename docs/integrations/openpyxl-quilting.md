# Check a quilt cutting list in an Excel workbook

A corrected pattern can still reach the cutting table with an old block count. This example uses [openpyxl](https://openpyxl.readthedocs.io/) to reopen an XLSX workbook and compare every cut with the [verified kit](../../examples/verified/quilting/sample/kit.json).

## Reproduce the check

Use a checkout of the main repository and a fresh Python virtual environment. From the repository root run the [example](../../integrations/openpyxl-quilting/check.py).

```sh
python -m pip install openpyxl==3.1.5
python integrations/openpyxl-quilting/check.py
```

The script checks the kit digest and revision against its [receipt](../../examples/verified/quilting/sample/verified-kit.json). It writes one sheet in memory, converting width and length from eighths of an inch to inches. The reopened sheet must retain all four rows across two sizes. The first row calls for 20 small-size blocks cut at 8.5 by 6.5 inches. Changing the count to 21 must set `count_change_rejected` to `true`.

## Scope

The example uses the repository's synthetic kit and writes no files. It checks cell values and units. It does not check print scaling, generate formulas or modify a pattern. To review a size change before exporting a kit, see the [quilting package](../../packages/quilting/README.md).
