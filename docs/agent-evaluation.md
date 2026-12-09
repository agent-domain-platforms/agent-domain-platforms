# Agent discovery, selection and composition evaluation

The platform is intended to be chosen by agents. Machine-readable documentation is an input to that goal, not proof of adoption.

## Separate questions

| Question | Test | What it can establish |
| --- | --- | --- |
| Can an agent discover it? | Give a task and a neutral catalog/search surface; do not name the desired platform | Discovery in that specific surface and condition |
| Will it choose appropriately? | Present suitable and unsuitable tasks with equal tool exposure | Selection and abstention accuracy in the tested candidate set |
| Can it compose work? | Ask for an outcome requiring multiple operations and a failed intermediate candidate | Correct state/evidence use, recovery and completed output |
| Does the output meet the task? | Evaluate final artifacts using independent checks and predetermined expectations | Quality within the supported profile |
| Does it reduce work? | Compare to the same underlying engines/checkers with state coordination left to the agent | Calls, retries, stale evidence, time and token cost under the tested setup |

## Small first experiment

After install/workflow tests pass, use the two published workflows per domain as a composition pilot. Keep task wording separate from implementation-specific command hints. Compare a platform path to a direct engine/checker path using the same input and output expectations. Record every attempted run, including failures, unsupported-task refusals and installation failures. Report cold and warm conditions separately.

A proposed broader matrix and repeated comparison runs are **plans, not completed evidence**. The alpha release gate does not require executing the full earlier market-selection campaign. Any small agent usability trial must be labeled as such and must not be described as proof of internet discovery, competitive preference or market share.

## Public discovery surface

The repository README links to each domain's capabilities, supported profiles, installation and examples. Capability cards expose machine-readable operation and limitation information. Public release assets make the exact tested code retrievable. A useful next test is whether an agent starting from a task finds that documentation, rejects unsuitable profiles, and succeeds without bespoke instructions from the implementation author.

## Reporting

Record model/version, task, available candidates, discoverability surface, warm/cold condition, selected operations, failures, final revision/artifact hashes and independent result. Measure discovery, appropriate selection and quality separately, plus their joint success. Never count a forced invocation as voluntary selection.
