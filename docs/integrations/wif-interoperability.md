# Exchange four-shaft WIF with Weave Generator

Use [the runnable recipe](../../integrations/wif-interoperability/check.py) to check a four-shaft treadled draft in both `adp-weaving` and Weave Generator 1.0.0. The recipe runs the released CLI and the upstream WIF reader, writer and drawdown engine.

## Run the recipe

Use Python 3.12 and an activated virtual environment. Download the [weaving alpha.3 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/agent_domain_weaving-0.1.0a3-py3-none-any.whl) and match its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.3/SHA256SUMS).

Download and unpack the [pinned Weave Generator source](https://github.com/TrumanFung/Weave-Generator/archive/391fd1e962642045432e129e28a665b62355117f.zip) outside the repository. The tested archive's SHA-256 is `926b640f4bc44c3b4b540abed63614dc19352bf40a5794d5ee42b606884db68a`. Pass the extracted directory containing `weavegen/` as the second argument. The first argument must be a fresh path on a local hard-link-capable filesystem with an existing parent.

```sh
python -m pip install ./agent_domain_weaving-0.1.0a3-py3-none-any.whl numpy==2.5.5
python integrations/wif-interoperability/check.py wif-output /path/to/extracted-weave-generator
```

The example first checks Weave Generator's rejection of a free-form private line and an inline comment after a treadle number. It stages a separate input for the shared profile with those lines represented as whole-line comments. The [bundled source](../../packages/weaving/examples/repeat-boundary.wif) stays intact. In the staged draft, `adp-weaving` changes warp end 3 to shaft 1, rejects treadle 1 for pick 2 under the periodic float limit, and commits treadle 4 with passing evidence. The script checks that the CLI changed exactly the two intended numeric tokens in the staged draft. It compares both programs' drawdowns before and after the edit. Finally, Weave Generator writes its own WIF and the CLI reads the same threading, treadling, tie-up, rising shed and colors. [Weave Generator WIF code](https://github.com/TrumanFung/Weave-Generator/blob/391fd1e962642045432e129e28a665b62355117f/weavegen/io/wif.py)

## Observed scope

The published wheel and Weave Generator 1.0.0 with NumPy 2.5.5 passed the exchange on Windows with Python 3.12.0. The first candidate had an unbounded warp float, and the accepted draft produced matching 4 × 4 drawdowns with no Weave Generator warnings. [Recorded run](../../integrations/wif-interoperability/observed.json)

The exchange compares structure. Comments, notes, spacing and private sections may be lost on a Weave Generator rewrite. The byte-preservation check applies to the CLI's staged-input-to-output edit. The periodic float verdict comes from the CLI, and the downstream check compares interlacements. This result covers one rising-shed, four-shaft treadled fixture and its palette.
