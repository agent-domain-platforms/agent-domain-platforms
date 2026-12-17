# Share one CLI observation without sharing a project

You can describe a blocker or a single checked step using [workflow_report.py](../tools/workflow_report.py). It runs locally with Python 3.12 and the standard library. It makes no network request and writes no files. It does not send anything to the maintainers.

## Choose a step

Use a trusted copy of the tool from the main checkout. The table gives the package version used to define each check. Verify your own installed version before using that row. Save just the JSON response from the command in the middle column. Use a local file you have permission to read. Leave out terminal prompts and logs.

| Package and reference version | CLI operation | What the response indicates |
| --- | --- | --- |
| publishing 0.1.0a6 | `validate` | The exact four-column A4 table candidate passed layout validation with a checked PDF artifact and a row-to-page map. |
| weaving 0.1.0a6 | `verify` | The WIF snapshot passed its configured digital float limit. |
| garment 0.1.0-alpha.5 | `export` | The CLI reported an export of a committed Sandy revision with checksums for the pattern JSON and SVG. |
| packaging 0.1.0a5 | `validate` | The exported label PDF passed validation, including the required EAN-13 quiet-zone check. |
| stained-glass 0.1.0a6 | `validate` | A two-piece candidate passed geometry validation and the supplied material-area checks. |
| quilting 0.1.0a3 | `verify-export` | The exported quilt kit passed internal checks for its cutting and purchase tables. |
| subtitles 0.1.0a4 | `verify` | The subtitle ZIP matched the recorded artifact checksum and committed revision. |
| lighting 0.1.0a3 | `verify-csv` | The handoff CSV rows matched the selected committed revision. |

A response can match these fields without authenticating its author, the CLI version, the underlying files or the overall outcome. Some operations omit the version. Replayed responses may also match. Treat the result as a self-report. Use the package's own verification tools to check the actual files.

## Prepare a local note

For a lighting handoff, save the JSON from `adp-lighting … verify-csv` in a private location. Replace `response.json` below with that file. Use `--response -` for standard input. The limit is 1 MiB of UTF-8 JSON.

```sh
python -I -B tools/workflow_report.py lighting --describe
python -I -B tools/workflow_report.py lighting --response response.json --input-kind own --origin community --channel reddit
```

Select `own` only for a separate task and `synthetic` for a sample. The origin and channel describe how you reached the tool. Use `agent-search` only if the agent found the project without a supplied name, link, shortlist or search hint. Use `suggested` if you supplied one. Omit any uncertain option to leave it unknown.

If you could not start or finish, choose a blocker without providing a file. The following command records an installation problem.

```sh
python -I -B tools/workflow_report.py weaving --blocker install --origin suggested
```

Exit 0 means the tool produced a note or description. Exit 1 indicates an unreadable, oversized or unmatched response. Exit 2 indicates invalid arguments. A mismatch alone does not describe the reason for a failure.

## Optional feedback

Read the printed `summary` and decide whether you want to share it. The tool uses a fixed vocabulary. It omits input values, paths, checksums, revision IDs, user text and diagnostic messages. An agent needs explicit user permission to post.

If you choose to [report an outcome or a blocker](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml), paste just the summary into the evidence field and add one safe observation. Specify any version you checked. Omit original responses, project files, credentials and private links. Public reports can be read by anyone. Describe separate tasks if you report reuse. A retry of the same job is one task.
