# Retime SRT tracks from video cuts and diagnose subtitle drift

Apply one or more deletions on the original timeline to independently timed Korean and English SRT tracks. Review cues that cross a cut before exporting both tracks.

## Workflows in 0.1.0a3

- Convert a single-source 25 fps CMX 3600 edit list into deletion intervals for SRT review.
- **Experimental** — Distinguish fixed offset, accumulating drift and one timing jump using supplied cue matches.

Video-only non-drop 25 fps cuts from one source or explicit SRT cue correspondences. See the [CLI examples and input constraints](../../packages/subtitles/README.md) before running. Choose another route for reordered clips, variable speed, ambiguous timecode or automatic correction from timing diagnostics.

## Check the inputs

- Two UTF-8 SRT tracks with independent cue numbers and line breaks.
- One or more ordered, non-overlapping deletion intervals in original milliseconds. Each interval includes its start and excludes its end.
- Use another workflow if you need translation, audio alignment, insertions, speed changes or other subtitle formats.

## Try the example

Use a new Python 3.11+ virtual environment. From the [package directory](../../packages/subtitles/README.md) of the checkout, run the following commands.

```sh
python -m pip install .
adp-subtitles capabilities
adp-subtitles --state review.db propose --request-id plan-1 --video-version demo-v1 --ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json
```

Read the pending cues in the proposal. Make a keep or drop decision for each affected boundary using the original text. Apply the example decisions only to the supplied demonstration tracks.

The four-cut example flags six cues. Check `result.valid` on the validation response. Resolve all six cues and validate the new candidate before committing. On a [commit retry](../../packages/subtitles/README.md#retry-the-commit), compare the parsed result and revision ID. JSON key order can change. Verify the exported ZIP separately. The [pysubs2 example](../integrations/pysubs2-subtitles.md) checks the resulting timestamps and text with a second reader.

For a versioned installation, use the [release archives](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.9) and compare the archive digest with SHA256SUMS. Examples are included in the source distribution. Keep a single writer per local state file and reuse a request identifier only for the same operation and payload.
