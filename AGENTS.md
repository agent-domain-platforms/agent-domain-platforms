# Initial release scope

The public catalog lists eight independent, composable domain platforms for external agents.
Three additional packages are under development in `packages/archives`, `packages/genealogy` and `packages/photo`.
Use their package-local guides and tests until a verified release adds them to the public catalog.
The first release supports explicit, limited profiles; it is not a claim of general production readiness.

- Work only in the package assigned to you. The coordinator owns repository-level files and Git operations.
- Reuse proven domain code, but do not reference files outside this repository or user-specific runtime paths.
- Each package provides a versioned CLI with machine-readable JSON, a capability description, and local reusable domain state.
- Operations share stable object/revision/artifact references. Implement candidate edits, validation tied to the candidate, commit, status/retry handling, and independent export checks for the declared profile.
- Reject unsupported input explicitly. Do not silently repair or broaden the profile to make a demonstration pass.
- Keep the last committed state intact on validation failure. A repeated request must not duplicate effects; reject reuse of an operation ID with a different payload.
- Use synthetic or explicitly redistributable fixtures. Never copy research corpora, restricted PDFs, credentials, local caches, or large upstream binaries into the release.
- Original release code is Apache-2.0. Preserve license notices for reused code and declare third-party dependencies/assets in each package's THIRD_PARTY_NOTICES.md.
- Include concise installation, JSON commands, two composable workflows, supported/unsupported scope, and reproducible checks in the package README.md.
- Tests must exercise meaningful workflow behavior, stale evidence, failure preservation, and retry semantics. Do not add tests merely to inflate counts.
- No GUI, hosted service, generalized plugin runtime, additional file formats, or full evaluation campaign is required for this initial release.
- Do not push, create remote repositories, or publish packages; the coordinator performs the final consolidated release.
