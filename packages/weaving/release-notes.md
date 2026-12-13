# Weaving · 0.1.0a5

## Alpha 5 changes

- The experimental `search` command evaluates up to 64 caller-selected treadling combinations and reports passing edits in order of changed picks and drawdown cells. It keeps the source and head intact. Apply a chosen edit through `patch`, then verify and commit it through the existing workflow.
- The `preserving-8shaft-v0.1` profile extends the same token-preserving commands to WIF 1.1 drafts with eight shafts and up to eight treadles. The existing four-shaft profile ID, SQLite schema and operation receipts remain compatible. The eight-shaft example and independent drawdown checks use synthetic material.

## Alpha 4 changes

The four-shaft WIF profile accepts an omitted `[WARP]` or `[WEFT]` `Color` default when every item on that axis has a valid explicit palette index. A supplied default must remain valid, including when every item is explicitly colored. An absent default with an incomplete list returns `MISSING_FIELD`. The existing profile identifier, workspace schema and operation receipts are retained. Use a fresh operation ID to reevaluate a previously rejected file.

## Alpha 3 changes

The WIF palette parser now trims spaces and tabs around the two range values and the comma. The supported RGB range stays `0,255`. A spelling such as `0,2 55` or any other range returns `UNSUPPORTED_COLOR_RANGE`. A regression check covers separator whitespace, split digits, and an out-of-profile range.

## Alpha 3 source preflight

The source preflight at `f02e1f1` passed the build and all 41 repository tests on both Ubuntu and Windows, including seven weaving tests on each platform. This run tested the candidate source before the Alpha 3 version stamp. Use the release manifest and checksum file to identify and verify downloaded archives. [Source preflight](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237) · [Alpha 3 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3)

## Alpha 2 changes · December 10, 2026

- `rethread` creates an immutable candidate that reassigns one existing end to one existing shaft in a 4-shaft WIF.
- `rethread` and `patch` accept the current committed revision or a candidate based on it. Receipts identify the input snapshot, committed base and changed tokens. A failed candidate can be inspected, then an earlier candidate can be used to continue the work.
- Drawdown and float evidence attach to the exact candidate. A passing artifact for another candidate cannot authorize the commit. Existing workspace schema and operation ID retry rules are retained.
- The consumer trial found that `rethread --help` failed to print the shaft range on Windows with redirected CP949 output. The help uses an ASCII hyphen for that range, and a subprocess check exercises the same output encoding.

## Alpha 2 verification · December 10, 2026

On Windows with CPython 3.12, the combined edit matched an independently specified drawdown and the exact expected WIF bytes. The first candidate failed the repeated float policy and the alternate candidate committed. The two README workflows also ran successfully. The CLI tests include a check for help with redirected CP949 output.

The upgrade check opened an Alpha 1 workspace with Alpha 2, replayed the historical receipt, rejected conflicting input, and committed a candidate using its Alpha 1 evidence. It also resumed an export interrupted after the file link was created, preserving the original output and completing the receipt. [Reproducible checks](README.md#verify-the-package)

An independent consumer completed the [public task](examples/shaft-reassignment-task.md) with the earlier Alpha 2 wheel after switching help output to UTF-8. The consumer recovered from the failed candidate and independently confirmed that the exported WIF differed from the input at exactly two byte offsets.

## Supported scope

The supported profiles are local WIF 1.1 with four or eight shafts, dense single assignments, and the limits in the [capability card](src/agent_domain_weaving/capability.json). Export requires an existing output directory on a filesystem with hard-link support. Unknown accepted metadata is preserved as bytes. Liftplan, other shaft counts, structural conversion, and physical loom operation are outside this release. Power-loss durability remains unverified.

On December 10, 2026, five bounded public-web search trials ran without giving the agents the project name or URL. The trials covered five domains, with one trial for weaving. The platform appeared in 0/5 reported candidate sets and was selected in 0/5 trials. With no reported exposure, the exercise provides no evidence about selection after comparison. General discovery and selection rates, reuse, and real-world adoption remain unmeasured. [Trial record](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/fcb75124d7496d7d1638e0e58c2956fd9b5d3f45/docs/agent-discovery-2026-12-10.json)

## Follow-up check of the published Alpha 2 wheel · December 10, 2026

The published Alpha 2 wheel was freshly downloaded, checked against the release SHA-256, and installed on Windows with CPython 3.12. A separate Apache-2.0 synthetic WIF used four shafts, a sinking shed, six warp ends, eight picks, a UTF-8 BOM, mixed CRLF/LF/CR, sparse color overrides, and a declared opaque section. On that input, combining a shaft reassignment with a pick change produced an unbounded warp float under repeated picks. The same lane counted as a bounded length 8 under finite boundaries. The alternate passed the repeated limit of 7. At the lower limit of 5, it passed finite and ends-only checks and failed with repeated picks on a bounded seam of length 7. Separate parsing and float calculations matched the CLI. The final 1,344-byte export changed exactly the two requested numeric bytes and preserved the source.

A separate color-range check found that the Alpha 2 wheel accepted `0,2 55` by joining split digits and rejected `0` and `255` when tabs surrounded the comma. Alpha 3 incorporates the correction described above. The compatibility check covers the stated profile using a synthetic input and has no physical fabrication component. [Historical Alpha 2 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2)

## Installation

The `0.1.0a5` wheel requires Python 3.10 or newer and has no third-party runtime dependencies. For a downloaded archive, check the filename and version against its release manifest and its SHA-256 against that release's `SHA256SUMS` before installing in a virtual environment. [GitHub releases](https://github.com/agent-domain-platforms/agent-domain-platforms/releases) · [Local build instructions](README.md#install-and-build)

```powershell
python -m pip install --no-index --no-deps ./agent_domain_weaving-0.1.0a5-py3-none-any.whl
adp-weaving --version
```
