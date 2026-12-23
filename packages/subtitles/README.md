# Subtitle recut review for Korean and English SRT

[subtitles-recut](https://github.com/agent-domain-platforms/subtitles-recut) is
the GitHub source repository for the `agent-domain-subtitles` package, which
provides the `adp-subtitles` command. Use it to retime independently segmented
Korean and English SRTs after video deletions on the original clock, review
boundary cues, and export both tracks with a cue-by-cue review table.

GitHub prerelease `v0.1.0-alpha.10` includes `agent-domain-subtitles` version
`0.1.0a4`. [Alpha 10 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [0.1.0a4 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_subtitles-0.1.0a4-py3-none-any.whl) · [Release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) · [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS)

The `subtitles-recut` domain connects a labeled source video and its tracks to
the edit timeline, candidates, validation, committed revisions and artifacts.
The `ko-en-srt-deletion-v1` alpha exercises those links with one deletion-only
profile. The library runs locally on Python 3.11+ and uses the standard library.

## Quick start

Match the downloaded wheel's filename and version to the release manifest.
Compare its SHA-256 with the manifest and `SHA256SUMS`. If any value differs,
stop before installing. From the directory containing the wheel, use an active
Python 3.11+ virtual environment.

```sh
python -m pip install --no-index --no-deps ./agent_domain_subtitles-0.1.0a4-py3-none-any.whl
adp-subtitles capabilities
```

Proceed only if the JSON reports `ok: true`, `result.name: "agent-domain-subtitles"`
and `result.version: "0.1.0a4"`. Run the examples from `packages/subtitles` in
the tagged source with a fresh `review.db` and the CLI from the installed wheel.
[Alpha 10 example files](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/v0.1.0-alpha.10/packages/subtitles/examples)

### Review and commit a recut

The example uses a POSIX shell and four source-clock cuts. The fourth cut
(`9200–9350` ms) crosses one cue in each track. The example keeps `ko:6` and
drops `en:7`. Each reference comes from a JSON response and can also be copied
into the following command in any shell.

```sh
field() { python -c 'import json,sys; print(json.load(sys.stdin)["result"][sys.argv[1]])' "$1"; }

adp-subtitles --state review.db propose --request-id plan-1 --video-version demo-v1 \
  --ko examples/ko.srt --en examples/en.srt --cuts examples/cuts.json > plan.json
candidate=$(field candidate_id < plan.json)
adp-subtitles --state review.db validate --request-id check-pending --candidate "$candidate"

adp-subtitles --state review.db resolve --request-id resolve-1 --candidate "$candidate" \
  --decisions examples/decisions.json > resolved.json
resolved=$(field candidate_id < resolved.json)
adp-subtitles --state review.db validate --request-id check-1 --candidate "$resolved" > check.json
if [ "$(field valid < check.json)" = True ]; then
  evidence=$(field validation_id < check.json)
  adp-subtitles --state review.db commit --request-id commit-1 --candidate "$resolved" \
    --validation "$evidence" > revision.json
fi
```

Read `rows` and `pending` in `plan.json` before selecting decisions.
A `validate` reply with `ok: true` means the check ran and recorded evidence. With
`result.valid: false`, `result.pending` lists the unresolved boundaries. Commit
requires `result.valid: true` for the exact candidate. Every pending cue needs
its own `keep` or `drop` entry. `keep` preserves the full cue text and shortens
its display interval by the deleted time. `drop` removes the cue. This choice
requires review because surviving audio may contain only part of the dialogue.

### Retry the commit

Reuse the same workspace, request ID, candidate and validation. Compare the
parsed results with the stored receipt. JSON key order and whitespace may vary
between replies.

```sh
adp-subtitles --state review.db commit --request-id commit-1 --candidate "$resolved" \
  --validation "$evidence" > replay.json
adp-subtitles --state review.db status --request commit-1 > receipt.json
python - <<'PY'
import json
from pathlib import Path

original, replay, receipt = (json.loads(Path(name).read_bytes()) for name in
                             ("revision.json", "replay.json", "receipt.json"))
if not all(reply["ok"] for reply in (original, replay, receipt)):
    raise SystemExit("Commit, retry or receipt lookup failed")
saved = receipt["result"]["result"]
if original["result"] != saved or replay["result"] != saved:
    raise SystemExit("Commit results differ from the stored receipt")
print(saved["revision_id"])
PY
```

### Export and verify a revision

```sh
revision=$(field revision_id < revision.json)
adp-subtitles --state review.db export --request-id export-1 --revision "$revision" \
  --out recut.zip > export.json
artifact=$(field artifact_id < export.json)
adp-subtitles --state review.db verify --artifact "$artifact" --bundle recut.zip
adp-subtitles --state review.db status --request export-1
```

The ZIP holds `ko.srt`, `en.srt` and `review.json`. Each review row has a source
cue ID, original time and lines, classification, proposed time, decision and
final output time. Output cues use sequential SRT numbers. In each language,
the emitted review rows correspond to those numbers in order. For ZIP integrity,
`verify` checks the artifact checksum and reads back the members against the
specified revision. The destination directory must exist on a local filesystem
that supports hard links. An existing file with different bytes is preserved.

### Trace original cue numbers through an export

Run the walkthrough above with a fresh `source-numbers.db`, a new ZIP path,
and the files in `examples/source-numbers/`. With the same `field` shell
function, start this example as follows.

```sh
fixture=examples/source-numbers
adp-subtitles --state source-numbers.db propose --request-id plan-1 --video-version demo-v1 \
  --ko "$fixture/ko.srt" --en "$fixture/en.srt" --cuts "$fixture/cuts.json" > numbers-plan.json
candidate=$(field candidate_id < numbers-plan.json)
adp-subtitles --state source-numbers.db review --candidate "$candidate"
```

The input cue numbers are 42, 7, 90 in Korean and 42, 105, 9 in English.
The review returns `ko:7` and `en:105` as pending. The unchanged cues
`ko:42` and `en:42` still appear as distinct rows. Use the original
`cue_id` as the decision key. Cue 7 will become output cue 2 if kept.

Resolve with `examples/source-numbers/decisions.json`, then validate,
commit, export and verify as above. In the ZIP's `review.json`, use
`language` and `source.number` to find an original cue. To find its
output number, filter to that language and number rows with a non-null
`output_time_ms` in their existing order, starting at 1. In this example,
`ko:7` becomes Korean output cue 2 at 800–1000 ms. The dropped `en:105`
has no output number, and `en:9` becomes English output cue 2. The input
SRTs retain their original numbers, text and timestamps.

### Review boundary cues by cut

Use the installed CLI with the `candidate` or `revision` variable from the
walkthrough. Run the candidate command before choosing decisions. Run the
revision command after committing.

```sh
adp-subtitles --state review.db review --candidate "$candidate" > cut-review.json
adp-subtitles --state review.db review --revision "$revision" > committed-cut-review.json
```

The read-only view adds `cut_groups` beside the existing cue rows. Each group
shows the original cut bounds (`cut_ms`) and the boundary cue IDs it overlaps
(`boundary_ids`), including empty groups. A cue spanning several cuts appears
in each affected group. Use the unique `pending` IDs as decision keys so that
Korean and English cues can receive different decisions. Mere contact at a cut
endpoint does not create a boundary cue. Overlapping deletion intervals are
still rejected by `propose`.

The view can also read historical revisions. Save it as a separate JSON file
as shown above. Existing ZIP review tables and request receipts retain their
original format.

`review` checks the saved cue rows and pending decisions against the original
tracks and cuts. Revision reviews also check the saved validation evidence.
If those records disagree, stop on `CANDIDATE_INCONSISTENT` or
`VALIDATION_MISMATCH`. The view leaves the workspace intact.

To flag shortened cues below a duration threshold, review the resolved
candidate or committed revision with `--min-duration-ms`.

```sh
adp-subtitles --state review.db review --candidate "$resolved" --min-duration-ms 500
```

`warnings` lists each affected `cue_id` and `remaining_ms`. Only cues that
survive the edit and become shorter qualify. At a threshold of 500 ms, the
walkthrough's kept `ko:3` lasts exactly 500 ms and falls outside the warning
range. In a separate review that keeps `en:2`, its remaining 100 ms triggers a
warning. The option accepts nonnegative whole milliseconds. Warnings are
advisory and preserve cue text, times, decisions and commit eligibility.

## Revisions and retries

- Version `0.1.0a2` opens `0.1.0a1` workspaces and reuses existing receipts
  and artifact checksums. Retry an earlier request with its original inputs.
- Subsequent cut plans use the original SRTs and video version in the same
  workspace. Pass `--base-revision` with the current committed head, and use
  fresh request IDs for the next sequence. Old revisions remain exportable.
- Repeat a successful command with the same request ID and payload to retrieve
  the original receipt. A different payload is rejected. `status --request`
  retrieves a receipt without rereading the input files. A failed mutation rolls
  back, and its request ID can be retried.
- Export records the artifact before delivering the ZIP. If writing fails,
  retry the same request with an available `--out` path. The path is a delivery
  option. An identical file at that path is accepted on retry.
- Commands emit `{ "ok": true, "result": ... }` or `{ "ok": false, "error": ... }`
  and exit with status 0 or 2. `status --ref` reads a source, candidate,
  validation, revision or artifact by ID. Python clients can use
  `agent_domain_subtitles.workspace.Workspace.run` with the same operation names.

## Import a Premiere edit decision list

Export a CMX 3600 EDL with one video track, no audio tracks and source clip
names enabled. This profile requires straight cuts of one source at 25 fps
non-drop. Supply the complete half-open source and record ranges from the
original media and edited timeline. `--source-start` is the frame corresponding
to `00:00:00,000` in the input SRTs. Confirm the reel and source clip name
identify the original media. EDL metadata alone cannot verify media identity.
[Premiere EDL export documentation](https://helpx.adobe.com/premiere/desktop/render-and-export/export-files/export-a-project-as-an-edl-file.html)

```sh
adp-subtitles import-edl --edl examples/premiere-video-25.edl --fps 25 \
  --source-start 10:00:00:00 --source-end 10:00:10:00 \
  --record-start 01:00:00:00 --record-end 01:00:06:16 \
  --reel LIBRARY --clip-name library.mov > import.json
python -c 'import json,sys; json.dump(json.load(sys.stdin)["result"]["cuts"], sys.stdout)' \
  < import.json > imported-cuts.json
adp-subtitles --state edl-review.db propose --request-id edl-plan-1 --video-version demo-v1 \
  --ko examples/ko.srt --en examples/en.srt --cuts imported-cuts.json > edl-plan.json
```

Each uncovered interval in the supplied source range becomes a deletion. At
25 fps one frame is exactly 40 ms, so the conversion uses integer arithmetic
without rounding. `import.json` records the input digest, bounds, event lines
and event frames. The example proposes four deletions. Apply the regular
`resolve`, `validate`, `commit` and `export` workflow above using
`edl-review.db`, the new candidate ID and `examples/decisions.json`.

The importer expects UTF-8, an explicit non-drop header and exactly one matching
`FROM CLIP NAME` comment per video event. It rejects other frame rates,
midnight wrap, additional tracks or directives, filler, transitions, unequal
durations, reused/reordered source ranges and gaps on the record timeline. An
unchanged source produces `NO_DELETIONS`. The included fixture is synthetic and
matches the documented interchange layout. Direct Premiere export compatibility
still needs verification on an eligible project file.

## Diagnose timing from matched cues

Find corresponding passages by hand and list their first and last cue numbers
in each file, inclusive and in file order. One cue can correspond to multiple
cues. Use disjoint passages in increasing time order.

```sh
adp-subtitles diagnose-timing --reference examples/timing-reference.srt \
  --candidate examples/timing-candidate.srt --anchors examples/timing-anchors.json \
  --tolerance-ms 40
```

The command reports candidate minus reference using the midpoint of each
passage's time envelope. A positive value means the candidate runs later. The
example returns `single_step` with offsets of +100 ms and +700 ms, bracketed by
reference midpoints at 3500 ms and 5500 ms. Within tolerance, a constant fit
reports `fixed_offset`, a least-squares line reports `linear_drift`, and two
constant fits can report `single_step`. A step requires two anchors on each
side. Fewer than four anchors, ambiguous fits or unexplained offsets return
`hold`. This diagnostic does not infer cue correspondences, move text, locate
an exact edit frame or modify either SRT. Both new commands run without a
workspace and yield the same result for the same inputs.

## Check an SRT for overlaps before retiming

Run this read-only check for each track whose timing you want to inspect.
It needs neither cuts nor matched reference cues.

```sh
adp-subtitles preflight-srt --srt examples/overlap-preflight.srt --track en
```

The synthetic example reports four pairs. Its only `trim_candidate` suggests
ending original cue 10 at 1000 ms, where cue 40 starts. `result.overlaps` lists
every positive within-track overlap using the original SRT cue numbers and
half-open millisecond intervals. An empty list means no overlap. Cues that
only touch are excluded. The source SHA-256 identifies the exact input bytes
used for the report. Rerun the check if those bytes change.

A trim is suggested only when the two cues each overlap just one other cue
and the earlier cue starts and ends strictly earlier. Nested cues, coincident
starts, equal ends and multiple overlaps require manual review and carry a
null trim candidate. Confirm that the trim preserves intended dialogue before
applying it in an editor. The check writes no files or workspace records,
changes no text or timestamps, and does not assess drift, audio, or ASS
conversion. A reported overlap can be intentional.

### Find short cues on the original timeline

From the repository root, use Python 3.11+ and the source CLI.

```sh
python -I -S -B tools/source_cli.py subtitles preflight-srt \
  --srt packages/subtitles/examples/overlap-preflight.srt --track en --min-duration-ms 501
```

`result.short_cues` lists original cue numbers, start and end times, and
durations in milliseconds. The synthetic cue 31 is 500 ms long. It appears at
501 ms and is excluded at 500 ms. A threshold of zero returns an empty list.
Without the option, both `min_duration_ms` and `short_cues` are omitted.
The findings are independent of overlaps. Zero or negative cue durations
still return `INVALID_SRT` with the track and block position.

Use this before editing to inspect all valid original cues. For a resolved
candidate or revision, `review --min-duration-ms` reports retained cues
shortened by the edit. Neither check changes timestamps or approves edits.

## Supported input

- One or more ordered, non-overlapping deletion intervals in original video
  milliseconds. Intervals are half-open `[start_ms, end_ms)` and can touch.
  Times must fall within the SRT range of `00:00:00,000` through `99:59:59,999`.
- Two nonempty UTF-8 SRT tracks, with an optional BOM and LF or CRLF line
  endings. Cues have unique positive indices of up to nine digits, start in
  chronological order and have plain SRT timestamp lines plus one or more text
  lines. Output preserves cue text and line breaks with UTF-8 and LF and may
  contain an empty track if no cues survive. Cue number and segmentation are
  independent across languages.
- If an SRT cannot be decoded as UTF-8, `propose` and `diagnose-timing` return
  `INVALID_INPUT` with the input role in `error.details.track` and a zero-based
  `byte_offset` for the decoding error. Save that track as UTF-8 and retry.
- Separate each cue with a blank line. New input containing a cue number,
  a complete SRT time line and following text inside a cue payload returns
  `INVALID_SRT` with the language, block and line within that block. Check the
  separator in the original file before retrying. Standalone numeric and
  timestamp payload lines remain valid. Previously committed payloads can
  still be exported and verified against their recorded revision.
- A cue fully inside deleted time is `deleted`. A cue with some surviving and
  some deleted time is `boundary`. Other cues are `kept` or `moved` depending
  on whether earlier cuts affect their timestamps.

Video decoding, checking cuts against video duration, waveform alignment,
translation, inserting or reordering video, subtitle timestamp extensions and
other file formats are outside the profile. Compatibility testing uses synthetic
SRTs and the package reader. External subtitle editor compatibility is unverified.

## Reproduce the checks

For local development, run `python -m pip install .` from `packages/subtitles`
in an active virtual environment.

Run `python -m pytest` from this directory with pytest installed. With `build`,
`setuptools>=77` and `wheel` installed, run `python -m build --no-isolation` to
build `agent_domain_subtitles-0.1.0a4-py3-none-any.whl` and
`agent_domain_subtitles-0.1.0a4.tar.gz`. The `examples/` inputs are original and
redistributable under Apache-2.0.
