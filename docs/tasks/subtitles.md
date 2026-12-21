# Retime Korean and English SRT subtitles after video cuts

Apply one or more deletions on the original timeline to independently timed Korean and English SRT tracks. Review cues that cross a cut before exporting both tracks.

## Workflows in 0.1.0a4

- Review Korean and English cue decisions by deletion interval.
- **Experimental** - Flag short remaining cues using a caller-supplied duration threshold.
- Convert a single-source 25 fps CMX 3600 edit list into deletion intervals for SRT review.
- **Experimental** — Distinguish fixed offset, accumulating drift and one timing jump using supplied cue matches.

For EDL input, use video-only non-drop 25 fps cuts from one source. Timing diagnostics need explicit SRT cue correspondences. See the [CLI examples and input constraints](../../packages/subtitles/README.md) before running. Choose another route for reordered clips, variable speed, ambiguous timecode or automatic correction from timing diagnostics.

## Check the inputs

- Two UTF-8 SRT tracks timed to the same original video. Cue boundaries, numbers and line breaks can differ. Verify the shared timebase yourself before applying the cut list.
- One or more ordered, non-overlapping deletion intervals in original milliseconds. Each interval includes its start and excludes its end.
- Use another workflow if you need translation, audio alignment, insertions, speed changes or other subtitle formats.

Use the [alpha 10 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) for the wheel and matching source examples. Verify SHA256SUMS before installation. Keep a single writer per state file and reuse a request ID only for an identical operation.

## Which cues need a decision?

| What the cut removes | What to do |
| --- | --- |
| All of a cue | The cue drops out automatically. |
| Part of a cue | Review the remaining dialogue and choose keep or drop once for that cue ID. |
| None of a cue | The timestamp can shift because of an earlier cut. No decision is needed. |

Use the pending cue IDs for each language. Do not copy decisions across tracks by row number. A pending decision blocks commit even if the review command succeeded.

## Try the example

With Python 3.11+ and `adp-subtitles` 0.1.0a4 installed, start at the checkout root in a POSIX shell. Use a fresh `review.db` with one writer.

Use two UTF-8 SRTs and one or more ordered, non-overlapping cuts in original milliseconds. Each `[start_ms, end_ms)` includes its start and excludes its end. Single-source, video-only 25 fps non-drop applies to `import-edl` only.

```sh
cd packages/subtitles
review() { adp-subtitles --state review.db "$@"; }
field() { python -c 'import json,sys; print(json.load(sys.stdin)["result"][sys.argv[1]])' "$1"; }

review propose --request-id plan --video-version demo-v1 \
  --ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json > plan.json
field pending < plan.json
candidate=$(field candidate_id < plan.json)
review validate --request-id check-pending --candidate "$candidate" > pending.json
field valid < pending.json
review commit --request-id premature --candidate "$candidate" \
  --validation "$(field validation_id < pending.json)" > blocked.json || test "$?" -eq 2
python -c 'import json,sys; print(json.load(sys.stdin)["error"]["code"])' < blocked.json
review resolve --request-id decide --candidate "$candidate" \
  --decisions examples/decisions.json > resolved.json
resolved=$(field candidate_id < resolved.json)
review validate --request-id check-resolved --candidate "$resolved" > ready.json
field valid < ready.json
```

Four cuts flag three Korean cues (`ko:3`, `ko:5`, `ko:6`) and three English cues (`en:2`, `en:5`, `en:7`). Validation prints `False` and commit returns `UNRESOLVED_BOUNDARIES`. Validation prints `True` after the example decisions. Review each boundary before choosing keep or drop for your own files.

See the [package guide](../../packages/subtitles/README.md) for installation, commit and retry, and ZIP verification on a local filesystem with hard-link support.
