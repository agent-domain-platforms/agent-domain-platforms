# Agent discovery entry and ecosystem submissions, December 10

For the later alpha 4 correction, completed 17:00 discovery trial and 17:30 submission review, see the [December 10 results](dec10-results.ko.md). The dated observations below remain unchanged.

This is an interim record through **12:56 KST on December 10, 2026**. The alpha 3 release and public-archive checks finished before their planned window, so the accepted schedule's provision to advance completed stages was used for the public entry updates and ecosystem submissions. The name-free discovery trial remains scheduled for 17:00 KST, followed by the final review at 18:00. Neither has run as of this record.

## Public release and entry

[Alpha 3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3) was published at 11:57:30 KST. Five fresh capability installations and five supplied-package synthetic workflows passed. These are release checks with known packages, not evidence of independent discovery, preference or adoption. [Verification and limits](verification-alpha3.md)

All five [platform introductions](catalog.md) now describe task fit, accepted inputs, outputs, composable operations, state and recovery requirements, reasons to choose another route, and installation of the verified release. The [machine-readable index](../capabilities.json) adds `selection_hints` while preserving the existing archive URLs, digests and command arguments. Versioned capability cards remain authoritative for the installed archive. The five implementations and supported profiles are unchanged by this entry update.

The entry changes are in commit `71bc8ae4dfd33c2cd77cea0754d0ed3c0d906b33`. [Ubuntu and Windows CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48464159351) passed. Anonymous requests at 12:42 KST returned the committed bytes of all eight entry files: the README, platform index, catalog and five introductions.

The [organization profile](https://github.com/agent-domain-platforms) was published at 12:25 KST through the public [.github repository](https://github.com/agent-domain-platforms/.github). Its rendered page and raw README were checked at 12:26. The project homepage now points to the catalog, and repository topics include the supported WIF, PDF, SVG and DXF formats. These are accessible entry routes, not a claim that web search or an external directory has indexed them.

## Ecosystem submissions

| Route | Action and observed state | What remains unproven |
| --- | --- | --- |
| [Awesome AI CLI issue 13](https://github.com/vincentsch/awesome-ai-cli/issues/13) | Existing `adp-publishing` suggestion updated to alpha 3 at 12:29 KST; open, without a duplicate issue or comment | Maintainer acceptance, listing and agent exposure |
| [Clidex PR 34](https://github.com/syshin0116/clidex/pull/34) | Proposed `adp-weaving` Graphics entry with the exact alpha 3 wheel and SHA-256; ready for review at 12:56 KST; no reviews or comments at that readback | Upstream CI approval, review, merge, index regeneration and publication |

Both submissions disclose our connection to the project, link supported profiles and describe the verified scope. The shared GitHub entry covers all five platforms; the two external submissions are for publishing and weaving specifically.

### Clidex proposal validation

The proposal changes only `src/bin/build_index.rs` and `CHANGELOG.md`. [Own-fork CI](https://github.com/wisj98/clidex/actions/runs/48466435720) checked the exact submitted commit `2a87c387836e333733aa871d40f9c5155bf47f07`: MSRV, Cargo check, unit/fixture tests, Clippy, formatting, and integration/coverage against the existing published index passed. The separate workflow commit adds manual dispatch and four checkout pins; it does not change the job commands or dependencies.

**The overall fork CI failed.** RustSec reported five advisories and eight warnings, so the security and aggregate jobs failed. `Cargo.toml` and `Cargo.lock` are byte-identical to upstream base `9db7edd36d1800d303b01f527f7fb39e5f46bc0d`; every flagged package/version was already in that base lockfile. The PR body discloses these results. The audit was not suppressed. This is a result for Clidex's dependencies, separate from the Agent Domain Platforms release checks.

[Upstream CI](https://github.com/syshin0116/clidex/actions/runs/48465609208) requires its maintainer's approval to run the fork workflow. The [index publisher](https://github.com/syshin0116/clidex/actions/runs/48397511034) was already failing before this submission, and [upstream PR 31](https://github.com/syshin0116/clidex/pull/31) remained open at the 12:26 check. Our integration test used the existing December 5 index; it did not regenerate or publish the proposed entry. Historical alpha 2 local-overlay search rankings remain local evidence only.

The [machine-readable record](promotion-afternoon-2026-12-10.json) preserves entry checks, proposal identities and the CI audit summary.

## Scheduled discovery comparison

The [morning exploratory trials](promotion-2026-12-10.md) reported this repository in **0 of 5** candidate sets and selected it in **0 of 5** runs. This was non-exposure, not rejection after comparing the contracts.

At 17:00 KST, five fresh `gpt-6.2-sol` contexts will receive the same exact [domain task prompts](agent-discovery-tasks-2026-12-10.json), without the project name, URL, prior conversation or local workspace. They may use only public web search and documentation, with up to four queries and eight web calls each. All attempts, failures, candidate links and choices will be retained separately from the morning results. They will not install software or contact maintainers.

The comparison is exploratory: one trial per domain, tasks matched to the current narrow profiles, agent-selected queries, and a changing public web. Any difference cannot by itself establish the effect of promotion, an adoption rate or market share. Discovery, choice after exposure, executable task success, directory acceptance and organic adoption remain separate observations.
