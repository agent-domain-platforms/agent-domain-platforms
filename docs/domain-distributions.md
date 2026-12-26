# Domain source distributions

The eight domain repositories provide independently usable source checkouts of the selected releases. Each has a searchable name, description and topics alongside a README, capability contract, tests and examples. All eight share this project's release archives and contribution process.

[Published repositories and pinned snapshots](../domain-distributions.json)

## Start with a local input

Open `capabilities.json` and verify the SHA-256 of the adjacent `first-check.json` against
`first_check.sha256`. Check the installed version using the listed argument array and JSON pointer.
Stop on a missing field or mismatch. Review the input restrictions and possible writes first.

The `sample_inputs.files` entries name bundled synthetic source files relative to
`sample_inputs.relative_to`. Check each source digest before preparing a fresh copy.
For `copy`, preserve the bytes. For `wrap`, put the publishing fixture in the specified request.
For `generate`, review the generator and obtain permission before running it. An optional input
belongs to a conditional step. The lighting example uses its map at the proposal step after import.

## Source of truth

The release tag pins the package code, capability data and examples. For Alpha 10 the generator copies only the package README from the [reviewed installation guides](https://github.com/agent-domain-platforms/agent-domain-platforms/commit/19b845fbe2f8b7c17875456193a65ed743322352). Its exact source commit is recorded in the manifest. Use `setup_url` for installation and `release_readme_url` to inspect the archived text.

Develop and review code in this monorepo. The [generator](../tools/build_domain_distributions.py) reads pinned local Git objects. It preserves package paths so relative commands and examples work. Each checkout names the original archive and SHA-256.

| Domains | Package tag | Catalog tag used by the current generator |
| --- | --- | --- |
| All eight packages | alpha.10 | alpha.10 |

All eight checkouts include an optional Skill, a Python launcher, a domain-specific example and its synthetic outputs from `skills-v0.1.7`. The same tag pins the site catalog used for the example and the Git attributes that preserve sample bytes. The package source and release assets still come from alpha.10.

The local `capabilities.json` gives the relative paths and command arguments under `worked_example`. Start with `plan_argv` and `verify_sample_argv` from the checkout root. They need Python 3.12 and run offline. For weaving, quilting with JSON input, subtitles and lighting, `local_source` provides `run_argv`, `verify_argv`, `summary_argv` and the `cli_prefix` for local input. These commands use the included source and Python's standard library. The optional quilt PDF reader requires an installation.

For all eight domains, with permission to install dependencies, use the outer `run_argv` and then `verify_argv` to recheck new outputs. Use `summary_argv` to generate a short local report without file contents or paths. The local receipt verifies file consistency. It cannot establish who ran an example.

Each generated `source-manifest.json` records the canonical package, catalog and any included Skill commits, the generator digest and the digest of every copied or generated file except the manifest itself. The package code, tests and fixtures are copied without alteration. Source tags are verified against fixed commit IDs before generation. The output directory must be new, so generation cannot silently overwrite a checkout.

## Regeneration and publication

1. Verify the intended canonical release and its public archive before changing the generator's source pins and domain configuration. Update the release catalog consistently. Keep the reviewed first-check base commit available locally. Verify the input maps under `docs/first-checks/inputs/` and compare every generated `first-check.json` against its corresponding project site file.
2. Generate into a new directory with `python tools/build_domain_distributions.py --output NEW_DIRECTORY`. Use `--domain weaving`, for example, to generate one domain.
3. Compare every generated file against its manifest and the pinned source. Check local documentation links and the advertised CLI contract. Exercise affected workflows when source or runtime assumptions change.
4. Apply the reviewed generated tree to the matching domain repository, review added/changed/removed files, and make a normal commit. Preserve history. Never hand-edit generated domain code or force-push a replacement history.
5. Update the commit and manifest URL in both `domain-distributions.json` and each matching `source_distribution` in `capabilities.json`. Regenerate the project site. Verify anonymous access and archive bytes after publication.

CI validates the project and organization sites and checks that the pinned domain distributions can be generated. Contributions and issues remain centralized in the canonical repository. The domain repositories link back to that contribution route.

## Web navigation and crawling

When a search result shows a repository name, use the [task index](https://agent-domain-platforms.github.io/agent-domain-platforms/selection.json) to find the current guide. Each task page title starts with the repository name and current package version. Its description repeats both alongside the CLI. The release panel lists the installable package name, which can differ from the repository name. Match the package version and archive digest before running a command. A result pointing to an older commit describes that snapshot.

The publishing, weaving, subtitle and lighting repository descriptions include the executable name and a direct link to the task guide. A reader who starts at a topic listing can use that guide to find the input profile and verified release archive even if the repository preview is unavailable. When updating a description, keep the GitHub About field and `domain-distributions.json` in sync. Check the published guide URL and CLI against the catalog. A visible description alone does not establish that anyone opened the guide or ran the package.

The [organization site generator](../tools/build_organization_site.py) produces the landing page for `agent-domain-platforms.github.io`, a root sitemap and root `robots.txt` pointing to both sitemaps. The previous root `robots.txt` returned 404, which did not disallow crawling. Adding sitemap declarations improves the crawl entry path; it does not establish that an engine indexed or ranked the pages.

Deploy the contents of `organization-site/` as the organization Pages repository root. Deploy `site/` to the canonical repository's Pages branch. Keep the domain repositories public before deploying links to them. Both generators offer `--check` for exact generated-content verification.

`tools/notify_indexnow.py` is an optional, dry-run-by-default submission helper. No IndexNow submission was made in this change: the command preparing its public ownership proof was blocked by automatic approval review. Sitemap publication and anonymous accessibility are recorded separately from submission or search visibility.

## Listing skills from the organization domain

The [organization index](https://agent-domain-platforms.github.io/.well-known/agent-skills/index.json) follows the single-file format in the [Agent Skills Discovery draft](https://github.com/cloudflare/agent-skills-discovery-rfc). It lists eight bundle guides, three guides for independent file libraries and one guide for the standalone Tablebranch project. Each entry includes an HTTPS location and SHA-256 digest. The [root reading list](https://agent-domain-platforms.github.io/llms.txt) links to input limits, version checks and example results.

The [Tablebranch guide](../skills/trpg-session-prep/SKILL.md) includes its MIT license. To refresh it, compare the [pinned original](https://github.com/agent-domain-platforms/tablebranch/blob/5992a787c357f56175a33dc736e752efeca636f2/skills/trpg-session-prep/SKILL.md) with the release and the project's [workflow index](https://agent-domain-platforms.github.io/tablebranch/agent.json). Update the guide, its source links and `CAMPAIGN_DIGEST` together. The eleven library profiles and their release history stay separate.

With the [skills CLI](https://github.com/vercel-labs/skills) available, list the guides from the organization domain without installing them.

```sh
skills add https://agent-domain-platforms.github.io/ --list
```

Inspect the matching guide and verify its bytes against the published digest. The [task catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json) links to versioned guides and package archives. A domain-based lookup starts with a known address and cannot measure discovery from a task alone.

Regenerate the project portal before running the organization generator. Publish the complete organization tree, including its hidden directories and `.nojekyll`. Check the index and each served guide against the expected digests. A skill that needs additional files requires a different distribution format.

The same generator prints the [organization profile](https://github.com/agent-domain-platforms/.github/blob/main/profile/README.md) with `python tools/build_organization_site.py --profile`. Review it against the latest public catalog before updating the profile in the organization repository.

## Measuring the outcome

The [unassisted retest protocol](unassisted-discovery-protocol-2026-12-10.json) supplies only the task and neutral public-research instructions to fresh Agents. Names, search terms, recommended channels and candidate links are not supplied. Maintainer diagnostics, registration requests, indexing receipts and successful installations are not counted as autonomous discovery or selection.
