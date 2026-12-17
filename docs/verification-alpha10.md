# Alpha 10 verification

The local Windows check on 2026-12-17 used Python 3.12 and Node 24. After the installation guides changed, we rebuilt 15 archives for eight packages. All 15 contain the updated package guide. The previous candidate checksums rejected all eight rebuilt installers. We regenerated the catalog and installed each package from the matching local archive. Use the [release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/release-manifest.json) and [checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) to identify the archives.

| Package | Version | Example checks | Files checked |
| --- | --- | ---: | ---: |
| publishing | 0.1.0a6 | 8 | 2 |
| weaving | 0.1.0a6 | 6 | 3 |
| garment | 0.1.0-alpha.5 | 5 | 6 |
| packaging | 0.1.0a5 | 5 | 2 |
| stained-glass | 0.1.0a6 | 7 | 2 |
| quilting | 0.1.0a3 | 15 | 5 |
| subtitles | 0.1.0a4 | 6 | 1 |
| lighting | 0.1.0a3 | 5 | 3 |

## What ran

Each synthetic workflow installed its candidate from a local archive directory after checking the file size and SHA-256. The runner created a temporary environment for each package. The garment install used a populated npm cache. Python dependencies were resolved by pip. For the label workflow, pip needed to support the source distribution of svglib 1.5.1. A wheel-only dependency install failed for that release.

We checked the resulting receipts and hashes for all 24 files. The [workflow runner](../tools/try_workflow.py) supports separate `--out`, `--verify` and `--summary` operations. The [command checker](../tools/check_commands.py) can compare a saved capability response to the matching version of the command catalog.

## First use and recovery

On December 18 we checked 110 command declarations against eight installed CLIs. Each response matched the catalog. The comparison rejected a different version and a modified contract for each domain. This checks the declarations. It does not exercise every combination of arguments.

We prepared 14 synthetic inputs and ran all 18 steps in the first-use guides, including the optional quilt PDF check. The WIF test reported two float violations and the subtitle review left six cues undecided. A successful CLI exit can still require a review of the result.

We ran the examples from eight installed packages and four source checkouts. All twelve attempts to reuse an existing output path stopped without changing its files.

## Finding the current release

The [weaving entry](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/first-check.json) illustrates the version check. The address stays the same across releases. It describes the published package, which can change after this release. For a new task, read the release tag, version, installer URL, file size and SHA-256 from the same response. Check the matching release manifest and verify the archive before installation. Run the listed version check and stop if the CLI reports a different version. For replay, save the exact release and hash with the task.

## Additional checks

Before the documentation rebuild, six integration examples ran candidate package code. They covered Typst PDF output, WIF exchange, FreeSewing Sandy, a PDF label barcode, DXF and SRT. The openpyxl and pymvr examples read previously saved sample files. The fixed-panel quilt example independently checked rejection, selection, export and replay against the checkout.

These results cover synthetic fixtures on one Windows machine. They do not demonstrate external adoption, compatibility with arbitrary projects, equipment operation or cross-platform release verification. The manifest records the source commit and links to the CI run. Check the downstream source revisions separately against the latest catalog.
