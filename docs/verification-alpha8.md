# Subtitle recut verification for alpha 8

[Alpha 8](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.8) updates only `agent-domain-subtitles` to `0.1.0a2`. Consult the [platform index](../capabilities.json) for the seven other package versions. The release manifest records the source commit, hosted checks and archive digests.

## Upgrade the input check

Clients inspecting the [capability contract](../packages/subtitles/src/agent_domain_subtitles/capabilities.json) should read `inputs.cuts.min_count` in place of the previous fixed `count`. The minimum is one. Ranges use original milliseconds in chronological order. Adjacent ranges are allowed. Each must have positive duration and must not overlap another range.

## Evidence from local checks

On Windows with Python 3.12, the package tests covered one, three, four and 8,192 deletions, touching ranges, invalid inputs, validation tied to the candidate, request replay and artifact tampering. The wheel and source distribution were installed separately. The archive contents were compared with their package sources.

- Reopening a three-cut `0.1.0a1` example in `0.1.0a2` preserved the candidate, validation, revision and receipt. Rebuilding that ZIP yielded the same bytes.
- The [four-cut workflow](../packages/subtitles/README.md) required six boundary decisions. Its example decisions yielded four Korean and three English cues.
- The [pysubs2 check](integrations/pysubs2-subtitles.md) kept one additional English cue and matched all eight timestamps and texts against the expected results. It also rejected a premature commit and replayed the successful commit.

The tracks are synthetic. These checks cover a local, single-writer workflow for Korean and English SRT files. They do not establish compatibility with every editor, audio alignment, translation, video editing, external adoption or search visibility.
