# Domain source distributions

The five domain repositories publish real, independently usable source checkouts of the selected releases. They expose a domain name, description, topics, README, capability contract, tests and examples as one searchable repository record. They are maintained distributions of the same project, not independent projects or evidence of adoption.

[Published repositories and pinned snapshots](../domain-distributions.json)

## Source of truth

Develop and review code in this monorepo. The [generator](../tools/build_domain_distributions.py) reads pinned local Git objects: weaving from alpha.6, stained glass from alpha.5, publishing from alpha.4, and garment/packaging from alpha.3. The optional weaving guide comes from skills-v0.1.2; other guides come from skills-v0.1.1. The catalog is pinned to alpha.6. It preserves package paths so existing relative command and example paths work. Root installation instructions name the original public archive and SHA-256. No new package names, versions or binary releases are introduced by source distribution. The weaving and glass snapshots include the matching guides for their 0.1.0a4 packages. The published publishing, garment and packaging snapshots retain their recorded skills-v0.1.0 provenance; those Skill contents are unchanged in skills-v0.1.1 and skills-v0.1.2.

Each generated `source-manifest.json` records the canonical package, catalog and Skill commits, the generator digest and the digest of every copied or generated file except the manifest itself. The package code, tests and fixtures are copied without alteration. Source tags are verified against fixed commit IDs before generation. The output directory must be new, so generation cannot silently overwrite a checkout.

## Regeneration and publication

1. Verify the intended canonical release and its public archive before changing the generator's source pins and domain configuration. Update the release catalog consistently.
2. Generate into a new directory with `python tools/build_domain_distributions.py --output NEW_DIRECTORY`. Use `--domain weaving`, for example, to generate one domain.
3. Compare every generated file against its manifest and the pinned source. Check local documentation links and the advertised CLI contract. Exercise affected workflows when source or runtime assumptions change.
4. Apply the reviewed generated tree to the matching domain repository, review added/changed/removed files, and make a normal commit. Preserve history. Never hand-edit generated domain code or force-push a replacement history.
5. Update `domain-distributions.json` with the actual new distribution commit and manifest URL, then regenerate the project site. Verify anonymous access and archive bytes after publication.

CI validates the project and organization sites and checks that the pinned domain distributions can be generated. Contributions and issues remain centralized in the canonical repository. The domain repositories link back to that contribution route.

## Web navigation and crawling

The [organization site generator](../tools/build_organization_site.py) produces the landing page for `agent-domain-platforms.github.io`, a root sitemap and root `robots.txt` pointing to both sitemaps. The previous root `robots.txt` returned 404, which did not disallow crawling. Adding sitemap declarations improves the crawl entry path; it does not establish that an engine indexed or ranked the pages.

Deploy the contents of `organization-site/` as the organization Pages repository root. Deploy `site/` to the canonical repository's Pages branch. Keep the domain repositories public before deploying links to them. Both generators offer `--check` for exact generated-content verification.

`tools/notify_indexnow.py` is an optional, dry-run-by-default submission helper. No IndexNow submission was made in this change: the command preparing its public ownership proof was blocked by automatic approval review. Sitemap publication and anonymous accessibility are recorded separately from submission or search visibility.

## Measuring the outcome

The [unassisted retest protocol](unassisted-discovery-protocol-2026-12-10.json) supplies only the task and neutral public-research instructions to fresh Agents. Names, search terms, recommended channels and candidate links are not supplied. Maintainer diagnostics, registration requests, indexing receipts and successful installations are not counted as autonomous discovery or selection.
