# Publishing 0.1.0a3

Find the Python wheel and source archive on the [v0.1.0-alpha.3 GitHub release page](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3). Verify the archive against the external `release-manifest.json` and `SHA256SUMS` linked there.

## α3 changes

- Edits return a typed reference with `reference.kind`, `reference.id`, and `reference.request_field`. An agent can use that reference to continue from either a candidate or a committed revision. A revision may still carry a candidate ID for lineage.
- Unsupported document diagnostics identify the relevant JSON Pointer and missing or unknown fields where applicable. Wrong-SKU and stale-validation errors expose supported targets or the conflicting references.
- Retry guidance distinguishes a recorded failure requiring a fresh operation ID from a lost response that can be retried with the original command, request, and ID. Earlier receipts replay as recorded. The fixed A4 profile is unchanged.

## Install α3

Install Python 3.11+, Typst 0.15.1 and the pinned Noto Sans KR font as described in the [README](README.md#install-locally). From the directory containing the verified wheel, run the following commands.

```text
python -m pip install ./agent_domain_publishing-0.1.0a3-py3-none-any.whl
adp-publishing --version
adp-publishing capabilities
```

For a source installation from the release, use `python -m pip install ./agent_domain_publishing-0.1.0a3.tar.gz`.

## α3 source verification

The [pre-version source preflight](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48456367237) ran on commit `f02e1f1bd95112ddc2a5d426d53de28bee1cf516`. It passed 41 repository tests and built packages on Ubuntu and Windows, with four publishing tests on each OS. Those checks preceded the version bump and describe the source preflight. To check a specific release archive, use that release's external manifest, checksums, and archive verification record.

Build the wheel and source archive from a checkout with `python -m build`. Run `python -B -m unittest discover -s tests -v` after installing the wheel. Set `ADP_PUBLISHING_TEST_COMMAND` to the JSON array `["adp-publishing"]` to exercise the console entry point. The tests cover candidate and commit references, recovery after rejected input, stale evidence, slot exchange, receipt replay, and independent PDF text, coordinates and image pixels.

## α2 release history

The immutable [v0.1.0-alpha.2 GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2) was published on December 10, 2026 at 10:20 KST. Its Python package version is `0.1.0a2`.

- Added the `swap-slots` candidate operation. Card coordinates stay fixed while the complete products, their text and their approved images exchange placement.
- Added placement to candidate and revision identity. A field edit retains placement. Validation checks the exact candidate in its assigned slots, including actual PDF glyph bounds and source image pixels.
- Preserved α1 default placement, stored revision and artifact IDs, and exact receipt replay. A legacy validation applies only to its exact current legacy candidate.
- Added a public outcome-based task covering field and image edits, slot exchange, overflowing text and approved correction. The package includes [the fixture](examples/slot-swap-task.json) in the source archive.

### α2 verification

The CLI checks cover the original two workflows and a composed placement workflow. The latter compares PDF text, coordinates and decoded source pixels against both expected slots, and checks rejection of stale evidence, preservation on overflow, correction with the new assignment, and one revision after a discarded commit response and retry. A separate upgrade check uses an α1 wheel to create the work state and compares legacy receipt replay, pending validation, and historical PDF export after switching to α2.

Windows source verification with Python 3.12 and Typst 0.15.1 passed all three workflow tests. The separate upgrade check passed 21 CLI invocations, including deliberate rejection of invalid slot pairs and incompatible validation evidence. The discarded response simulates delivery loss after commit.

### Published α2 sdist follow-up

The public α2 source archive (SHA-256 `7021ecd6f25c25dc01bf8113a3c539d84515828f9ba04e43eeeec2794b3e00d9`) was downloaded anonymously and installed non-editably in a fresh Windows Python 3.12 environment. Typst 0.15.1 and the pinned font were supplied separately. Two scripted workflows used new synthetic products, copy, and custom approved PNGs. Copy → image → swap and image → swap → copy yielded the same final PDF after rejecting an overflow and applying the approved fallback. Independent checks read both PDFs' text, coordinates, and decoded image pixels against separate expected JSON and source PNGs. Stale evidence, an unsupported SKU, and a conflicting operation ID were rejected without changing the committed head or the historical PDF. This run was separate from the earlier repository suite and from any independent agent trial.

## Discovery evidence and limits

On December 10, five separate agents searched the public web for one task per domain, including one publishing task. They received neither the project name nor its URL. The platform appeared in 0/5 reported search results and was selected in 0/5 trials. Publishing accounted for one trial, with no reported exposure or selection. The agents did not install or execute the platform in this exercise. These observations measure exposure under a bounded search setup. Rejection after comparison, general selection rates, and actual adoption remain unverified. [Trial record](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/fcb75124d7496d7d1638e0e58c2956fd9b5d3f45/docs/agent-discovery-2026-12-10.json)

The scope is one A4 page, two fixed slots and registered RGB PNGs. Flowing tables, folios and arbitrary layouts remain outside this profile. Power-loss behavior and professional print certification are unverified.
