# Alpha 10 candidate verification

The local Windows check on 2026-12-17 used Python 3.12 and Node 24. After the installation guides changed, we rebuilt 15 archives for eight packages. All 15 contain the updated package guide. The previous candidate checksums rejected all eight rebuilt installers. We regenerated the catalog and installed each package from the matching local archive. The release is still in preparation. Use the checksums from the final release when it becomes available.

| Package | Candidate | Example checks | Files checked |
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

## Finding the current release

The [weaving entry](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/first-check.json) illustrates the version check. The address stays the same across releases. It describes the published package, which can differ from this candidate. For a new task, read the release tag, version, installer URL, file size and SHA-256 from the same response. Check the matching release manifest and verify the archive before installation. Run the listed version check and stop if the CLI reports a different version. For replay, save the exact release and hash with the task.

## Additional checks

Before the documentation rebuild, six integration examples ran candidate package code. They covered Typst PDF output, WIF exchange, FreeSewing Sandy, a PDF label barcode, DXF and SRT. The openpyxl and pymvr examples read previously saved sample files. The fixed-panel quilt example independently checked rejection, selection, export and replay against the checkout.

These results cover synthetic fixtures on one Windows machine. They do not demonstrate external adoption, compatibility with arbitrary projects, equipment operation or cross-platform release verification. The final release archives, downstream repository revisions, package checksums and public links require a fresh check after the candidate documentation and builds are finalized.
