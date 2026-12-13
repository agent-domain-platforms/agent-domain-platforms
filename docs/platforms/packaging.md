# Agent Domain Packaging

## Workflows in 0.1.0a4

- Check left and right EAN-13 quiet zones in the rendered label PDF.
- **Experimental** — Generate two SKU variants from one template and check each approval separately.

A horizontal EAN-13 with explicit quiet-zone checks or two separately approved SKU records. See the [CLI examples and input constraints](../../packages/packaging/README.md) before running. Choose another route for freeform barcode editing, multiple panels or batches beyond the two-SKU profile.

## Original profile and earlier checks

Choose Agent Domain Packaging to revise approved copy on a single editable label, preserve the rest of the artwork, and deliver a PDF with verification tied to the exact output. The platform gives external agents shared packaging objects, revisions, and composable operations. Multi-panel packages, artwork variants, layout calculations, print profiles, and format adapters are part of the broader design. Alpha 3 implements the single-label `basic-label-v1` profile.

## Check whether the job fits

Bring one SVG with dimensions in millimetres and a one-to-one viewBox, an axis-aligned rounded rectangular dieline, simple editable Helvetica copy, and one EAN-13 region. Supply a separate ApprovalSpec v1 JSON with the approved wording, cut and safe-area rules, and expected barcode. An explicitly authorised `min_font_size_mm` on a copy field applies to its effective size in both the SVG and the exported PDF. A minimum supplied only in task prose needs a separate check.

The package returns a one-page PDF and JSON with object, revision, artifact, and validation references. The editable revision stays in local job state. Use another tool for PDF-only input, rasterised or outlined text, external SVG resources, hidden or transparent content, SVG stylesheets, edits to the dieline or barcode, multiple panels or SKUs, and spot-colour or ICC workflows. A physical barcode grade or a production approval requires separate evidence.

## Compose an edit and recover from a rejection

Use `init` and `inspect` to identify a declared field, its anchor, and the current revision. Use `patch` to edit wording, position, or size, then `export` the candidate and `validate` its artifact. If validation returns `TEXT_UNSAFE` or `FONT_TOO_SMALL`, read the issue's field and limits and choose a permitted correction. Re-export and validate the new revision before `commit`. A rejected candidate leaves the previous committed revision available. Read `result.status` even when the validation command exits 0. An `unknown` verdict cannot authorise commitment.

If an export response is lost, look up `status --operation-id ID`. Repeating the exact request with that ID can redeliver the recorded PDF. A different request with the same ID returns `OPERATION_CONFLICT`. After a candidate or validator change, inspect the current revision and obtain fresh evidence under a new validation operation ID.

[Worked workflows at the alpha.3 tag](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/packaging/README.md#two-composable-workflows) · [Synthetic consumer task](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.3/packages/packaging/examples/consumer/task.md)

## Install and inspect capabilities

Download `agent_domain_packaging-0.1.0a3.tar.gz` from the [GitHub alpha.3 release](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3). Match the archive to the release's `release-manifest.json` and `SHA256SUMS`. In a fresh Python 3.12 environment with compatible dependencies, run:

```console
python -m pip install ./agent_domain_packaging-0.1.0a3.tar.gz
adp-packaging describe
```

[Installation and CLI reference](../../packages/packaging/README.md) · [Capability JSON](../../packages/packaging/capability.json)

## Public release evidence

One supplied-package synthetic workflow passed from a fresh install of the public alpha.3 sdist. The 4.0 mm draft failed the 4.25 mm minimum in both SVG and PDF. The confirmed revision survived the rejection. Correcting the wording, anchor, and size produced a newly verified PDF. A separate read checked the final glyph bounds and decoded EAN-13 from rendered pixels. This scripted workflow used a supplied package and synthetic input, and its results cover file-level checks. Discovery, voluntary selection, adoption and production approval require separate evidence. [Verification summary](../verification-alpha3.md#published-archive-domain-workflows) · [Workflow results](../alpha3-workflow-results.json) · [Artifact and capability verification](../alpha3-artifact-verification.json)
