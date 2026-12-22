# Find, compare and install a domain platform

[Compare eight input profiles](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json) · [Read the GitHub copy](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/main/site/selection.json)

Use the small JSON index to narrow the choice before fetching the full catalog. Each profile covers one task and identifies cases that need a different workflow. Follow its guide for other supported operations. The first check describes installation and local inputs. It may use a different example.

Compare the profile's `version` with `example.recorded_version`. A null value means that the original file omits the package version. For a later measurement, read `replays` and verify the file from each `url` against its `sha256`. Read the replay's own inputs and limitations. The replay can cover a different task in the same domain. For example, the publishing profile illustrates card layout while its replay checks a CSV price list.

If a Skill search misses the tool, open the profile's `skill_url` to inspect the tagged guide directly. No installation is required to read it. The [integration examples](https://agent-domain-platforms.github.io/agent-domain-platforms/integrations/) cover specific tasks with third-party tools. In `integration.mode`, `package_workflow` runs the package CLI and `sample_readback` checks saved files. A readback alone cannot confirm that your installation works.

Use the main checkout for the integration script and the guide's release asset for the package. In the full catalog, check the script against `integration_example.script_sha256` before running it. If its bytes differ, stop and check the checkout and catalog versions. Review the code and get permission before installing software or writing files.

To verify a sample claim, download the linked `example.evidence` file, compare its SHA-256 and resolve `example.pointer` in **that file**. Check both the type and value against `example.expected`. A matching example still requires separate validation on your own files.

Some entries in `tasks[].additional_checks` include a separate `replay`. Check its `evidence_version.matches_current` before relying on that run. Verify the replay bytes against `replay.sha256`, then check the original result against `original_sha256` in the replay file. Read `basis`, `observations` and `limitations` together. For example, a passing lighting repair can still be an uncommitted candidate.

If a task page is unavailable, open the [GitHub catalog](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/main/site/catalog.json). Each task includes its first check, example commands and a `repository_guide` link. For an empty or unavailable task JSON or WIF file, look up its exact public URL in `data_copies`. Compare the downloaded bytes with the listed SHA-256. If the digest differs, refresh the catalog and verify again before using the file. These copies track the main branch. The release package and skill references have their own version pins.

| Task | Package guide | Supported starting point |
| --- | --- | --- |
| Check whether new copy fits a product card | [Publishing](tasks/publishing.md) | Fixed A4 cards, two product records and approved PNGs |
| Compare a warp plan with the ends in a draft | [Weaving](tasks/weaving.md) | Supported 4- or 8-shaft WIF 1.1 and a manually entered plan |
| Check a skirt and waistband seam | [Garment](tasks/garment.md) | FreeSewing Sandy settings in millimetres |
| Check ink bounds and an EAN-13 in a label PDF | [Packaging](tasks/packaging.md) | Editable SVG and matching approval data |
| Check glass usage after moving a seam | [Stained glass](tasks/stained-glass.md) | Two rectangular pieces with material area limits |
| Resize a quilt and reconcile material requirements | [Quilting](tasks/quilting.md) | Two-size JSON tables and a fixed seam allowance |
| Recut translated subtitles and flag boundary cues | [Subtitles](tasks/subtitles.md) | Korean and English SRT tracks and one or more source-clock deletions |
| Reconcile a lighting plot and a field patch | [Lighting](tasks/lighting.md) | Limited MVR 1.6, patch CSV and optional explicit mapping |

## Match the files you have

Use the [checked source ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip) with Python 3.12. Extract it and run the commands from its root. The matcher is a repository tool, so installing a domain package alone does not provide it. Supply one extension per file in any order. Leave out file names, paths and contents.

```sh
python -I -S -B tools/try_workflow.py --match-inputs srt srt json
python -I -S -B tools/try_workflow.py --match-inputs mvr csv
python -I -S -B tools/try_workflow.py --match-inputs wif json wif
python -I -S -B tools/try_workflow.py --match-inputs csv csv
```

The first command finds the bilingual subtitle example. Confirm that the two UTF-8 SRT tracks use the original video clock and the JSON describes cuts on that clock. The second returns `json` in `missing_extensions` because the sample CSV has a row without a fixture UUID and needs an explicit map. Other lighting inputs may already have matching UUIDs.

