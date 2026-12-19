# Agent Skill v0.1.1 installation route

For new work, [choose a Skill by input](../skills/README.md) or [check a cached guide](discovery.md#check-a-skill-from-a-directory).

At the time of this test, the previous glass Skill selected 0.1.0a3 while the catalog selected 0.1.0a4. That split prevented a consumer following the Skill from accessing the new explicit-gap SVG guide. The immutable skills-v0.1.1 tag selects the already verified alpha.5 wheel, retains its SHA-256 and documents revision, replay and unsupported-process boundaries. The other four Skill files are byte-identical to skills-v0.1.0. No package binary or old tag was replaced.

Maintainer verification on 2026-12-12 used a fresh project and virtual environment:

- GitHub CLI preview and project installation at the exact Skill commit, ecec5faf74ed77b515f9fdfbeb12cc7b874fff85. The installed body and original frontmatter fields match. GitHub CLI adds provenance metadata and rewrites the frontmatter, so full installed-file byte equality is not expected; the initial full-file equality assertion failed for that reason before any asset download.
- Anonymous download of the documented alpha.5 wheel, release manifest and checksums. Wheel SHA-256: `6301d84664eb999dc47c11d0fb87de25cc53589044f175f6d89f5f20866fa0f0`.
- Fresh installation and `pip check`; installed capabilities include `export-cut-guide`.
- The pinned runnable example produced facing edges at 59 and 61 mm, net guide area 5,880 mm², unchanged 6,000 mm² design area and an identical replay receipt.
- [Windows and Ubuntu CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48940074355) passed at the Skill commit.
- A second isolated project installed the public `skills-v0.1.1` tag successfully and preserved the same body. Its provenance records `refs/tags/skills-v0.1.1`; an initial short-tag-only assertion was corrected to the observed full reference.
- The generated standalone glass distribution at [7a877cb](https://github.com/agent-domain-platforms/stained-glass-design/commit/7a877cba544c960290b7da1fee7d0988335bde9f) includes the same tagged Skill. All 26 manifest entries match their hashes, and source entries match their pinned Git objects. Package source and binary versions are unchanged.

This verifies a maintainer-supplied entry route. It does not establish search indexing, organic discovery, external execution or physical fabrication suitability. Three release-asset downloads, including one wheel, are internal checks and must be excluded from external-use claims.
