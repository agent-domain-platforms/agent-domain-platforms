# Four-shaft WIF edit, search, and verification

With `adp-weaving` 0.1.0a5, a synthetic four-shaft WIF moved warp end 3 from shaft 3 to 1 and changed pick 2 from treadle 2 to 4. The search compared only the caller's treadles 1 and 4 for pick 2. The resulting WIF passed a limit of three crossings on both faces with both repeat directions enabled. Of 1,035 bytes, only the two edited numbers changed.

## Candidate selection and repeat boundary

- `rethread` created a candidate. The search returned that candidate's `input_ref` and byte SHA-256. A check of the workspace head confirmed it still pointed to the original revision.
- On that rethreaded candidate, treadle 1 put the fourth warp end above all four picks: `[1, 1, 1, 1]`. With pick repeats it never crosses back. The rejection reports `kind: "warp"`, `side: "face"`, `thread: 3`, `start: 0`, `wraps: true`, `unbound: true`, and `length: null`.
- Treadle 4 made the same column `[1, 0, 1, 1]`. Its wrapped face float spans picks 3, 4, 1, reported as `thread: 3`, `start: 2`, `length: 3`, `wraps: true`, and `unbound: false`. Edit inputs use 1-based end and pick numbers. The report uses 0-based coordinates.
- `patch` applied the passing edit to the search's `input_ref`, keeping the shaft change. The checked drawdown was `[[1,0,1,1],[1,0,1,0],[0,1,0,1],[1,0,1,1]]`. `verify` recorded a passing report tied to the exact candidate bytes. The workflow committed that candidate, checked the new head, and exported WIF and JSON.
- Replay with the exact search arguments and operation ID returned the same result with `replayed: true`. Reusing the ID with different choices returned `OPERATION_ID_CONFLICT`. For a changed request, use a fresh ID. If the head changed, inspect it and rebuild the candidate.

A separate byte comparison found zero-based offsets 677 (`3` → `1`) and 735 (`2` → `4`). Every other byte matched, including the colors and palette, inline comment, spacing, line endings, text metadata, and private section. The input SHA-256 stayed `b7796096347941d3cee3a822dafa930781034577dd68012d9cb34f8b49764d7e`. The exported WIF SHA-256 was `7a7b828d454e8782cb215aa44e7caad10f6594c5ecbecdfc7132733c0fd6fe66`. The checkout run's three artifacts also matched the previously installed Alpha 9 workflow outputs byte for byte. [Input WIF](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/8ffdf892b959f72b766440b5c1779804cfee60fd/packages/weaving/examples/repeat-boundary.wif) · [Sample output files and SHA-256 receipt](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/8ffdf892b959f72b766440b5c1779804cfee60fd/examples/verified/weaving/sample)

## Reproduce from the central repository root

Use Python 3.12 and a trusted full checkout at `8ffdf892b959f72b766440b5c1779804cfee60fd` or a later compatible commit. Choose a new output directory with an existing parent on a local filesystem that supports hard links. The checkout run uses the bundled fixture and source CLI without installing or downloading a package.

```sh
python -I -S -B tools/try_workflow.py weaving --checkout --out trial-weaving
python -I -S -B tools/try_workflow.py weaving --verify trial-weaving
```

The run checks the current revision, the independent drawdown and the exact byte delta. The second command checks the saved receipt against its three files. Look for `ok: true` in the run and `verified: true`, `matched_files: 3` in the recheck. For the selected candidate, read `data.passed` in `float-check.json`. [Workflow source](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/8ffdf892b959f72b766440b5c1779804cfee60fd/examples/verified/weaving/run.py) · [Tagged CLI contract and own-file examples](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/weaving/README.md)

This evidence covers one synthetic four-shaft draft. Check the tagged profile and inspect a real input before selecting the tool. Liftplan or dual encoding, unsupported shaft counts, sparse or multiple shaft/treadle assignments, and physical weaving or loom control require a different route. [Tagged capability](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.9/packages/weaving/src/agent_domain_weaving/capability.json)
