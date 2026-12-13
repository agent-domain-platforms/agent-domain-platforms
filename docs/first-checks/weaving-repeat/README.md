# Eight-shaft WIF repeat-boundary check

The same synthetic WIF passes a limit of three crossings with finite edges and fails when the last pick joins the first pick. The only violation is a four-crossing face float on warp end 6.

| Boundary policy | Longest float | `result.data.passed` |
| --- | ---: | --- |
| Finite | 3 | `true` |
| Repeat across warp ends only | 3 | `true` |
| Repeat across picks only | 4 | `false` |
| Repeat across both axes | 4 | `false` |

Read the rising-shed drawdown with picks as rows and warp ends as columns. A `1` is warp on the face. The six rows are `10101110`, `01010101`, `10101010`, `01010001`, `10101110`, and `01010101`. End **6** reads `1 1 0 0 1 1`. On the finite draft, its face runs are picks **1–2** and **5–6**, each two crossings. Repeating the picks puts **5 → 6 → 1 → 2** in one four-crossing run. Repeating the warp ends joins the width edges along the weft, so that option alone does not join these two runs on the warp.

The repeating-picks record has `kind: "warp"`, `side: "face"`, `thread: 5`, `start: 4`, `length: 4`, `wraps: true`, and `unbound: false`. `thread` and `start` are zero-based and refer here to end 6 and pick 5. The `verify` process exited 0 even on the failed check. Inspect `result.data.passed` for the verdict.

Verified on the retained public Alpha 9 `adp-weaving 0.1.0a5` wheel. An independent parser expanded the tie-up into the drawdown and grouped each rotated periodic lane. All records agreed with the CLI under all four policies. The same revision and drawdown were used for every check. The source and committed revision stayed intact.

With `adp-weaving` on PATH, run from this folder in PowerShell using a fresh state directory.

```powershell
$rev = adp-weaving --state seam-check import --input eight-shaft-seam.wif --operation-id load-eight | ConvertFrom-Json
$draw = adp-weaving --state seam-check derive --ref $rev.result.ref --operation-id derive-eight | ConvertFrom-Json
adp-weaving --state seam-check verify --ref $rev.result.ref --drawdown $draw.result.artifact_id --max-float 3 --operation-id finite
adp-weaving --state seam-check verify --ref $rev.result.ref --drawdown $draw.result.artifact_id --max-float 3 --periodic-ends --operation-id ends-only
adp-weaving --state seam-check verify --ref $rev.result.ref --drawdown $draw.result.artifact_id --max-float 3 --periodic-picks --operation-id picks-only
adp-weaving --state seam-check verify --ref $rev.result.ref --drawdown $draw.result.artifact_id --max-float 3 --periodic-ends --periodic-picks --operation-id both-axes
```

[Eight-shaft synthetic WIF](eight-shaft-seam.wif) · [Wheel and file hashes, drawdown and check results](verification.json)

This is a digital WIF check using an original Apache-2.0 synthetic draft. The limit is a count of crossings. Physical weaving, yarn behavior, and loom control were outside this check.
