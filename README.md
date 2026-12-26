# Agent Domain Platforms

Open-source libraries for quilt pattern audits, multilingual subtitle retiming, stage lighting patch reconciliation, WIF weaving edits, product-card PDFs, FreeSewing Sandy patterns, EAN-13 labels and stained-glass SVG/DXF. Agents can validate edits against a saved revision and recover from failed candidates.

[Find all 11 libraries by input and task](site/libraries.json) · [Download the JSON index](https://agent-domain-platforms.github.io/agent-domain-platforms/libraries.json)

Choose a [validation check by input and decision](docs/validation-checks.json) across eight domains. For example, trace a CSV field change to a saved original, compare an EAN-13 to its approval, or check a glass sheet or quilt width before cutting. Each entry links to the package instructions and tells an agent when to stop for review. Check the available operations in your build before using `explain-overlaps` or `check-trim --exact`.

[Try eleven source workflows](docs/insight-workflows.md) · [Find the command for your input (JSON)](docs/insight-workflows.json) · [Earlier validation changes](docs/validation-preview.md). The tagged installers below retain their published behavior.

Three tools ship separately. Each entry in the index has its own version, input requirements, limitations, installation command and CLI contract.

| Task | What the tool checks | Release |
| --- | --- | --- |
| [Archive scans](packages/archives/) | Missing or duplicate pages against a trusted register and OCR affected by rescans | [v0.1.0a1](https://github.com/agent-domain-platforms/archive-scans/releases/tag/v0.1.0a1) |
| [Genealogy media](packages/genealogy/) | GEDCOM 7 media links against a trusted inventory made before moving files | [v0.1.0a1](https://github.com/agent-domain-platforms/genealogy-media/releases/tag/v0.1.0a1) |
| [Photo handoff](packages/photo/) | Changes between two selection CSVs, ambiguous matches and accompanying XMP files | [v0.1.0a1](https://github.com/agent-domain-platforms/photo-handoff/releases/tag/v0.1.0a1) |

**Tabletop RPGs.** Tablebranch is a separate project for game masters. [Prepare a session around an absent player](https://agent-domain-platforms.github.io/tablebranch/#prepare-session) or [transfer one Foundry VTT journal text page offline](https://agent-domain-platforms.github.io/tablebranch/#journal-pages). Its [agent workflow index](https://agent-domain-platforms.github.io/tablebranch/agent.json) includes installation steps, example inputs and checks. Keep the GM brief private.

[Find a workflow by task](https://agent-domain-platforms.github.io/agent-domain-platforms/workflows.json) · [Compare supported inputs and stop conditions](site/selection.json) · [Raw JSON](https://raw.githubusercontent.com/agent-domain-platforms/agent-domain-platforms/main/site/selection.json)

[Check an installer digest or find a missing Skill](docs/discovery.md#check-a-skill-from-a-directory) · [Check which commands ship together](site/commands.json) · [Compare an installed CLI with its release](docs/discovery.md#check-commands-before-chaining-edits)

[Eight checked examples](examples/verified/README.md) · [Public task portal](https://agent-domain-platforms.github.io/agent-domain-platforms/) · [Find, compare and install](docs/discovery.md) · [Machine-readable platform index](capabilities.json) · [Choose a platform](docs/catalog.md) · [한국어 통합 계획](docs/plan.ko.md)

[Find a repository by task](docs/discovery.md#search-without-a-project-name) if a Skill search misses it. The [local report helper](docs/workflow-report.md) prepares a short note for a single command or a blocker without uploading data.

[Check a cached Skill](docs/discovery.md#check-a-skill-from-a-directory) against this checkout before relying on a directory listing. You can compare the raw file offline without installing it.

[Report a workflow result or blocker](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml) for any package. Reports are optional and public. Omit private data and raw CLI output. Agents need user permission before posting.

[Experimental feature roadmap (한국어)](docs/experimental-roadmap.ko.md) describes planned extensions; it does not add supported capabilities to the current release.

This is an experimental alpha. The **platform architecture is broader than the first supported profiles**. A profile limits what is currently implemented and verified; it does not turn the platform into a single-purpose tool. An API, MCP wrapper, or a single end-to-end automation is not the definition of this project.

[한국어로 입력 조건과 실행 방법 보기](https://agent-domain-platforms.github.io/agent-domain-platforms/ko/)

## Find a task by file extension

For an exact set of source files, look up `by_file_set` in the [live workflow index](https://agent-domain-platforms.github.io/agent-domain-platforms/workflows.json). Sort the lowercase extensions and keep duplicates. For example, `json+wif+wif` finds the WIF export comparison with approved edits. [Read the input conditions](docs/discovery.md#look-up-an-exact-file-set) before choosing.

### Find workflows offline by file extension

Extract the [source ZIP with the input matcher](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip) and run this from its root with Python 3.12. For two subtitle tracks and a cut list, pass one extension per file. The command reads local indexes without opening your files or installing a package.

```sh
python -I -S -B tools/try_workflow.py --match-inputs srt srt json
```

Read `candidates` for introductory checks and missing files. Read `workflows` for additional tasks that match the exact file set. For example, `--match-inputs wif json wif` finds a comparison of the original and edited weaving drafts against an approval list. [Check the input requirements and limits before choosing](docs/discovery.md#match-the-files-you-have).

## Try a task before adopting the CLI

**Python 3.12, no package install.** Extract the [checked source ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip). From its root, apply a [video cut list to Korean and English SRT subtitles](examples/decisions/subtitles/README.md) offline.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out local-subtitles
python -I -S -B tools/try_workflow.py subtitles --verify local-subtitles
```

This checks four cuts in two tracks, holds six cues for review and exports the reviewed pair using bundled synthetic decisions. To try `weaving`, `quilting` (JSON) or `lighting`, change the domain in both commands and choose a new folder. The local run uses the extracted sources. The published package route below checks the release archive.

### See the outputs or check a published package

See [what survives a failed edit](examples/decisions/README.md), including a rejected WIF treadle, a stale pattern export and an overflowing label.

**CSV to a Typst product catalog.** [Prepare a price list with stable row IDs](examples/decisions/publishing/table-csv/README.md) for the four-column A4 table. For a two-card sheet with approved photos, [check image dimensions and product IDs first](examples/decisions/publishing/fit.md).

**Quilt pattern resize.** The [quilt yardage calculator example](examples/decisions/quilting/README.md) checks a cutting chart for two sizes around a fixed center panel. See why five columns fail, how six columns fit and why five strips round up to a yard of block fabric. [Compare the grids](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/fixed-center-panel/).

See [eight examples and their checked outputs](examples/verified/README.md). You can inspect the [two subtitle tracks and review report](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/4061d6a2c5f5a95fb7124790f8cfa1c828cfd52b/examples/verified/subtitles/sample) or [compare two checked label PDFs](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/4061d6a2c5f5a95fb7124790f8cfa1c828cfd52b/examples/verified/packaging/sample) without installing software.

From the root of the [tested source ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip), use Python 3.12. The first and last commands run offline. The middle command fetches the published package, verifies its SHA-256, installs dependencies temporarily and creates local results.

~~~sh
python tools/try_workflow.py subtitles --plan
python tools/try_workflow.py subtitles --out trial-subtitles
python tools/try_workflow.py subtitles --verify trial-subtitles
~~~

Choose a domain in the [repository catalog](site/catalog.json) or the [public catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json). Each worked_example entry includes the exact argument lists, sample result, artifacts, hashes and source revision. Examples use synthetic data. No data is uploaded.

To check a bundled run and prepare a local summary, use `python tools/try_workflow.py subtitles --summary local-subtitles` with your output folder. It sends nothing. If you report a result, select whether you viewed a sample, ran an example or used your own files.

Have files ready? Use the [first checks for local files](docs/first-checks/README.md). Each `first_check` in the public catalog lists input requirements, an installed version check, commands with example filenames and fields to inspect before proceeding.

## Alpha 10 workflows

[GitHub prerelease](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.10) · [Verification and limits](docs/verification-alpha10.md) · [Machine-readable index](capabilities.json)

| Package | Version | Workflow | Experimental workflow |
| --- | --- | --- | --- |
| [agent-domain-publishing](packages/publishing/README.md) | `0.1.0a6` | Plan cell edits from two CSV price lists with matching row IDs and order | Move a row and inspect the resulting page breaks in a four-column PDF |
| [agent-domain-weaving](packages/weaving/README.md) | `0.1.0a6` | Compare a source WIF with an export and an explicit list of intended edits | Protect selected drawdown crossings during a treadling search |
| [agent-domain-garment](packages/garment/README.md) | `0.1.0-alpha.5` | Check the physical scale of a Sandy SVG against its reference rectangle | Change waist and waist-to-floor measurements together in a single candidate |
| [agent-domain-packaging](packages/packaging/README.md) | `0.1.0a5` | Compare label font sizes against one approval and inspect PDF evidence | Check two SKU and EAN-13 pairs for a repeated code |
| [agent-domain-stained-glass](packages/stained-glass/README.md) | `0.1.0a6` | Find seam positions within material limits for two rectangular pieces | Generate a three-strip SVG guide with two specified seam gaps |
| [agent-domain-quilting](packages/quilting/README.md) | `0.1.0a3` | Compare alternative column counts around a fixed center panel | Compare cutting rows and purchase lengths at different usable fabric widths |
| [agent-domain-subtitles](packages/subtitles/README.md) | `0.1.0a4` | Review Korean and English cue decisions by deletion interval | Flag short remaining cues using a caller-supplied duration threshold |
| [agent-domain-lighting](packages/lighting/README.md) | `0.1.0a3` | Compare two patch validations against one MVR design | Find contiguous free DMX slots within one universe |

## Source installs for quilting, subtitles and lighting

Choose a task and read the package's example before installing. Each package targets Python 3.11 or later. Run the install command from the repository root in a virtual environment.

| Task | Install from source | Inspect the supported profile |
| --- | --- | --- |
| [Check quilt cutting quantities and fabric requirements by size](packages/quilting/README.md) | `python -m pip install ./packages/quilting` | `adp-quilting capabilities` |
| [Reconcile multilingual SRT subtitles after a recut](packages/subtitles/README.md) | `python -m pip install ./packages/subtitles` | `adp-subtitles capabilities` |
| [Compare an MVR lighting design with a venue patch CSV](packages/lighting/README.md) | `python -m pip install ./packages/lighting` | `adp-lighting capabilities` |

## Domain source distributions

Each repository below contains the selected release's source, tests, CLI contract, a runnable example, checked output files and an optional agent skill. You can run the example or check the bundled files offline from that repository. Submit source changes here for all eight packages.

| Domain | Source repository | Package | Command |
| --- | --- | --- | --- |
| Fixed-layout PDF publishing and product catalogs | [publishing-pdf](https://github.com/agent-domain-platforms/publishing-pdf) | `agent-domain-publishing` | `adp-publishing` |
| WIF weaving drafts, drawdown and repeating floats | [weaving-wif](https://github.com/agent-domain-platforms/weaving-wif) | `agent-domain-weaving` | `adp-weaving` |
| Parametric sewing patterns and seam geometry | [garment-patterns](https://github.com/agent-domain-platforms/garment-patterns) | `agent-domain-garment` | `adp-garment` |
| SVG packaging labels and checked PDF output | [packaging-labels](https://github.com/agent-domain-platforms/packaging-labels) | `agent-domain-packaging` | `adp-packaging` |
| Stained glass panel design and SVG/DXF export | [stained-glass-design](https://github.com/agent-domain-platforms/stained-glass-design) | `agent-domain-stained-glass` | `adp-stained-glass` |
| Quilt cutting lists and fabric yardage by size | [quilting-patterns](https://github.com/agent-domain-platforms/quilting-patterns) | `agent-domain-quilting` | `adp-quilting` |
| Retime two SRT subtitle tracks and review cues across cuts | [subtitles-recut](https://github.com/agent-domain-platforms/subtitles-recut) | `agent-domain-subtitles` | `adp-subtitles` |
| MVR fixture matching and DMX patch CSV validation | [lighting-patch](https://github.com/agent-domain-platforms/lighting-patch) | `agent-domain-lighting` | `adp-lighting` |

Use the same repository name to [identify an installer, check commands and preview an example](docs/discovery.md#find-a-package-from-a-repository-name). These lookups work offline from the central checkout.

```sh
python -I -B tools/check_skill.py weaving-wif
python -I -S -B tools/check_commands.py weaving-wif --require search --require compare-edits
python -I -S -B tools/try_workflow.py weaving-wif --plan
```

Compare the domain and version before using the release asset and SHA-256 from the first result. A repository name alone does not identify a package on a registry.

In this example, both requested commands ship with the release. The bundled WIF example uses `search` and leaves `compare-edits` for a separate check. Inspect `bundled_example.requested_outside_example` before relying on the sample for your workflow.

Each distribution's `source-manifest.json` identifies its canonical release commit and file hashes. [Generation tool](tools/build_domain_distributions.py) · [Organization navigation](https://agent-domain-platforms.github.io/)

## Examples for existing toolchains

Each guide links the tools, inputs, outputs and limits of a reproducible example. The project maintains these examples independently of upstream directories.

| Existing tool | Runnable integration |
| --- | --- |
| Typst | [Insert the checked catalog PDF through a native local Typst package](docs/integrations/typst-publishing.md) |
| Weave Generator | [Exchange the supported WIF fixture and compare drawdowns](docs/integrations/wif-interoperability.md) |
| FreeSewing Sandy | [Redraft committed settings with the native API and compare SVG](docs/integrations/freesewing-sandy.md) |
| PyMuPDF and ZXing-C++ | [Read PDF text geometry and decode the rendered EAN-13](docs/integrations/pymupdf-zxing-label.md) |
| ezdxf | [Read native DXF entities, identifiers and material areas](docs/integrations/ezdxf-stained-glass.md) |
| openpyxl | [Compare workbook cells with a verified quilt cutting list](docs/integrations/openpyxl-quilting.md) |
| pysubs2 | [Check both SRT tracks after four cuts and six boundary decisions](docs/integrations/pysubs2-subtitles.md) |
| pymvr | [Match MVR fixtures to the CSV handoff by UUID](docs/integrations/pymvr-lighting.md) |

[Public integration guides](https://agent-domain-platforms.github.io/agent-domain-platforms/integrations/) · [Predeclared ecosystem discovery retest](docs/ecosystem-discovery-protocol-2026-12-10.json)

## Find a task and inspect its contract

| Task keywords | Task guide | Agent Skill |
| --- | --- | --- |
| quilt cutting list, yardage, two-size resize, text PDF | [Check block counts and yardage](docs/tasks/quilting.md) | [quilt-cutting-list](skills/quilt-cutting-list/SKILL.md) |
| SRT, subtitle retiming, video cuts, EDL, timing drift | [Review cues crossing a cut](docs/tasks/subtitles.md) | [retime-srt-cuts](skills/retime-srt-cuts/SKILL.md) |
| MVR, DMX, CSV, Patch2PDF, GDTF footprints | [Find overlapping channel ranges](docs/tasks/lighting.md) | [mvr-dmx-patch](skills/mvr-dmx-patch/SKILL.md) |
| WIF weaving, threading, treadling, repeating floats, metadata preservation | [Four- or eight-shaft WIF editing](docs/tasks/weaving.md) | [wif-weaving](skills/wif-weaving/SKILL.md) |
| FreeSewing Sandy, skirt SVG, waistband seam length | [Pattern regeneration and checks](docs/tasks/garment.md) | [freesewing-sandy-pattern](skills/freesewing-sandy-pattern/SKILL.md) |
| PDF product cards, approved images, text overflow, layout swap | [A4 catalog editing](docs/tasks/publishing.md) | [pdf-product-cards](skills/pdf-product-cards/SKILL.md) |
| SVG label, Helvetica, safe area, EAN-13 PDF verification | [Label editing and checks](docs/tasks/packaging.md) | [ean13-label-editing](skills/ean13-label-editing/SKILL.md) |
| Stained glass, shared seam, material area, SVG DXF | [Rectangular panel editing](docs/tasks/stained-glass.md) | [stained-glass-panels](skills/stained-glass-panels/SKILL.md) |

The [eight optional Skills](https://github.com/agent-domain-platforms/agent-domain-platforms/tree/skills-v0.1.7/skills) help an agent decide whether the current profile fits and operate the existing domain platform. They do not extend its supported inputs or require an internal LLM. Inspect the constraints before installing. GitHub CLI provides a public skill search, for example `gh skill search WIF --json repo,skillName,description,path`. Search visibility depends on indexing and relevance; publication alone does not establish discovery or adoption.

## Platforms and first profiles

| Platform | Shared domain model and intended scope | First supported profile |
| --- | --- | --- |
| [Publishing](packages/publishing/) | Sources, documents, records, assets, layouts, templates, editions and output | Fixed A4 cards: text/image changes, complete-card slot exchange, rendering, overflow checks, commit and PDF export |
| [Weaving](packages/weaving/) | Drafts, threading, tie-up, treadling, drawdown, yarn and loom policies | Explicit four- or eight-shaft WIF: byte-preserving threading/treadling edits, drawdown and finite/repeating float checks |
| [Garment](packages/garment/) | Measurements, patterns, pieces, seams, notches, allowances and output | FreeSewing Sandy: constrained waist, waist-to-floor and allowance edits, recalculation, seam geometry and SVG/JSON |
| [Packaging](packages/packaging/) | Packages, labels, panels, dielines, copy, barcodes, approval specs and output | One simple label: approved copy, position and Helvetica size edits, explicit minimum size, safety margins, EAN-13 and rendered PDF checks |
| [Stained glass](packages/stained-glass/) | Panels, pieces, shared seams, materials, constraints and output | Two rectangular pieces in mm: scale, shared-seam edits, existing-material reassignment, geometry, material area and SVG/DXF |
| [Quilting](packages/quilting/) | Pattern sizes, cutting instructions, materials, purchase quantities and kits | Audit two structured rectangular quilt tables, resize one size and verify the cutting kit |
| [Subtitles](packages/subtitles/) | Source versions, tracks, edit timelines, review decisions and paired revisions | Apply ordered deletions to Korean and English SRTs, review each partial cue and verify the ZIP |
| [Lighting](packages/lighting/) | Designs, venue patches, fixture identities, proposals and handoffs | Match MVR 1.6 and a field CSV, flag ambiguous or overlapping assignments and verify the approved CSV |

The shared model column describes the long-term domain boundary, not a claim that every object or operation is implemented. Read each package's supported/unsupported profile before choosing it.

## How an agent uses a platform

1. Discover a platform through this repository and its machine-readable capability card.
2. Check whether the task fits its current profile, dependencies and limits.
3. Inspect a domain object and its revision; choose an operation rather than invoking a mandatory fixed workflow.
4. Create a candidate, calculate or render its required artifacts, and inspect validation evidence. Packaging names its candidate PDF-generation command `export`; call it before `validate` and `commit`.
5. Change the candidate or choose another operation when evidence fails.
6. Commit only the validated candidate; deliver and independently inspect that revision's output using the domain's contract. Other domains export the committed revision; packaging commits the candidate PDF that was already exported and checked.
7. Query a request receipt after a lost response and retry without duplicating a change.

```mermaid
flowchart LR
  Agent[External agent] --> Discover[Capabilities and supported profiles]
  Agent --> Inspect[Inspect state and receipts]
  Inspect --> Edit[Candidate operations]
  Edit --> Derive[Calculate, render or export candidate artifact]
  Derive --> Check[Validate exact candidate and artifacts]
  Check -->|failure evidence| Agent
  Check --> Commit[Commit revision]
  Commit --> Export[Deliver committed output and independently reread]
  Inspect <--> Store[(Domain objects, revisions and artifacts)]
  Edit <--> Store
  Derive <--> Store
  Commit <--> Store
```

The agent supplies the plan and decides the next operation. Each domain has its own JSON CLI and state store. No internal language model, hosted account, GUI or MCP server is required. The calling agent coordinates operations across domains.

## Install and try

Python 3.12 is the tested baseline for publishing, weaving, packaging and stained glass. Packaging currently requires Python 3.12 or 3.13; other packages declare their own minimum versions. Node.js 24 is the tested baseline for garment. Follow the installation and workflow examples in the package READMEs; additional rendering dependencies vary by domain.

The [platform index](capabilities.json) summarizes task intents, accepted inputs, outputs and unsuitable tasks in each platform's `selection_hints`. It also provides exact public archive URLs and SHA-256 values, installation argument arrays, capability-query argument arrays and runtime prerequisites. Use `released_capability_url` for the contract belonging to that archive; the relative `capability` path describes the current checkout and can include later development changes. Its `capability_response_pointer` is an RFC 6901 JSON Pointer: the empty string selects the top level for publishing, quilting and lighting. For the other five packages, read `/result`. These command names intentionally follow each package's actual contract. Execute Python installation inside an activated virtual environment, or use that environment's Python executable. Run the garment npm installation and capability query inside the same consumer project.

From a source checkout, install only the package you need:

```sh
python -m venv .venv
# Activate the virtual environment for your shell.
python -m pip install ./packages/weaving
```

Garment uses Node.js. Follow the [package instructions](packages/garment/README.md). The table above links to the current versions for all eight packages.

## Verification and boundaries

**Alpha 10 availability.** The released WIF CLI includes `compare-edits`, `search --protect` and input rejection hashes. The Sandy CLI includes `edit-measurements` and `diagnose-scale`. The original capability cards still label these features as development builds. [Reviewed corrections](docs/availability-alpha10.json) list the seven affected fields. Verify the original response first, then use `capability_corrections` from the matching task in the [catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json) to interpret those labels. Keep all input limits and experimental flags.

**Release history.** [Alpha 9](docs/verification-alpha9.md) introduced the previous workflow set. [Alpha 8](docs/verification-alpha8.md) updates subtitles to `0.1.0a2`. The profile now accepts one or more ordered, non-overlapping deletions. Quilting and lighting retain their [alpha 7 archives](docs/verification-alpha7.md).

The release gate is composable workflows per domain, explicit unsupported cases, stale-evidence rejection, last-committed-state preservation, retry behavior, and artifact checks that do not merely trust the writer's success flag. Package READMEs record exact commands and evidence. [Alpha 3 verification](docs/verification-alpha3.md) separates source preflight from exact release-archive checks; the [alpha 2 report](docs/verification.md) retains its historical results. [Public alpha 3 independent consumer results](docs/alpha3-consumer-results.md) retain four passed tasks and the publishing boundary defect; [alpha 4 verification](docs/verification-alpha4.md) records its correction separately. [Alpha 5 verification](docs/verification-alpha5.md) records the separate SVG cut guide and old-state compatibility. [Earlier consumer results](docs/alpha2-consumer-results.md) preserve the alpha 2 candidate trials. [Architecture and first validation scope](docs/architecture.md) explains the distinction between the final platform and this gate.

These tests do **not** establish that agents will discover or prefer these platforms in the open market. [The agent evaluation plan](docs/agent-evaluation.md) separates discovery, selection, composition and output quality. Manufacturing readiness, garment fit, printing certification, general file interoperability and concurrent writers are not implied by narrow synthetic-profile tests.

[Discovery-route recovery results](docs/discovery-recovery-2026-12-10.ko.md) record the new task portal and Skills, all 15 failed free-query trials, and a separate query-assisted weaving path that reached selection, public-package installation, composed edits, failure recovery and independently checked output. That assisted path is not evidence of spontaneous discovery or external adoption.

[Earlier unassisted retest](docs/unassisted-discovery-2026-12-10.ko.md): after publishing the five domain source distributions and organization navigation, five fresh Agents received only the unchanged tasks and neutral research instructions. Their reports recorded **0/5 target exposures, 0/5 inspections and 0/5 selections**. [Exact queries, alternatives and limits](docs/unassisted-discovery-results-2026-12-10.json) preserve the misses. Public availability and maintainer search diagnostics are not counted as autonomous discovery.

[Existing-tool ecosystem follow-up](docs/ecosystem-exposure-2026-12-10.ko.md): five executed integration examples were published, and two concrete examples appeared in upstream community category listings. The subsequent matched and broader-budget cohorts each recorded **0/5 target exposures, inspections and selections**. [All 60 queries and results](docs/ecosystem-discovery-results-2026-12-10.json) retain both cohorts separately. Community listing visibility is not counted as independent discovery or upstream endorsement.

[December 10 results / 12월 10일 결과](docs/dec10-results.ko.md) summarize releases, consumer trials, discovery and the experimental roadmap. [Publication records](docs/promotion-afternoon-2026-12-10.md) distinguish public entry updates and external submission status. The [17:00 name-free discovery trial](docs/agent-discovery-afternoon-2026-12-10.md) records five fresh Agents' queries, candidate choices and limits separately from named-package usage.

## Build and contribute

```sh
python -m pip install build
python tools/release.py check
python tools/release.py build
```

Build outputs are written under `artifacts/`. See [contribution guidance](CONTRIBUTING.md). Original project code is licensed under [Apache-2.0](LICENSE); each package lists dependencies and included third-party material in `THIRD_PARTY_NOTICES.md`.
