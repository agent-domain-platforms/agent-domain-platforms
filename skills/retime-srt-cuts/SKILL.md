---
name: retime-srt-cuts
description: Retime Korean and English SRTs after known video deletions, review cues that cross cuts or flag retained cues shortened below a duration threshold, or diagnose timing differences from manually matched passages.
license: Apache-2.0
---

# Retime subtitle tracks after cuts

Use `review` to group boundary cues by source deletion and collect one keep or drop decision per pending cue on a candidate. A saved revision has no pending decisions. Unresolved cues lack output times and are skipped by the duration check. On a resolved candidate or committed revision, pass `--min-duration-ms` to `review` to flag short, trimmed cues without changing text or timing.

Use the user's chosen tool. If `adp-subtitles` fits and installation is needed, use Python 3.11+ and install the [Alpha 10 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_subtitles-0.1.0a4-py3-none-any.whl) in an approved environment after comparing its SHA-256 with [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `065240f0bce6724ce02b9a16c55aa80bba0ca676935fdeb585572eea47da7b39`. Use `adp-subtitles capabilities` and the [pinned CLI contract](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.10/packages/subtitles/src/agent_domain_subtitles/capabilities.json) to confirm the version and arguments.

- Pass two UTF-8 SRTs and ordered, non-overlapping `[start_ms, end_ms)` deletions on the original clock to `propose --ko … --en … --cuts …`. For Premiere CMX 3600, `import-edl` requires one source, video-only straight cuts, 25 fps non-drop, matching reel and clip name, and explicit source and record bounds. Pass its `/result/cuts` array as JSON to `propose --cuts`. JSON cuts have no 25 fps requirement. See the [pinned CLI guide](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/subtitles/README.md).
- In one `--state` workspace, read `/result/rows` and `/result/pending`. Obtain an authorized `keep` or `drop` for each boundary. Pass `/result/candidate_id` to `resolve --candidate` with `--decisions`, then `validate` the returned candidate. Commit only if `/result/valid` is `true`, using that candidate and its `/result/validation_id`. On `STALE_REVISION`, start a new proposal with `--base-revision` from `status` at `/result/current_revision`.
- Retry the exact command with the original `--request-id` and payload. Compare the parsed commit result with `/result/result` from `status --request`. Export using `/result/revision_id` to a local directory with hard-link support. Verify the ZIP using `/result/artifact_id`. Check `/result/verified` and read back `ko.srt`, `en.srt` and `review.json`.

`diagnose-timing` uses manually paired cue ranges. Treat `/result/classification` of `hold` as inconclusive and preserve both files. Diagnostics do not apply timing changes.

The [optional four-cut example](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/subtitles) has six pending boundaries and verifies both exported tracks.
