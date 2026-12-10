# Weaving draft operations for agents

`agent-domain-weaving` gives external agents a local workspace for editing and auditing weaving drafts. An agent can read a draft, combine small changes, inspect how the threads interlace, and check the result before committing it. Drafts, candidate revisions, and derived artifacts have stable references, so the output of one command can become the input of the next. The agent can choose a different sequence or branch when a candidate fails.

The broader platform is designed around a draft that connects threading, tie-up, treadling, yarn and color, loom constraints, and provenance. Draft generation, structural conversion, more loom profiles, and production rules are areas for expansion. Version `0.1.0a3` exercises that shared-state design with a narrower task. It edits supported four-shaft WIF files and carries the resulting candidate through drawdown, float checks, commit, and export.

## When to choose it

Choose this profile to reassign one existing warp end to a shaft, change the treadling of specified picks, or audit floats without changing a draft. It is a fit when the output must carry forward the source WIF's metadata and formatting. The editor changes only the numeric tokens for the requested threading and treadling assignments. Other bytes, including comments, whitespace, line endings, and accepted metadata the tool does not interpret, survive export. A no-op preserves the entire byte sequence. Alpha 3 accepts spaces and tabs around the two color-range tokens while rejecting whitespace inside a number; the supported range remains exactly `0,255`.

Start with a read-only `inspect` before making a candidate. The supported inputs are WIF 1.1 files with four shafts, an explicit shed direction, one to eight treadles, and at most 400 ends and 400 picks. The draft needs complete threading and treadling, with one shaft per end and one treadle per pick. The file limit is 1 MiB and the accepted encodings are ASCII and UTF-8. Route liftplan input, sparse or multiple assignments, and other shaft counts to a tool that supports those representations. The agent can report the profile error when no suitable tool is available. [Capability card](../../packages/weaving/src/agent_domain_weaving/capability.json)

## Compose changes and recover from a failed candidate

Start from a committed revision. `rethread` changes one end's shaft and returns a candidate reference. Pass that reference to `patch` to change one or more picks on the same candidate branch. Each edit receipt records the immediate input reference, the committed base, and the assignments changed by that call. This leaves the committed draft available while the agent explores alternatives.

`derive` produces the drawdown, a grid showing whether warp or weft is on top at each crossing. `verify` checks float lengths on both faces and can include joins across the ends, the picks, or both. Set the maximum on `verify --max-float N`. If a run exceeds the chosen limit, the report identifies where it happens. The agent can keep the shaft reassignment, return to that earlier candidate, and try a different treadling value within the task's constraints. The failed candidate leaves the committed revision in place. `commit --evidence` requires passing evidence for the exact candidate reference and hash. `export` writes a committed draft to a new WIF file or a derived artifact to a JSON report.

## Run and resume locally

`adp-weaving` accepts non-interactive calls and returns JSON for operations. It runs locally on Python 3.10 or later using the standard library. Use a SQLite workspace to keep state across calls. Repeating a command with the same operation ID and arguments retrieves its recorded result or resumes a pending export. Reusing that ID with different arguments returns a conflict. Use `status` to retrieve the receipt when it is unclear whether a call finished. Export requires an existing output directory on a filesystem that supports hard links.

The historical alpha 2 installed wheel passed six CLI checks on Windows with CPython 3.12. The combination test checked recovery from a float violation and compared the output with independent expected bytes. The suite also checked stale evidence rejection, interrupted export recovery, and help with redirected CP949 output. These checks cover digital drafts and file handling. The [alpha 3 record](../verification-alpha3.md) describes the subsequent seven-test source preflight and keeps final archive verification separate.

To build and install locally, follow the [package README](../../packages/weaving/README.md#install-and-build). To exercise the workflow using a synthetic WIF and a task with an allowed fallback, use the [public shaft reassignment task](../../packages/weaving/examples/shaft-reassignment-task.md).
