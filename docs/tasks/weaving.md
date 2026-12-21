# Edit four- or eight-shaft WIF drafts and search for shorter floats

Use `adp-weaving` to change a warp end’s shaft assignment or edit the treadling, derive a drawdown, and check float lengths across repeat boundaries before saving a new weaving draft. Export preserves comments, color metadata, line endings, and other accepted bytes outside the edited numeric tokens.

<a id="approved-file-pair"></a>

## Did the export change anything else?

Use [`compare-edits`](../../packages/weaving/README.md#compare-an-export-with-approved-edits) on the original WIF and a separate export. Supply the approved final assignments in `--allowed-edits`. For example, if pick 2 must use treadle 3 and nothing else may change, pass `[{"section":"TREADLING","index":2,"value":3}]`. An empty array requires identical bytes.

Keep the original hash recorded at import. A matching pair can belong to another draft. Before accepting the result, compare `result.original_sha256` with that import record and `result.exported_sha256` with the export record. Stop if either record is missing or differs.

| Result | Next step |
| --- | --- |
| `ok: false` | Check the source, the rules and file access. There is no comparison verdict. |
| `ok: true` and `result.matches: false` | Stop. Inspect `first_mismatch` for a missing edit or an unexpected change, such as an altered color. Keep both files and correct the export from the approved source. |
| `ok: true` and `result.matches: true` | Match the reported file hashes to the import and export records. Check the drawdown and use `verify` separately for the required float limits. |

The byte offset starts at zero. Line numbers and byte columns start at one. A byte match alone says nothing about whether a float crosses a repeat boundary.

### Can the same drawdown hide a file change?

Yes. In a separate four-shaft test, we used a CRLF copy of the [repeat-boundary draft](../../packages/weaving/examples/repeat-boundary.wif) and approved only pick 2 on treadle 4. The export with the original line endings matched. Converting its 74 line endings to LF kept the parsed draft unchanged, but the comparison failed at byte 82 (line 1, byte column 83). The expected byte was 13 and the file contained 10.

If preserving the original file matters, compare the bytes before opening and saving in a text editor. An ordinary Git diff detected this change in the test. A text comparison with `--ignore-cr-at-eol` hid it. Keep the original and recreate the export with its original line endings.

## Workflows in 0.1.0a6

- Compare a source WIF with an export and an explicit list of intended edits.
- **Experimental** - Protect selected drawdown crossings during a treadling search.
- Search for treadling changes that meet float limits across repeat boundaries.
- **Experimental** — Edit a four- or eight-shaft WIF while preserving metadata and color assignments.

Up to three selected picks and four allowed treadles per pick for bounded search. See the [CLI examples and input constraints](../../packages/weaving/README.md) before running. Choose another route for shaft counts other than four or eight, sparse assignments or multiple assignments per end or pick.

## Inputs and limits

The WIF 1.1 profile accepts ASCII or UTF-8, including an optional UTF-8 BOM, up to 1 MiB. It requires four or eight shafts, 1–8 treadles, at most 400 ends and 400 picks, explicit rising or sinking shed, dense threading, tie-up and treadling, one shaft per end, one treadle per pick, and RGB range `0,255` when a palette is supplied. A treadle may tie up several distinct shafts. Output is WIF and JSON drawdown and float reports. Choose another route for liftplan or dual encoding, sparse loom assignments, multiple shafts per warp end or multiple treadles per pick, other shaft counts, new draft generation, or loom control.

## Compose and check the edit

Use `import` to establish the current revision, `rethread` to propose a shaft change, and `patch` to change the picks on that candidate. Use `derive` for the drawdown and `verify --max-float N` for both fabric faces. Add `--periodic-ends` or `--periodic-picks` for the repeat directions the task needs. If the float policy rejects an unbounded or over-limit run, try an allowed alternative from the appropriate prior reference and verify that candidate. Commit with its passing evidence and export the accepted revision.

The CLI connects WIF token edits, drawdown derivation, repeat-aware float checks, and workspace revisions. The caller supplies the float policy and allowed alternates.

## Install 0.1.0a6 from alpha 10

Use Python 3.10 or later. The export directory must exist on a local filesystem with hard-link support. Download and verify the archive before installing. [Package archive](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_weaving-0.1.0a6-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

```sh
python -m pip install ./agent_domain_weaving-0.1.0a6-py3-none-any.whl
adp-weaving capabilities
```

[Tagged capability JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/weaving/src/agent_domain_weaving/capability.json) · [Setup and command examples for this release](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/weaving/README.md) · [Tagged synthetic task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/weaving/examples/shaft-reassignment-task.md) · [Platform overview](../platforms/weaving.md)

## Historical consumer evidence

A fresh consumer installed the alpha.3 wheel and completed one supplied synthetic draft task. An independent parser confirmed the drawdown and repeating floats, and a byte comparison confirmed that only the requested numeric values changed. [Alpha.3 results](../alpha3-consumer-results.md#results)

## Complete colors without a default

The current package accepts an omitted `WARP.Color` or `WEFT.Color` only when every corresponding end or pick has a valid explicit palette entry. It validates any supplied default and rejects an incomplete list without a default. It does not invent colors, add headers or loosen the four-shaft structural profile. Saved failed alpha3 requests replay their original failure; use a new operation ID for a new attempt after upgrading. [Targeted archive and compatibility verification](../verification-alpha6.md)
