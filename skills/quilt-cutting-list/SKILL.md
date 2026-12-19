---
name: quilt-cutting-list
description: Audit quilt cutting lists and yardage by size, compare usable fabric widths, resize a grid around a fixed center panel or reconcile supported text-PDF cut rows with a structured reference.
license: Apache-2.0
---

# Quilt cutting list

Run `propose-grid` with the local store, current revision, size, columns, rows and an operation ID. A centering failure may return `error.alternatives` with the requested row count. If the list is absent or empty, inspect the findings and stop. Propose a selected alternative with a fresh operation ID. For `compare-fabric-widths`, supply the pattern JSON, size, fabric and two usable widths in integer eighths of an inch. Compare each scenario's feasibility, strip count and purchase length.

Use structured JSON with two named sizes, identical rectangular blocks, a fixed rectangular center panel, quarter-inch seams, and explicit usable fabric width and cut direction. JSON dimensions use eighth-inches.

Respect the user's tool choice. If they choose this CLI, check `adp-quilting capabilities`. If installation is needed and authorized, use Python 3.11+ and check the Alpha 10 [0.1.0a3 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_quilting-0.1.0a3-py3-none-any.whl) against [SHA256SUMS](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) and the expected digest `b0477487b12e3c4b5d597b4070a2171da2e006289040347f402f21482c3dd5d8` before installing.

- **Audit.** Run `adp-quilting audit PATTERN.json`. Exit 0 can accompany `/valid` set to false. Read `/findings/0/path`, `/findings/0/observed`, and `/findings/0/expected` for the first discrepancy. The sample's small-size purchase is 144 ticks (18 in) versus 180 (22½ in).
- **Resize.** Pass `--store PATH` before stateful commands. Use `init` on a valid original, then pass its `/revision` to `propose-grid BASE SIZE COLUMNS ROWS`. Check `/generation/before` and `/generation/after`. The sample's 4×4 → 6×4 grid gives 12 → 20 blocks and 22½ → 36 in, with the large size unchanged. Run `validate` on `/candidate`. Only with `/valid` true and the user's authorization, pass the same candidate and `/validation` to `select` and `commit`. Run `export` with the committed `/revision`, then confirm `/valid` from `verify-export`. Use `status OP_ID` for a lost receipt. Reuse `--operation-id` for an identical request and use a fresh ID for changed input.
- **PDF review.** With the `.[pdf]` extra, compare an upright, unencrypted pipe or fixed-column text PDF with `review-pdf TABLE.pdf PATTERN.json`. Check `/requires_review` and each row's status and source, such as `/rows/0/source/page` and `/rows/0/source/line`. Keep ambiguous units, sizes, or headers held for human review. Scans require a separate OCR workflow.

[Alpha 10 CLI contract](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/v0.1.0-alpha.10/packages/quilting/src/adp_quilting/capabilities.json) · [Reviewed README](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/19b845fbe2f8b7c17875456193a65ed743322352/packages/quilting/README.md) · [Optional verified example](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/44f8734b1ed72deddbf56b0de1e145ed1e56827e/examples/verified/quilting)
