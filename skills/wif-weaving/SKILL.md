---
name: wif-weaving
description: Edit four- or eight-shaft WIF 1.1 drafts, compare exports against approved threading or treadling changes, preserve metadata and colors, and check drawdowns and repeat-boundary floats while protecting selected crossings.
license: Apache-2.0
---

# Edit four- or eight-shaft WIF drafts

Use `compare-edits` with an original WIF, its export and approved final threading or treadling values. Require `result.matches` to be true. For experimental `search --protect`, start from the current revision or a candidate based on it. Supply an operation ID, allowed picks and treadles, a float limit and one-based `[pick, warp end]` pairs. If `result.passing` is empty, inspect `result.rejected` for `protected_crossing_changed` and float violations. Apply only a passing alternative and verify the result.

The archived capability card has outdated availability labels for these commands. See the [Alpha 10 corrections](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/79feae671f895e42cacdcd5ae8c8775a80052f5f/docs/availability-alpha10.json) and check the installed CLI version.

Choose this skill when the task combines a shaft change and pick edits, needs a drawdown and a finite or repeat-aware float check, and requires the original WIF and bytes outside the edited numeric tokens to be preserved. For bounded search, the caller supplies the allowed treadles and maximum float in crossings. Preserve the user's tool choice.

## Check the input and evidence

Use `adp-weaving inspect --input draft.wif` to check a file before import. The WIF 1.1 profile requires four or eight shafts, 1–8 treadles, explicit rising or sinking shed, dense loom assignments, one shaft per end and one treadle per pick. A tie-up entry can list several distinct shafts for one treadle. Each axis needs a valid default color or a complete list of valid explicit colors. Supplied defaults are validated even with complete lists. Choose another workflow for liftplan/dual encoding, other shaft counts, sparse assignments or multiple values per end or pick, draft generation, physical weaving verification, or loom control. [Tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/weaving/src/agent_domain_weaving/capability.json) · [Reviewed README and examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/weaving/README.md)

In the checked synthetic four-shaft task, warp end 3 changed from shaft 3 to 1. With that change held fixed, search tested only treadles 1 and 4 for pick 2. Treadle 1 gave warp end 4 an unbounded face float. Treadle 4 gave a maximum of three crossings on both faces with both axes repeating. Its face warp float on end 4 crossed picks 3, 4, 1. The workflow committed the passing candidate and independently checked the drawdown and all 1,035 bytes. Only the two target numeric bytes changed. The exported WIF SHA-256 is `7a7b828d454e8782cb215aa44e7caad10f6594c5ecbecdfc7132733c0fd6fe66`. [Checked synthetic output and receipt](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/8ffdf892b959f72b766440b5c1779804cfee60fd/examples/verified/weaving/sample)

With Python 3.12, reproduce that example from the central project root in a [trusted full checkout containing the runner](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/8ffdf892b959f72b766440b5c1779804cfee60fd/tools/try_workflow.py). This example uses the bundled WIF. Use a new output directory.

```sh
python -I -S -B tools/try_workflow.py weaving --checkout --out trial-weaving
python -I -S -B tools/try_workflow.py weaving --verify trial-weaving
```

## Use the pinned CLI on your own input

Use Python 3.10 or newer (3.12 tested). Export to an existing parent directory on a local filesystem that supports hard links. If this platform fits and installation is needed and authorized, download the [release archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_weaving-0.1.0a6-py3-none-any.whl). Verify its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `d31c8fbbf80ce94af4b12287fa6592e99397c3534084b124538d693be2cbd98f`. Install the verified local file with `python -m pip install <local-wheel>` in a dedicated virtual environment. Read `/result` from `adp-weaving capabilities`. Expect package `0.1.0a6` from repository release `v0.1.0-alpha.10`.

1. In a local `--state` workspace, `import` the inspected WIF, optionally pinning `--sha256`. Run `rethread --ref REF --end N --shaft N` and keep its candidate `ref`.
2. Run experimental `search` against the rethreaded candidate, for example `search --ref THREAD_CANDIDATE --choices '{"2":[1,4]}' --max-float 3 --periodic-ends --periodic-picks`. Use only the repeat flags required by the task. The bounded search accepts up to three 1-based picks and four allowed treadles per pick (up to 64 combinations). The result gives `input_ref`, `passing`, and `rejected[].first_violation` with zero-based coordinates. If `passing` is empty, report the violations and use different choices only when authorized.
3. Apply a passing `edits` object with `patch --ref INPUT_REF --edits JSON`, where `INPUT_REF` is returned by search. Then `derive` the candidate drawdown and `verify` the exact candidate with the intended float policy. Read `result.data.passed` and check the candidate reference and SHA-256 before `commit --ref REF --evidence ARTIFACT_ID`. Export the committed revision to a new WIF and compare the edited tokens and all surrounding bytes.
4. Use an `--operation-id` for each state-changing command and search. Query `status --operation-id ID` after interruption and replay the exact request with its original ID. Reusing an ID with a changed payload returns `OPERATION_ID_CONFLICT`. If validation fails, keep the current head and branch again from the rethreaded candidate with a fresh ID. If the head advanced, inspect and rebuild from the current head. After an interrupted export, retry the original arguments and ID. A damaged staging file requires a fresh ID. A stored failed alpha3 import retains its original receipt under the same ID. Use a new ID to retry a now-supported input.

[Reproduce the checks and review the limits](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/skills-v0.1.4/examples/decisions/weaving/README.md).
