# Subtitle recut review

Apply one or more source-clock deletions to independently segmented Korean
and English subtitles. Review every cue that straddles a cut, then commit the
paired revision and export the two SRTs with a cue-by-cue review table.

The `subtitles-recut` domain connects a labeled source video and its tracks to
the edit timeline, candidates, validation, committed revisions and artifacts.
The `ko-en-srt-deletion-v1` alpha exercises those links with one deletion-only
profile. The library runs locally on Python 3.11+ and uses the standard library.

## Quick start

From `packages/subtitles`, install in an active virtual environment with
`python -m pip install .`. For a locally built wheel, install
`agent_domain_subtitles-0.1.0a2-py3-none-any.whl` with `python -m pip install`.
Use a fresh path for `review.db` when trying this example for the first time.
`adp-subtitles capabilities` returns the installed capability description.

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

Read `rows` and `pending` in `plan.json` before selecting decisions. A `validate`
reply with `ok: true` means the check ran and recorded evidence. With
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
- A cue fully inside deleted time is `deleted`. A cue with some surviving and
  some deleted time is `boundary`. Other cues are `kept` or `moved` depending
  on whether earlier cuts affect their timestamps.

Video decoding, checking cuts against video duration, waveform alignment,
translation, inserting or reordering video, subtitle timestamp extensions and
other file formats are outside the profile. Compatibility testing uses synthetic
SRTs and the package reader. External subtitle editor compatibility is unverified.

## Reproduce the checks

Run `python -m pytest` from this directory with pytest installed. With `build`,
`setuptools>=77` and `wheel` installed, run `python -m build --no-isolation` to
build the wheel and source archive. The `examples/` inputs are original and
redistributable under Apache-2.0.
