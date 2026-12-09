# Publishing 0.1.0a2

Release candidate for the [planned v0.1.0-alpha.2 GitHub release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2).

- Added the `swap-slots` candidate operation. Card coordinates stay fixed while the complete products, their text and their approved images exchange placement.
- Added placement to candidate and revision identity. A field edit retains placement. Validation checks the exact candidate in its assigned slots, including actual PDF glyph bounds and source image pixels.
- Preserved α1 default placement, stored revision and artifact IDs, and exact receipt replay. A legacy validation applies only to its exact current legacy candidate.
- Added a public outcome-based task covering field and image edits, slot exchange, overflowing text and approved correction. The package includes [the fixture](examples/slot-swap-task.json) in the source archive.

## Install

Use the locally built wheel, or use the following link once the release asset is available. Install Python 3.11+, Typst 0.15.1 and the pinned Noto Sans KR font as described in the [README](README.md).

```text
python -m pip install dist/agent_domain_publishing-0.1.0a2-py3-none-any.whl
adp-publishing capabilities
```

Planned wheel asset `https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_publishing-0.1.0a2-py3-none-any.whl`.

## Verification

Build the wheel and source archive with `python -m build`. Run `python -B -m unittest discover -s tests -v` after installing the wheel. Set `ADP_PUBLISHING_TEST_COMMAND` to the JSON array `["adp-publishing"]` to exercise the console entry point.

The CLI checks cover the original two workflows and a composed placement workflow. The latter compares PDF text, coordinates and decoded source pixels against both expected slots, and checks rejection of stale evidence, preservation on overflow, correction with the new assignment, and one revision after a discarded commit response and retry. A separate upgrade check uses an α1 wheel to create the work state and compares legacy receipt replay, pending validation, and historical PDF export after switching to α2.

Windows source verification with Python 3.12 and Typst 0.15.1 passed all three workflow tests. The separate upgrade check passed 21 CLI invocations, including deliberate rejection of invalid slot pairs and incompatible validation evidence. The discarded response simulates delivery loss after commit.

The scope is one A4 page, two fixed slots and registered RGB PNGs. Flowing tables, folios and arbitrary layouts remain outside this profile. Agent discovery or selection, power-loss behavior, and professional print certification are unmeasured.
