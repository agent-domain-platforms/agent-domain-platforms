# Weaving · 0.1.0a2

Release candidate for the Alpha 2 repository release. Distribution links below are planned until the release is published.

## Changes

- `rethread` creates an immutable candidate that reassigns one existing end to one existing shaft in a 4-shaft WIF.
- `rethread` and `patch` accept the current committed revision or a candidate based on it. Receipts identify the input snapshot, committed base and changed tokens. A failed candidate can be inspected, then an earlier candidate can be used to continue the work.
- Drawdown and float evidence attach to the exact candidate. A passing artifact for another candidate cannot authorize the commit. Existing workspace schema and operation ID retry rules are retained.
- The consumer trial found that `rethread --help` failed to print the shaft range on Windows with redirected CP949 output. The help uses an ASCII hyphen for that range, and a subprocess check exercises the same output encoding.

## Verification

On Windows with CPython 3.12, the combined edit matched an independently specified drawdown and the exact expected WIF bytes. The first candidate failed the repeated float policy and the alternate candidate committed. The two README workflows also ran successfully. The CLI tests include a check for help with redirected CP949 output.

The upgrade check opened an Alpha 1 workspace with Alpha 2, replayed the historical receipt, rejected conflicting input, and committed a candidate using its Alpha 1 evidence. It also resumed an export interrupted after the file link was created, preserving the original output and completing the receipt. [Reproducible checks](README.md#verify-the-package)

An independent consumer completed the [public task](examples/shaft-reassignment-task.md) with the earlier Alpha 2 wheel after switching help output to UTF-8. The consumer recovered from the failed candidate and independently confirmed that the exported WIF differed from the input at exactly two byte offsets.

## Supported scope

The supported profile is local WIF 1.1 with four shafts, dense single assignments, and the limits in the [capability card](src/agent_domain_weaving/capability.json). Export requires an existing output directory on a filesystem with hard-link support. Unknown accepted metadata is preserved as bytes. Liftplan, other shaft counts, structural conversion, and physical loom operation are outside this release. Power-loss durability and Agent discovery, selection and reuse rates remain unverified.

## Installation

The wheel requires Python 3.10 or newer and has no third-party runtime dependencies. Install a downloaded wheel in a virtual environment.

```powershell
python -m pip install --no-index --no-deps ./agent_domain_weaving-0.1.0a2-py3-none-any.whl
adp-weaving --version
```

Planned download locations are the [Alpha 2 release page](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2), [wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_weaving-0.1.0a2-py3-none-any.whl) and [source archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_weaving-0.1.0a2.tar.gz).
