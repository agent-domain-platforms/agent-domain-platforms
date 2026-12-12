# Retime Korean and English SRT files after a video recut

Apply three deletions on the original timeline to independently segmented Korean and English SRT tracks. Review cut boundaries before committing and exporting a new subtitle bundle.

## Check the inputs

- Two UTF-8 SRT tracks with independent cue numbers and line breaks.
- Exactly three ordered non-overlapping deletion intervals in original milliseconds.
- Use another workflow if you need translation, audio alignment, insertions, speed changes or other subtitle formats.

## Try the example

Use a new Python 3.11+ virtual environment. From the [package directory](../../packages/subtitles/README.md) of the checkout, run the following commands.

```sh
python -m pip install .
adp-subtitles capabilities
adp-subtitles --state review.db propose --request-id plan-1 --video-version demo-v1 --ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json
```

Read the pending cues in the proposal. Make a keep or drop decision for each affected boundary using the original text. Apply the example decisions only to the supplied demonstration tracks.

Check `result.valid` on the validation response. The initial check can succeed while four cues still need decisions. Resolve those cues and validate the new candidate before committing. On a [commit retry](../../packages/subtitles/README.md#retry-the-commit), compare the parsed result and revision ID. JSON key order can change. Verify the exported ZIP separately.

For a versioned installation, use the [release archives](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.7) and compare the archive digest with SHA256SUMS. Examples are included in the source distribution. Keep a single writer per local state file and reuse a request identifier only for the same operation and payload.
