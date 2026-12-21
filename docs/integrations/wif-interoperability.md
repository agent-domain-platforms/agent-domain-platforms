# Exchange four-shaft WIF with Weave Generator

The [Alpha 10 exchange result](wif-exchange-result.json) records a round trip between `weaving-wif` (CLI `adp-weaving` 0.1.0a6) and Weave Generator 1.0.0. Both tools produced the same 4 × 4 drawdown. Saving again in Weave Generator removed production settings and notes. Keep the original WIF and the CLI export if those fields matter.

| File | What the check established |
| --- | --- |
| Bundled WIF | The upstream reader rejected a private free-form line and then an inline comment. The original file remained unchanged. |
| CLI export | Compared with the separately staged input, exactly two digits changed. Warp end 3 moved from shaft 3 to 1 and pick 2 from treadle 2 to 4. |
| Weave Generator export | The threading, tie-up, treadling and palette survived. The file lost three whole-line comments, the TEXT and PRIVATE SYNTHETIC sections, and both sets of units, spacing and thickness. |

For a repeating float and WIF comments, start with the [weaving-wif byte comparison](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/preserve-wif/). The [0.1.0a6 result](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/preserve-wif/verification.json) covers the native CLI edit. The [earlier walkthrough](../../examples/decisions/weaving/README.md) describes the 0.1.0a5 run.

Use [the runnable recipe](../../integrations/wif-interoperability/check.py) to check a four-shaft treadled draft in both `adp-weaving` and Weave Generator 1.0.0. The recipe runs the released CLI and the upstream WIF reader, writer and drawdown engine.

## Run the recipe

Use Python 3.12 and an activated virtual environment. Download the [weaving alpha.10 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_weaving-0.1.0a6-py3-none-any.whl) and match its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS).

