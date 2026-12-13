# Edit and verify a four-shaft WIF draft

## Workflows in 0.1.0a5

- Search for treadling changes that meet float limits across repeat boundaries.
- **Experimental** — Edit a four- or eight-shaft WIF while preserving metadata and color assignments.

Up to three selected picks and four allowed treadles per pick for bounded search. See the [CLI examples and input constraints](../../packages/weaving/README.md) before running. Choose another route for shaft counts other than four or eight, sparse assignments or multiple assignments per end or pick.

## Original profile and earlier checks

Use `agent-domain-weaving` when an agent needs to change a shaft assignment or specific picks, check the resulting floats, and return a new WIF with its original metadata and formatting intact. It also supports drawdown and float audits without editing the draft. The `derive` and `verify` commands save their reports in the workspace. [Capability card](../../packages/weaving/src/agent_domain_weaving/capability.json)

The broader platform is designed around a shared draft state that connects threading, tie-up, treadling, yarn and color, loom profiles, and provenance. Generation, structural conversion, further loom profiles, and production rules are expansion areas. Alpha 4 (`0.1.0a4`, repository alpha.6) exercises that design through local edits and analysis of an existing draft.

## Check whether the task fits

Run `adp-weaving inspect --input draft.wif` before editing. The profile accepts WIF 1.1 in ASCII or UTF-8, including an optional BOM. It requires four shafts, an explicit shed direction, consistent section declarations, dense loom assignments, one shaft per end, and one treadle per pick. Limits are eight treadles, 400 ends, 400 picks, and 1 MiB. RGB range `0,255` accepts spaces or tabs around the comma and rejects split digits such as `0,2 55`.

Choose a different tool for liftplan or dual encoding, sparse or multiple loom assignments, other shaft counts, or physical loom control. The available outputs are a new WIF and JSON drawdown and float reports. The WIF writer changes only the requested numeric tokens. Comments, line endings, colors, and accepted opaque metadata stay byte-identical.

## Compose edits and recover from a failed check

`import` establishes a committed revision. `rethread` proposes a shaft assignment and returns a candidate `ref` that `patch` can use for treadling changes. `derive` records the drawdown. `verify --max-float N` checks both faces and binds its report to the exact candidate. Use `--periodic-ends` and/or `--periodic-picks` to include joins across the chosen repeat boundaries. If verification finds an unbounded float or one above the limit, the committed revision stays in place. The agent can branch from the earlier shaft reassignment and try an allowed pick value, then verify the new candidate before `commit --evidence ARTIFACT_ID` and `export`.

The SQLite workspace keeps revision and artifact IDs between non-interactive JSON calls. Use `status` to look up an operation receipt. Repeating the same operation ID and arguments retrieves the recorded outcome or resumes a pending export. Different arguments under the same ID produce a conflict. The output directory must exist on a filesystem with hard-link support. [Tagged shaft-reassignment task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.6/packages/weaving/examples/shaft-reassignment-task.md)

## Install weaving 0.1.0a4 from repository alpha.6

Download the wheel from GitHub and verify it against the matching release files. The CLI runs locally on Python 3.10 or later with no third-party runtime dependencies. [Wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.6/agent_domain_weaving-0.1.0a4-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.6/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.6/SHA256SUMS)

```powershell
python -m venv .venv
Get-FileHash -Algorithm SHA256 .\agent_domain_weaving-0.1.0a4-py3-none-any.whl
.\.venv\Scripts\python -m pip install --no-index --no-deps .\agent_domain_weaving-0.1.0a4-py3-none-any.whl
.\.venv\Scripts\adp-weaving --version
.\.venv\Scripts\adp-weaving capabilities
```

[Installation and worked commands](../../packages/weaving/README.md#install-and-build)

## Historical alpha.3 checks

The downloaded wheel was installed and its version and capability response were checked. A separate installed-source-archive test used one supplied synthetic draft. It rejected an unbounded repeating float and stale evidence, accepted the alternate candidate, and changed exactly two requested bytes in the 1,305-byte output. A separate parser matched the drawdown and floats. `dtx-to-wif 4.7.1` read the exact output through an explicit UTF-8-sig text stream. The reader's default Windows CP949 decoding failed on the preserved BOM. These results cover the named package and fixture. Public discovery, voluntary selection, adoption, and physical weaving are outside their scope. [Verification report](../verification-alpha3.md) · [Workflow evidence](../alpha3-workflow-results.json) · [Archive evidence](../alpha3-artifact-verification.json)

## Complete colors without a default

The current package accepts an omitted `WARP.Color` or `WEFT.Color` only when every corresponding end or pick has a valid explicit palette entry. It validates any supplied default and rejects an incomplete list without a default. It does not invent colors, add headers or loosen the four-shaft structural profile. Saved failed alpha3 requests replay their original failure; use a new operation ID for a new attempt after upgrading. [Targeted archive and compatibility verification](../verification-alpha6.md)
