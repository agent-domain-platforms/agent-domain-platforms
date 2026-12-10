# Edit a four-shaft WIF draft and check repeating floats without losing metadata

Use `adp-weaving` to change a warp end’s shaft assignment or edit the treadling, derive a drawdown, and check float lengths across repeat boundaries before saving a new weaving draft. Export preserves comments, color metadata, line endings, and other accepted bytes outside the edited numeric tokens.

## Inputs and limits

The WIF 1.1 profile accepts ASCII or UTF-8, including an optional UTF-8 BOM, up to 1 MiB. It requires exactly four shafts, 1–8 treadles, at most 400 ends and 400 picks, explicit rising or sinking shed, dense threading, tie-up and treadling, one shaft per end, one treadle per pick, and RGB range `0,255` when a palette is supplied. Output is WIF and JSON drawdown and float reports. Choose another route for liftplan or dual encoding, sparse or multiple loom assignments, other shaft counts, new draft generation, or loom control.

## Compose and check the edit

Use `import` to establish the current revision, `rethread` to propose a shaft change, and `patch` to change the picks on that candidate. Use `derive` for the drawdown and `verify --max-float N` for both fabric faces. Add `--periodic-ends` or `--periodic-picks` for the repeat directions the task needs. If the float policy rejects an unbounded or over-limit run, try an allowed alternative from the appropriate prior reference and verify that candidate. Commit with its passing evidence and export the accepted revision.

The CLI connects WIF token edits, drawdown derivation, repeat-aware float checks, and workspace revisions. The caller supplies the float policy and allowed alternates.

## Install the public alpha.3 package

Use Python 3.10 or later. The export directory must exist on a local filesystem with hard-link support. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent_domain_weaving-0.1.0a3-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS)

```sh
python -m pip install ./agent_domain_weaving-0.1.0a3-py3-none-any.whl
adp-weaving capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.3/packages/weaving/src/agent_domain_weaving/capability.json) · [Tagged README and command examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/weaving/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/weaving/examples/shaft-reassignment-task.md) · [Platform overview](../platforms/weaving.md)

## Public consumer evidence

A fresh consumer installed the alpha.3 wheel and completed one supplied synthetic draft task. An independent parser confirmed the drawdown and repeating floats, and a byte comparison confirmed that only the requested numeric values changed. [Alpha.3 results](../alpha3-consumer-results.md#results)