Download and unpack the [pinned Weave Generator source](https://github.com/TrumanFung/Weave-Generator/archive/391fd1e962642045432e129e28a665b62355117f.zip) outside the repository. The tested archive's SHA-256 is `926b640f4bc44c3b4b540abed63614dc19352bf40a5794d5ee42b606884db68a`. Pass the extracted directory containing `weavegen/` as the second argument. The first argument must be a fresh path on a local hard-link-capable filesystem with an existing parent.

```sh
python -m pip install ./agent_domain_weaving-0.1.0a6-py3-none-any.whl numpy==2.5.5
```

Before running the recipe, use `adp-weaving capabilities` and check that `/result/version` is `0.1.0a6`. Stop if the version differs.

```sh
python integrations/wif-interoperability/check.py wif-output /path/to/extracted-weave-generator
```

The example first checks Weave Generator's rejection of a free-form private line and an inline comment after a treadle number. It stages a separate input for the shared profile with those lines represented as whole-line comments. The [bundled source](../../packages/weaving/examples/repeat-boundary.wif) stays intact. In the staged draft, `adp-weaving` changes warp end 3 to shaft 1, rejects treadle 1 for pick 2 under the periodic float limit, and commits treadle 4 with passing evidence. The script checks that the CLI changed exactly the two intended numeric tokens in the staged draft. It compares both programs' drawdowns before and after the edit. Finally, Weave Generator writes its own WIF and the CLI reads the same threading, treadling, tie-up, rising shed and colors. [Weave Generator WIF code](https://github.com/TrumanFung/Weave-Generator/blob/391fd1e962642045432e129e28a665b62355117f/weavegen/io/wif.py)

## Locate a float in the drawdown

Use the bundled `repeat-boundary.wif` directly with `adp-weaving 0.1.0a6` to locate floats on the original draft. Run these commands from the repository root with a fresh state directory. `derive` returns the matrix, and `verify` checks floats on that same revision and drawdown.

```sh
state=float-location-state
result_field() {
  python -c 'import json, sys; print(json.load(sys.stdin)["result"][sys.argv[1]])' "$1"
}
ref=$(adp-weaving --state "$state" import --input packages/weaving/examples/repeat-boundary.wif \
  --operation-id float-location-import | result_field ref)
drawdown=$(adp-weaving --state "$state" derive --ref "$ref" \
  --operation-id float-location-drawdown | result_field artifact_id)
adp-weaving --state "$state" verify --ref "$ref" --drawdown "$drawdown" \
  --max-float 2 --periodic-ends --periodic-picks --operation-id float-location-repeat
```

In the [captured JSON response](../../integrations/wif-interoperability/float-location-example.json), `ok: true` means the command ran. `result.data.passed: false` means the draft exceeded the requested limit. `result.data.runs` contains all detected runs on both faces. With an explicit limit, `result.data.violations` contains the unbounded runs and bounded runs whose length exceeds the limit. A bounded run equal to the limit passes.

The drawdown's `data.matrix[row][column]` is indexed by pick, then warp end. `warp_on_top: 1` means a cell of `1` has warp on the face and weft on the back. A cell of `0` has weft on the face and warp on the back. The verification's `data.index_base` is `0`. Add one when matching indices to the WIF's end and pick numbers or to the edit commands. Use the same revision and drawdown for both the matrix and the report.

| Float `kind` | `thread` identifies | `start` and `length` follow | Repeat option |
| --- | --- | --- | --- |
| `warp` | Warp end, a matrix column | Picks, down the rows | `--periodic-picks` joins the last and first picks |
| `weft` | Pick, a matrix row | Warp ends, across the columns | `--periodic-ends` joins the last and first ends |

In this 4 × 4 drawdown, the original passes a limit of 2 with finite boundaries. With both repeats enabled, the CLI reports these bounded runs. For a record with `wraps: true`, continue at index `0` after the last row or column along the run's axis.

| Actual record fields | How to read the location | Where it appears |
| --- | --- | --- |
| `warp`, `back`, `thread: 2`, `start: 2`, `length: 3` | Warp end 3 on the back through picks 3 → 4 → 1. Matrix column 2, rows 2 → 3 → 0. | `runs` and `violations` |
| `warp`, `face`, `thread: 3`, `start: 2`, `length: 3` | Warp end 4 on the face through picks 3 → 4 → 1. Matrix column 3, rows 2 → 3 → 0. | `runs` and `violations` |
| `weft`, `face`, `thread: 1`, `start: 3`, `length: 2` | Pick 2 on the face across warp ends 4 → 1. Matrix row 1, columns 3 → 0. | `runs` only |

**A run can be unbounded under repetition.** In the [shaft-reassignment task](../../packages/weaving/examples/shaft-reassignment-task.md), move end 3 to shaft 1 and try treadle 1 for pick 2. At limit 3 the CLI reports `kind: "warp"`, `side: "face"`, `thread: 3`, `start: 0`, `length: null`, `wraps: true`, and `unbound: true`. Warp end 4 stays on the face through every pick and into every repeat. `start: 0` represents the whole repeating lane in this case. There is no unique starting crossing. On the same candidate with finite boundaries, the CLI reports a bounded run of length 4. Branch from the same shaft reassignment and try the task's allowed treadle 4 for pick 2. Verify that new candidate before committing. It passes the periodic limit of 3 on this fixture.

The JSON locates runs in the drawdown. Derive individual cells from the matrix and run fields when needed. Viewer screen coordinates and physical lengths are outside this output. The limit counts crossings and does not establish a safe float length for a particular yarn or fabric. The example uses the supported four-shaft profile.

## Observed scope

We ran the 0.1.0a6 wheel on Windows with Python 3.12.0, Weave Generator 1.0.0 and NumPy 2.5.5. We checked the cached upstream files against recorded hashes. The run used the reader and writer directly, without the GUI or a loom. The staged input and CLI output matched the earlier 0.1.0a5 run byte for byte. The upstream writer includes a date, so its output digest can change between runs. [Earlier 0.1.0a3 run](../../integrations/wif-interoperability/observed.json)

This result covers one synthetic rising-shed, four-shaft treadled draft. The CLI checked periodic floats. The independent comparison checked interlacements. The semicolon inside the TEXT section's `Notes` value is part of the note. Count only whole-line comments when checking how many comment lines the external writer dropped from this fixture.
