# Check Korean and English SRT timings with pysubs2 after a recut

An editor removed four sections from a video. The Korean and English captions have different cue boundaries. The fourth deletion runs from 9,200 to 9,350 ms and crosses the final cue in both tracks. Keeping those two cues should leave them with a shared start at 5,800 ms but different end times.

## Run the check

Use a fresh Python 3.11+ virtual environment. Download the subtitle wheel and the repository source ZIP from [alpha 10](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10). Check both files against `SHA256SUMS`, extract the ZIP and place the wheel in the extracted repository root. The ZIP includes the check and its four inputs in `packages/subtitles/examples/`. The CLI performs the edits and verifies the export. The separate pysubs2 reader checks the SRT files.

Install the wheel and reader in the extracted directory, then run the check.

```sh
python -m pip install ./agent_domain_subtitles-0.1.0a4-py3-none-any.whl pysubs2==1.9.1
```

Before running the recipe, use `adp-subtitles capabilities` and check that `/result/version` is `0.1.0a4`. Stop if the version differs.

```sh
python integrations/pysubs2-subtitles/check.py
```

The [check script](../../integrations/pysubs2-subtitles/check.py) uses a temporary database. It confirms that a premature commit fails and leaves the revision empty. It then reviews six cues, validates the new candidate, retries the commit and checks the ZIP against the recorded artifact.

## Inspect the result

The [package walkthrough](../../packages/subtitles/README.md) drops the final English cue. This example keeps it to check the two different end times. The script parses both original files and both exports with pysubs2, then compares every exported cue against hand-calculated times and the corresponding source text, including line breaks.

| Track | Source cue numbers kept | Final interval in ms |
| --- | --- | --- |
| Korean | 1, 3, 4, 6 | 5,800–6,650 |
| English | 1, 3, 5, 7 | 5,800–6,350 |

The [Alpha 10 result](srt-recut-result.json) pairs each source cue with its output number and times. Korean cue 6 and English cue 7 both become cue 4 in their respective exports. The source numbers in this sample match the order of the blocks. Check the numbering before applying a position-based lookup to other files.

A successful run reports `"verified": true`, six reviewed boundaries and four cues per language. This maintainer check uses synthetic UTF-8 SRT tracks and pysubs2 1.9.1. The reader is optional. The check covers text and timing only. Audio, rendering, translation quality and editorial decisions need separate review.
