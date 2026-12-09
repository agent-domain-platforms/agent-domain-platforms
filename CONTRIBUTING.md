# Contributing

Keep a change within a declared domain profile. Add or update the capability card and unsupported cases when behavior changes. Explain which domain objects and derived evidence are affected.

Verify meaningful behavior: composable workflows, exact candidate/evidence binding, invalid-input rejection, preservation of the previous committed revision, and safe retries. Export verification should inspect the resulting file rather than trusting the exporting function's return value.

Use synthetic fixtures or record explicit redistribution rights. Do not add private projects, credentials, restricted research corpora, cached dependencies, or downloaded runtimes. Preserve upstream licenses and update the package's `THIRD_PARTY_NOTICES.md` when third-party code or assets are included.

Run the affected package's documented checks, then `python tools/release.py check <package>` and `python tools/release.py build <package>`. The coordinator integrates repository-level release changes. A broader shared runtime, GUI or new format should follow evidence that the current state/operation contract works across multiple tasks.