Read both lists even when one is empty.

- `candidates` covers eight introductory checks and reports missing extensions. With only `json`, several examples match.
- `workflows` covers additional tasks that match the exact extension counts. Two WIFs and a JSON approval list lead to `compare-edits`. Two CSVs lead to `plan-table-edits` with `kind=convert_and_prepare_revision`. Convert both tables and prepare a base revision before planning the edits.

Review `requires`, `stop_if` and `inspect` before choosing a workflow. The matcher checks local index and guide digests. It leaves `selected` null and never opens user files or installs a package.

For a remote lookup, read each profile's `first_check.required_extensions` and optional `first_check.optional_extensions` in the [selection index](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json). Compare counts and follow `first_check.url` for the actual input contract. A match alone does not validate file contents.

### Look up an exact file set

To inspect the underlying pointers, use `site/workflows.json` from the source ZIP or download the [live workflow index](https://agent-domain-platforms.github.io/agent-domain-platforms/workflows.json). Save your chosen copy as `workflows.json` in the working directory and run this Python snippet. Only the index is read.

```python
import json
from pathlib import Path

index = json.loads(Path("workflows.json").read_bytes())
extensions = ["wif", "json", "wif"]
key = "+".join(sorted(ext.lower().removeprefix(".") for ext in extensions))
for match in index["by_file_set"].get(key, []):
    target = index
    for part in match["pointer"].split("/")[1:]:
        target = target[int(part)] if isinstance(target, list) else target[part]
    print(match["domain"], match["kind"], target)
```

Each pointer resolves within the same document. A `first_check` points to an introductory guide URL. A `direct` workflow accepts files and may require other arguments. A `convert_and_prepare_revision` workflow requires additional setup. Check the version, `requires`, `stop_if` and `inspect` fields. A key may have several matches. Missing keys do not rule out workflows that start with existing project state.

| Key | Candidate | What to verify |
| --- | --- | --- |
| `svg` | Sandy scale diagnostic | The SVG must have a usable metric reference. This does not import a pattern for editing. |
| `json+json` | Two-SKU EAN-13 audit | Both files must be complete approvals. This compares declared codes without reading barcode pixels. |
| `json+wif+wif` | WIF export comparison | Supply the original, the export and the approved edits. Check both file hashes against trusted records. |
| `csv+csv` | Catalog changes | Convert both snapshots and supply a matching catalog revision before planning the changes. |

## Check commands before chaining edits

Use the [release command index](https://agent-domain-platforms.github.io/agent-domain-platforms/commands.json) to check every step before opening a project. A development build can report the released version while exposing a different command set. With a trusted checkout and Python 3.11 or later, check a proposed lighting workflow offline.

```sh
python -I -S -B tools/check_commands.py lighting --require import-patch --require validate
```

The status `reference` means the release declares both names. Stop on `not_declared` and inspect `missing`. To check an installation, run that domain's `capability_argv` separately in a trusted environment. For example, save the lighting response as UTF-8 JSON and compare it before using the patch.

```sh
adp-lighting capabilities > lighting.json
python -I -S -B tools/check_commands.py lighting --response lighting.json --require import-patch --require validate
```

Use `--response -` for standard input. The checker reads up to 1 MiB of JSON, runs no package code and sends no data. It removes the documented CLI wrapper, sorts object keys and hashes compact UTF-8 JSON with SHA-256. Array order matters. Require `match` when checking an installation. A match covers the declared interface only. Verify the package source separately and validate the actual input and revision before committing an edit.

Exit code 0 means `reference` or `match`. Code 1 indicates a missing command or a different package, version or capability description. Code 2 indicates an invalid request, an unreadable reference or an invalid response.

## Try a task before adopting the CLI

**Python 3.12, no package install.** Extract the [checked source ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip). From its root, try a subtitle recut offline.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out local-subtitles
python -I -S -B tools/try_workflow.py subtitles --verify local-subtitles
```

This checks four cuts in two tracks, holds six cues for review and exports the reviewed pair using bundled synthetic decisions. To try `weaving`, `quilting` (JSON) or `lighting`, change the domain in both commands and choose a new folder. The local run uses the extracted sources. The published package route below checks the release archive.

### See the outputs or check a published package

See [eight examples and their checked outputs](../examples/verified/README.md). You can inspect the [two subtitle tracks and review report](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/4061d6a2c5f5a95fb7124790f8cfa1c828cfd52b/examples/verified/subtitles/sample) or [compare two checked label PDFs](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/4061d6a2c5f5a95fb7124790f8cfa1c828cfd52b/examples/verified/packaging/sample) without installing software.

From the root of the [tested source ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip), use Python 3.12. The first and last commands run offline. The middle command fetches the published package, verifies its SHA-256, installs dependencies temporarily and creates local results.

~~~sh
python tools/try_workflow.py subtitles --plan
python tools/try_workflow.py subtitles --out trial-subtitles
python tools/try_workflow.py subtitles --verify trial-subtitles
~~~

Choose a domain in the [public catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json). Each worked_example entry includes the exact argument lists, sample result, artifacts, hashes and source revision. Examples use synthetic data. No data is uploaded.

Before using a saved result, read `evidence_version` on the task's `worked_example` or an entry in `additional_checks`. The `recorded` value comes from the JSON at `evidence_url`. Follow its `pointer` in that file to verify the value. If `matches_current` is false, the recorded package differs from the one in the task's installation instructions. If the file omits a package version, all three fields are null. A version match applies only to the example inputs and checks shown.

To check a bundled run and prepare a local summary, use `python tools/try_workflow.py subtitles --summary local-subtitles` with your output folder. It sends nothing. If you report a result, select whether you viewed a sample, ran an example or used your own files.

Have files ready? Use the [first checks for local files](first-checks/README.md). Each `first_check` in the public catalog lists input requirements, an installed version check, commands with example filenames and fields to inspect before proceeding.

## Alpha 10 workflows

[Match a task to an installed command](https://agent-domain-platforms.github.io/agent-domain-platforms/workflows.json) · [GitHub copy](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/main/site/workflows.json)

Compare `intent`, `requires` and `stop_if` before choosing a workflow. Follow `setup_url` to check prerequisites and use `version_check` to verify the installed CLI. Each `command` and optional `option` names a feature. Read the package guide for its arguments. Use `inspect` to check your response. The examples summarize synthetic runs with the listed packages. A valid result for your files can have different values.

Some profiles include `comparisons`. To find the matching record, start with the workflow's `command` and append a space and its `option` if present. For example, `review --min-duration-ms` and `review` have different lookup keys. Treat these keys as identifiers. Check that `package_version` matches the profile and verify the SHA-256 of the bytes at `evidence_url` before using the measurements. The `guide` explains the example's decision and stopping conditions.

- [Compare two CSV price lists](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/publishing/csv-to-pdf/#comparison). Keep leading zeros intact. Check the two changed cells and see why a reordered list needs review before any catalog edit.
- [Check an eight-shaft WIF against one approved edit](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/repeat/#comparison). All three exports are readable. Only one matches the expected bytes. Locate the missing treadling edit or the extra warp color change.
- [Compare changes to a Sandy SVG](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/garment/scale/#comparison). If two files show the same smaller calibration box, compare both their coordinate scale and reference paths. An unsupported parent transform leaves the measurement unknown.
- [Compare label font sizes and verify the PDF barcode](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/packaging/label-fit/#comparison). Choose among passing sizes only. The caller can leave the revision unchanged when all candidates fail.
- [Check subtitle duration warnings at 500 and 501 ms](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/subtitles/cut-list/#comparison). A shortened 500 ms cue triggers a warning only above 500 ms. A plain review omits the warning fields.
- [Find a contiguous DMX range](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/lighting/gdtf-footprint/#comparison). Fourteen free slots in two runs can leave no room for a nine-slot fixture. Check the reason before changing the search start.
- [Check whether a seam can fit two glass colors](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/material-limit/#comparison). A single allowed position gives a range of width zero. A null range means the two area limits cannot both hold.
- [Calculate fabric for an intact panel and twenty quilt blocks](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/fixed-center-panel/#comparison). Reducing the usable width by ⅛ inch can double the number of strips. An intact panel that exceeds the width has no purchase length in that direction.

For example, if you need to resize a grid around a fixed center panel, first check the quilt profile. For a change in usable fabric width, choose `compare-fabric-widths` and inspect feasibility for both widths before comparing lengths.

[GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Verification and limits](verification-alpha10.md) · [Machine-readable index](../capabilities.json)

| Package | Version | Workflow | Experimental workflow |
| --- | --- | --- | --- |
| [agent-domain-publishing](../packages/publishing/README.md) | `0.1.0a6` | Plan cell edits from two CSV price lists with matching row IDs and order | Move a row and inspect the resulting page breaks in a four-column PDF |
| [agent-domain-weaving](../packages/weaving/README.md) | `0.1.0a6` | Compare a source WIF with an export and an explicit list of intended edits | Protect selected drawdown crossings during a treadling search |
| [agent-domain-garment](../packages/garment/README.md) | `0.1.0-alpha.5` | Check the physical scale of a Sandy SVG against its reference rectangle | Change waist and waist-to-floor measurements together in a single candidate |
| [agent-domain-packaging](../packages/packaging/README.md) | `0.1.0a5` | Compare label font sizes against one approval and inspect PDF evidence | Check two SKU and EAN-13 pairs for a repeated code |
| [agent-domain-stained-glass](../packages/stained-glass/README.md) | `0.1.0a6` | Find seam positions within material limits for two rectangular pieces | Generate a three-strip SVG guide with two specified seam gaps |
| [agent-domain-quilting](../packages/quilting/README.md) | `0.1.0a3` | Compare alternative column counts around a fixed center panel | Compare cutting rows and purchase lengths at different usable fabric widths |
| [agent-domain-subtitles](../packages/subtitles/README.md) | `0.1.0a4` | Review Korean and English cue decisions by deletion interval | Flag short remaining cues using a caller-supplied duration threshold |
| [agent-domain-lighting](../packages/lighting/README.md) | `0.1.0a3` | Compare two patch validations against one MVR design | Find contiguous free DMX slots within one universe |

## Find a package from a repository name

A reference to [weaving-wif](https://github.com/agent-domain-platforms/weaving-wif) identifies a source repository. The Python package is `agent-domain-weaving`, its command is `adp-weaving`, and its optional Skill is `wif-weaving`. From the central checkout, resolve any of these names offline.

```sh
python -I -B tools/check_skill.py weaving-wif
python -I -S -B tools/check_commands.py weaving-wif --require search --require compare-edits
python -I -S -B tools/try_workflow.py weaving-wif --plan
```

Keep the same identifier for all three checks. The first command identifies the installer. The second checks whether both operations ship in that release. The third describes the bundled example without installing a package or running the example. Compare the domain and version in the three results before continuing. A command can be available even when the bundled example does not use it.

For the WIF request above, `missing` is empty. Inside `bundled_example`, `requested_in_example` lists `search` and `requested_outside_example` lists `compare-edits`. Plan a separate check for the comparison. Only undeclared commands enter `missing`. The release check keeps its existing exit codes.

The [command index](../site/commands.json) has a `bundled_examples` entry per domain. Its command list comes from reviewing the default installed-package path in the synthetic example, including expected rejections. The list omits setup and source-checkout probes. It gives neither call order nor proof that a command succeeded. `recorded_checks` names the assertions in the saved result. Both offline tools leave `runtime_verified` false. Use `--plan` in a current checkout to compare the driver and sample hashes before running the example.

When the driver, saved result or release changes, review the calls and evidence again and update [the reviewed command sets](example-commands.json) before regenerating the index. The site build rejects stale file hashes, duplicate names and commands outside the release contract.

The [command index](https://agent-domain-platforms.github.io/agent-domain-platforms/commands.json) groups accepted names under `identifiers` by domain. Match the entire value. A tagged source link for a single package identifies that package only. The shared repository name cannot select a domain.

An exact domain, Skill name, package name, CLI name, repository name, `owner/repository` or listed GitHub repository URL returns the same reference. The command reads the local catalog without fetching URLs or installing software. An unknown or ambiguous name returns `reference_unavailable` and exit code 2.

Without a checkout, match the name in [selection.json](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json). Read `repository`, `repository_url`, `package`, `cli` and `skill_name` from the same profile. Compare the published asset at `installer_url` with `installer_sha256`, then follow the version check in `first_check`. Stop if the asset or version differs.

## Check a Skill from a directory

An external directory can still describe an older release. To compare a cached file, use a trusted, up-to-date checkout of this project. From the checkout root, inspect the reference, then check the original file without installing or running the Skill.

```sh
python -I -B tools/check_skill.py weaving
python -I -B tools/check_skill.py weaving --file path/to/SKILL.md
```

The first command reports the reference only. With a file, `match` (exit 0) means the bytes match the guide pinned by this checkout. `mismatch` (exit 1) can indicate an older version, a different guide, or changed line endings. An unavailable reference or invalid input exits 2. Use the raw file, up to 1 MiB, rather than rendered HTML. The checker reads local data and sends nothing. A match cannot establish that the package is installed, current or safe to run.

Without a checkout, compare the SHA-256 of the original file with `skill_sha256` in the [selection index](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json). Look up the same domain in the [catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json). If the hashes differ, review `optional_agent_skill.raw_url` and check the input limits before choosing a version. The Skill tag and package version identify different artifacts.

### When a listing shows only an installer digest

Use the Skill name or domain from the [selection index](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json). Compare the displayed SHA-256 with `installer_sha256` for a Python wheel or npm archive. Use `skill_sha256` only for the original guide. A missing directory page can still be resolved by looking up `skill_name` and following `skill_url`.

From a trusted current checkout, replace the final argument with the 64 hexadecimal characters shown in the listing.

```sh
python -I -B tools/check_skill.py wif-weaving --installer-sha256 DISPLAYED_SHA256
```

| Result | Exit | Next step |
| --- | ---: | --- |
| `installer_current` | 0 | Check the actual download against `installer.sha256` and run the package version check before using it. |
| `installer_historical` | 1 | Review `observed_release` and `observed_package_version`. Use `setup` for the current instructions. |
| `installer_other_domain` | 1 | Confirm the intended package before choosing a file. |
| `installer_unknown` | 1 | Stop and check the publisher's release information. The local history may be incomplete. |
| `invalid_input` or `reference_unavailable` | 2 | Check the digest format and the selected domain or Skill name. |

The optional `sha256:` prefix is accepted. The checker reads the local catalog without fetching files or running a Skill. A displayed checksum cannot prove the contents of a downloaded file. The [archive history](../docs/installer-history.json) covers the wheels and npm packages in Alpha 1 through Alpha 9. Source tarballs are outside this comparison.

## Search without a project name

Try a small set of task words. A repository search can find a tool even if its Skill is missing from GitHub code search. Pass the words as separate arguments to GitHub CLI. The `agent-skills` topic narrows the results to repositories that advertise Skills. Remove it to compare a broader set of tools.

```sh
gh search repos --topic agent-skills --json fullName,description,url --limit 30 typst csv catalog
gh search repos --topic agent-skills --json fullName,description,url --limit 30 wif float
gh search repos --topic agent-skills --json fullName,description,url --limit 30 skirt waistband
gh search repos --topic agent-skills --json fullName,description,url --limit 30 barcode quiet zone
gh search repos --topic agent-skills --json fullName,description,url --limit 30 stained glass seam
gh search repos --topic agent-skills --json fullName,description,url --limit 30 quilt yardage
gh search repos --topic agent-skills --json fullName,description,url --limit 30 srt cut list
gh search repos --topic agent-skills --json fullName,description,url --limit 30 dmx overlap
```

For example, `typst csv catalog` and `"typst csv catalog"` produce different searches. The quoted argument looks for the phrase. In our GitHub CLI 2.106.1 check, the separate words found the example repository and the phrase missed it. These are suggested queries for navigation. Search rankings change, and following these examples does not demonstrate independent discovery.

Before choosing, compare the supported inputs, local writes, setup and export limits. Inspect the repository and its `skills/` folder. Use the repository, Skill name and revision from your chosen result. Preview the WIF guide from the tagged central release.

```sh
gh skill preview agent-domain-platforms/agent-domain-platforms wif-weaving@skills-v0.1.7
```

The [task catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json) supplies separate argument arrays for topic search and pinned preview under `tasks[].discovery`. Review any command before use. Finding a repository or previewing a guide does not establish that the package ran.

Our December 16 checks found one of the eight exact Skill names with an organization filter. The same organization's code search for `SKILL.md` found only the publishing copy. A control lookup for the central README returned an incomplete response. We cannot determine the reason or indexing schedule from those observations.

[Repository search](https://cli.github.com/manual/gh_search_repos) · [Skill search](https://cli.github.com/manual/gh_skill_search) · [Incomplete results](https://docs.github.com/en/rest/search/search#timeouts-and-incomplete-results)

## Compare the supported profile before installation

- [Publishing](tasks/publishing.md) - Plan cell edits from two CSV price lists with matching row IDs and order.
- [Weaving](tasks/weaving.md) - Compare a source WIF with an export and an explicit list of intended edits.
- [Garment](tasks/garment.md) - Check the physical scale of a Sandy SVG against its reference rectangle.
- [Packaging](tasks/packaging.md) - Compare label font sizes against one approval and inspect PDF evidence.
- [Stained glass](tasks/stained-glass.md) - Find seam positions within material limits for two rectangular pieces.
- [Quilting](tasks/quilting.md) - Compare alternative column counts around a fixed center panel.
- [Subtitles](tasks/subtitles.md) - Review Korean and English cue decisions by deletion interval.
- [Lighting](tasks/lighting.md) - Compare two patch validations against one MVR design.

For automated routing, read the [JSON catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json). Each task carries selection hints, exclusions, prerequisites, exact release URLs, checksums, installation arguments and the versioned capability URL. Compare those constraints with the task before retrieving or executing a package. A mismatch is a reason to select another tool.

## Preview a Skill or use the package directly

Select a guide by task. The [JSON catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json) provides each guide, preview command, supported inputs, disqualifying conditions and a checked example. Review the guide first and respect the user’s existing tool choice.

The eight [optional Skill guides](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/skills-v0.1.7/skills) pair with the alpha 10 release. Preview a guide and review its supported inputs before installation.

```sh
gh skill preview agent-domain-platforms/agent-domain-platforms wif-weaving@skills-v0.1.7
gh skill install agent-domain-platforms/agent-domain-platforms wif-weaving@skills-v0.1.7 --agent codex --scope project
```

Choose the matching host and project scope. A Skill supplies instructions. Install the selected domain package and prerequisites separately if needed. Verify the archive SHA-256, query its capabilities, and use a fresh local workspace. Resolve the operation and evidence references returned by the CLI rather than inventing IDs. Keep the last accepted revision until the candidate has passed its required checks. Independently inspect the delivered output.

## Evidence and limits

The [published evaluation protocol](discovery-recovery-protocol.json) separates general web discovery, GitHub-assisted discovery, supplied-candidate checks, installation and execution. Tests are maintainer-run and use synthetic tasks. Search rankings and indexing vary over time. None of these checks measures independent organic adoption.

The [December 10 results and output evidence](discovery-recovery-2026-12-10.ko.md) preserve 15 unsuccessful free-query trials. A separate fresh consumer received the weaving query above, selected this project from two public results, and completed installation, combined edits, rejected-candidate recovery and independent output checks. This verifies one query-assisted route; it does not establish spontaneous discovery.

The [earlier unassisted retest](unassisted-discovery-2026-12-10.ko.md) followed publication of the five domain source repositories and organization navigation. Five fresh Agents received the unchanged tasks with no product, query or recommended route. Their reports recorded **0/5 target exposures, 0/5 inspections and 0/5 selections**. All began with existing tool names in their own queries and chose other tools plus custom application work. [Queries, candidate choices and limitations](unassisted-discovery-results-2026-12-10.json) are public. These observations do not establish that an Agent inspected and rejected our platform, or that the new pages have been indexed.

The [existing-tool ecosystem follow-up](ecosystem-exposure-2026-12-10.ko.md) added five executed integration examples and verified two concrete examples in upstream community category listings. Fresh matched-budget and broader-budget cohorts each recorded **0/5 target exposures, inspections and selections**. [Both cohorts and all 60 queries](ecosystem-discovery-results-2026-12-10.json) are retained. Listing availability, direct URL access, indexing, autonomous discovery and selection remain separate observations.

The [December 12 glass-only follow-up](glass-discovery-results-2026-12-12.md) preserved the original task and supplied no project names or search hints. One fresh trial in each of two separately reported search-budget conditions discovered and selected the glass platform through a community post and reproducible integration example. These are maintainer-run documentation-choice trials with no package execution, not organic use or a five-domain success rate.
