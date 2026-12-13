# Apply a video cut list to Korean and English SRT subtitles

Use one cut list to retime two independently segmented SRT tracks after deleting parts of a video. In this four-cut example, both tracks move to the edited timeline. Six cues need review before the retimed subtitles can be committed.

## Write the cut list on the original clock

For every deletion, write the start and end as integer milliseconds measured from the same zero as the original SRTs. For example, a deletion from `00:00:02,000` to `00:00:03,000` is `{"start_ms": 2000, "end_ms": 3000}`. `[start_ms, end_ms)` includes the start and excludes the end. Put one or more of these objects in a JSON array, in ascending order, with positive lengths and no overlap. Adjacent deletions are allowed. Use the original time for each edit, even after making earlier cuts.

A list of **kept** ranges describes the footage that remains. To get deletions, take the gaps between those ranges within the complete original video span, including leading or trailing gaps when present. For a ten-second source, retaining `[0, 2000)` and `[3000, 10000)` gives one deletion, `[2000, 3000)`. Confirm the source bounds and clock before converting a kept list.

The [synthetic cut list](../../../packages/subtitles/examples/cuts.json) deletes `[2000, 3000)`, `[5000, 6200)`, `[8000, 9000)` and `[9200, 9350)` ms. Each retained timestamp moves earlier by the deleted time before that point. Compute this from the original timestamp once, even if several cuts precede it.

## Read the two tracks independently

| Cue | Original time (ms) | After review (ms) | What the cut list does |
| --- | --- | --- | --- |
| `en:3` | `[3000, 4600)` | `[2000, 3600)` | Its start is at the first cut's excluded end. Subtract the earlier 1000 ms from both endpoints and keep both text lines. |
| `ko:6` | `[9000, 10000)` | `[5800, 6650)` with `keep` | The first three cuts remove 3200 ms before the cue. The fourth deletes another 150 ms inside it. The approved cue is 850 ms long and keeps its original wording. |

A cue wholly inside deleted time disappears. A cue with only part of its time deleted needs an explicit `keep` or `drop` decision. Review the surviving audio or edit context before keeping the full wording. Match decisions by track and source cue ID, even if the two tracks have different cue counts. The synthetic example flags `ko:3`, `ko:5`, `ko:6`, `en:2`, `en:5` and `en:7`. It keeps `ko:6` and drops `en:7` using the included decisions. The verified ZIP holds four Korean and three English cues, with both SRT files and `review.json`.

## Reproduce the result

From a trusted full checkout, use Python 3.12 and a fresh output path on a local filesystem with hard-link support. The checkout command uses the bundled inputs and runs locally without installing a package.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out cut-list-demo
python -I -S -B tools/try_workflow.py subtitles --verify cut-list-demo
```

Read `cut-list-demo/recut.zip` and compare its review table with the [example measurements](public-result.json). The runner checks that an unresolved commit returns `UNRESOLVED_BOUNDARIES` and confirms the exported times and text after review. For your own files, use `propose --cuts` and the review workflow in the [package guide](../../../packages/subtitles/README.md).

Overlapping, reversed or malformed intervals return `INVALID_CUTS`. Supply known deletion times and plain UTF-8 Korean and English SRTs from the same original version. JSON cuts are independent of frame rate. The optional single-source, video-only CMX 3600 EDL importer has a separate 25 fps non-drop requirement. Use other tools for audio alignment, translation, inserted or reordered clips, and speed changes.
