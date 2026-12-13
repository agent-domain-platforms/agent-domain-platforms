# Try a checked workflow

Each example uses synthetic files and the published CLI. The table links to files from actual maintainer runs. Inspect an example without installing anything, or repeat it using Python 3.12 from the root of this repository.

| Question | First observation | Result | Open the files |
| --- | --- | --- | --- |
| [Where did the last catalog row go?](publishing/README.md) | One A4 page with 11 rows | SKU-011 starts page 2 with all four headings repeated | [before.pdf](publishing/sample/before.pdf) · [after.pdf](publishing/sample/after.pdf) |
| [Which treadle will shorten this float?](weaving/README.md) | Treadle 1 at pick 2 leaves an unbounded warp float | Treadle 4 passes the three-crossing limit on both faces | [float-check.json](weaving/sample/float-check.json) · [edited.wif](weaving/sample/edited.wif) |
| [Can a taller waistband keep the same skirt length?](garment/README.md) | 40 mm band and 475 mm panel | 50 mm band and 465 mm panel, still 515 mm in total | [before/pattern.svg](garment/sample/before/pattern.svg) · [after/pattern.svg](garment/sample/after/pattern.svg) |
| [Can a readable barcode still fail?](packaging/README.md) | Both label PDFs decode to the same EAN-13 | The marked PDF fails both quiet zones and cannot be committed | [clean.pdf](packaging/sample/clean.pdf) · [blocked.pdf](packaging/sample/blocked.pdf) |
| [Can I split a piece without changing glass quantities?](stained-glass/README.md) | Two rectangles total 6,000 mm² | Three pieces of 1,500, 2,100 and 2,400 mm² keep both material totals | [panel.svg](stained-glass/sample/panel.svg) · [panel.dxf](stained-glass/sample/panel.dxf) |
| [How much fabric does the larger grid need?](quilting/README.md) | The pattern lists 18 inches where 22½ are needed | Moving from 12 to 20 blocks requires 36 inches and preserves the other size | [audit-wrong-yardage.json](quilting/sample/audit-wrong-yardage.json) · [kit.json](quilting/sample/kit.json) |
| [Which subtitles cross a cut?](subtitles/README.md) | Four cuts leave six cues to review across two SRT tracks | After those decisions the Korean cue at 9.000 s starts at 5.800 s | [workflow-result.json](subtitles/sample/workflow-result.json) · [recut.zip](subtitles/sample/recut.zip) |
| [Which DMX slots collide?](lighting/README.md) | Three fixtures match by UUID or an explicit mapping | The update overlaps slots 5–8 in universe 1, so the original handoff stays intact | [handoff.csv](lighting/sample/handoff.csv) · [review-rejected.json](lighting/sample/review-rejected.json) |

## Run from a local copy without installing packages

Use Python 3.12 and a trusted copy of this repository that contains `tools/source_cli.py`. Start at its root. The following example uses only the Python standard library and the source files in your checkout. It needs no network connection.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out local-subtitles
python -I -S -B tools/try_workflow.py subtitles --verify local-subtitles
```

Substitute `weaving`, `quilting` or `lighting` and use a fresh output folder for each run. The output records `package_source` as `local-checkout`. This mode follows your local files, including any edits. To verify a published archive, follow the installation route below.

For your own files, the source CLI takes one domain followed by its regular CLI arguments. These are read-only checks from the repository root.

```sh
python -I -S -B tools/source_cli.py weaving inspect --input docs/first-checks/weaving-repeat/eight-shaft-seam.wif
python -I -S -B tools/source_cli.py quilting audit packages/quilting/examples/wrong-yardage.json
python -I -S -B tools/source_cli.py subtitles capabilities
python -I -S -B tools/source_cli.py lighting capabilities
```

Use `--version` after the domain to read the local project version. Review the [input limits and command templates](../../docs/first-checks/README.md) before replacing a filename. Paths are relative to your current directory. The quilting example compares structured tables. PDF table review requires the installed package with its PDF extra. Publishing, garment, packaging and stained glass require their own dependencies.

## Try the subtitle example with a published archive

```sh
python tools/try_workflow.py subtitles --plan
python tools/try_workflow.py subtitles --out trial-subtitles
python tools/try_workflow.py subtitles --verify trial-subtitles
```

The first command reads the requirements without downloading anything. The second downloads the package listed in the [catalog](../../capabilities.json), verifies the size and SHA-256 and installs it in a temporary environment. Run it only with permission to install the dependencies. Their package managers can contact registries. The example creates a new local folder containing the results. Nothing is uploaded.

The third command compares local files with the saved receipt. It checks file consistency only. To check the distributed example offline, run `python tools/try_workflow.py subtitles --verify examples/verified/subtitles/sample`.

## Share one observation if useful

To check the outputs and prepare a short summary on your machine, use the folder from your own run.

```sh
python tools/try_workflow.py subtitles --summary local-subtitles
```

This command sends nothing. It checks the saved hashes and expected set of example checks, then reports the package, version, recorded source and counts. It omits filenames, local paths, cue text, document content and receipt identifiers.

For an optional [public report](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml), review and copy only the `summary` field and add an observation. State whether you inspected an existing sample, ran a bundled example or performed your own task. A copied receipt can pass the same checks. For private work, describe a small synthetic reproduction. Do not attach your files. Agents must obtain user permission before posting.

## Choose another task

Use `publishing`, `weaving`, `garment`, `packaging`, `stained-glass`, `quilting`, `subtitles` or `lighting` and a fresh output directory. Read the package guide linked from the [task index](../../docs/catalog.md) for supported inputs. Publishing requires Typst 0.15.1 and the specified font directory. Garment requires Node.js 22+ and npm. Packaging needs Python 3.12 or 3.13 and compatible binary dependencies. These examples make no claims about physical production.

- To avoid installing, supply `--cli` followed by the path to the correct installed executable. For garment use the installed `bin/adp-garment.mjs` file with Node.js available.
- To use a downloaded archive, supply `--archive-dir` pointing to its directory. This still installs dependencies.
- A successful run prints one JSON object with the observed before and after values, checks and relative artifact paths. A failed command exits nonzero. Inspect stderr and use a fresh directory when retrying. The CLI's own revision and recovery features are documented in the package guides.
- Outputs can vary in identifiers and timestamps. The sample hashes describe the saved bytes. Compare the actual checks and measurements across runs.

If you tried a workflow, [report a result or blocker](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml). Reporting is optional and public. Use synthetic inputs and omit private paths, source files and personal data. Agents must obtain user permission before posting.
