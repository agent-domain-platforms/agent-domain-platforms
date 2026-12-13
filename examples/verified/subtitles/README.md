# Verify a four-cut Korean and English subtitle recut

Four cuts flag six boundary cues and block commit until review, after which Korean cue `ko:6` moves from `00:00:09,000–00:00:10,000` to `00:00:05,800–00:00:06,650` with its text intact.

From the repository root, run the shared workflow launcher once this example is integrated:

```sh
python tools/try_workflow.py subtitles --out trial-subtitles
```

The standalone runner takes absolute `--package`, `--cli` and `--out` paths. The package root is `packages/subtitles`, the CLI is an installed `adp-subtitles` matching that package, and the output directory must be new. The runner uses Python 3.12's standard library and needs a local filesystem with hard-link support for the ZIP export.

The four bundled inputs are `packages/subtitles/examples/ko.srt`, `en.srt`, `cuts.json` and `decisions.json` in the same directory. Cuts use original milliseconds with an inclusive start and exclusive end. The example applies its recorded decisions, commits, replays the commit, then independently reads both SRTs and the review table in `recut.zip`. It keeps four Korean cues and three English cues. The example uses synthetic tracks and explicit deletions. EDL import, audio alignment and translation are outside this walkthrough.
