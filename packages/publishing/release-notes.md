# Publishing 0.1.0a2

The immutable [v0.1.0-alpha.2 GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2) was published on December 10, 2026 at 10:20 KST. Its Python package version is `0.1.0a2`.

- Added the `swap-slots` candidate operation. Card coordinates stay fixed while the complete products, their text and their approved images exchange placement.
- Added placement to candidate and revision identity. A field edit retains placement. Validation checks the exact candidate in its assigned slots, including actual PDF glyph bounds and source image pixels.
- Preserved α1 default placement, stored revision and artifact IDs, and exact receipt replay. A legacy validation applies only to its exact current legacy candidate.
- Added a public outcome-based task covering field and image edits, slot exchange, overflowing text and approved correction. The package includes [the fixture](examples/slot-swap-task.json) in the source archive.

## Install

Use a locally built wheel or download the [published wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_publishing-0.1.0a2-py3-none-any.whl) and verify it against the release checksums. Install Python 3.11+, Typst 0.15.1 and the pinned Noto Sans KR font as described in the [README](README.md).

```text
python -m pip install dist/agent_domain_publishing-0.1.0a2-py3-none-any.whl
adp-publishing capabilities
```

## Verification

Build the wheel and source archive with `python -m build`. Run `python -B -m unittest discover -s tests -v` after installing the wheel. Set `ADP_PUBLISHING_TEST_COMMAND` to the JSON array `["adp-publishing"]` to exercise the console entry point.

The CLI checks cover the original two workflows and a composed placement workflow. The latter compares PDF text, coordinates and decoded source pixels against both expected slots, and checks rejection of stale evidence, preservation on overflow, correction with the new assignment, and one revision after a discarded commit response and retry. A separate upgrade check uses an α1 wheel to create the work state and compares legacy receipt replay, pending validation, and historical PDF export after switching to α2.

Windows source verification with Python 3.12 and Typst 0.15.1 passed all three workflow tests. The separate upgrade check passed 21 CLI invocations, including deliberate rejection of invalid slot pairs and incompatible validation evidence. The discarded response simulates delivery loss after commit.

## Published sdist follow-up

The public α2 source archive (SHA-256 `7021ecd6f25c25dc01bf8113a3c539d84515828f9ba04e43eeeec2794b3e00d9`) was downloaded anonymously and installed non-editably in a fresh Windows Python 3.12 environment. Typst 0.15.1 and the pinned font were supplied separately. Two scripted workflows used new synthetic products, copy, and custom approved PNGs. Copy → image → swap and image → swap → copy yielded the same final PDF after rejecting an overflow and applying the approved fallback. Independent checks read both PDFs' text, coordinates, and decoded image pixels against separate expected JSON and source PNGs. Stale evidence, an unsupported SKU, and a conflicting operation ID were rejected without changing the committed head or the historical PDF. This run was separate from the earlier repository suite and from any independent agent trial.

## Unreleased feedback improvements

The follow-up found insufficient machine-readable information about malformed custom input and the next reference after a commit. The local candidate exposes the custom import shape and retry rules in `capabilities`, adds a JSON Pointer and missing keys to unsupported document diagnostics, and distinguishes editable revision and candidate references through `reference.request_field`. Wrong-SKU and stale-evidence errors identify the supported targets or conflicting references. Recorded failures indicate when a corrected request needs a new operation ID. Earlier stored receipts replay as recorded. This change leaves the fixed-card profile and public α2 archive unchanged.

## Discovery evidence and limits

On December 10, five separate agents searched the public web for one task per domain, including one publishing task. They received neither the project name nor its URL. The platform appeared in 0/5 reported search results and was selected in 0/5 trials. Publishing accounted for one trial, with no reported exposure or selection. The agents did not install or execute the platform in this exercise. These observations measure exposure under a bounded search setup. Rejection after comparison, general selection rates, and actual adoption remain unverified. [Trial record](../../docs/agent-discovery-2026-12-10.json)

The scope is one A4 page, two fixed slots and registered RGB PNGs. Flowing tables, folios and arbitrary layouts remain outside this profile. Power-loss behavior and professional print certification are unverified.
