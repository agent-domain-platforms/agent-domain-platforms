# First checks for local files

Pick the row that fits your input. The first column opens the task portal. The last column links to the same repository you can inspect offline. Each guide shows the required files, the installed version to check, the first commands and how to read a result. Use copies and a fresh state path. Decide how to handle any flagged items before moving on.

| Starting point | What to check | Agent instructions |
| --- | --- | --- |
| [A WIF draft](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/#your-files) | Repeat edges and maximum float length | [Guide](../tasks/weaving.md) · [JSON](../../site/tasks/weaving/first-check.json) |
| [Korean and English SRTs and known cut times](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/subtitles/#your-files) | Cues crossing the cuts on the original timeline | [Guide](../tasks/subtitles.md) · [JSON](../../site/tasks/subtitles/first-check.json) |
| [An MVR design and venue patch CSV](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/lighting/#your-files) | Fixture IDs and address ranges | [Guide](../tasks/lighting.md) · [JSON](../../site/tasks/lighting/first-check.json) |
| [A rectangular quilt pattern with two sizes](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/#your-files) | Piece counts, lengths and fabric purchases | [Guide](../tasks/quilting.md) · [JSON](../../site/tasks/quilting/first-check.json) |
| [Product rows in JSON](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/publishing/#your-files) | Which rows fit on each catalog page | [Guide](../tasks/publishing.md) · [JSON](../../site/tasks/publishing/first-check.json) |
| [Skirt measurements in mm](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/garment/#your-files) | Sandy settings and optional waistband height | [Guide](../tasks/garment.md) · [JSON](../../site/tasks/garment/first-check.json) |
| [An editable SVG and approval data](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/packaging/#your-files) | Copy, text fields and label geometry before proofing | [Guide](../tasks/packaging.md) · [JSON](../../site/tasks/packaging/first-check.json) |
| [A straight-line vector PDF](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/#your-files) | Closed outlines, open paths and reference dimensions | [Guide](../tasks/stained-glass.md) · [JSON](../../site/tasks/stained-glass/first-check.json) |

## Three checks that change the decision

- [Count a float across the repeat](weaving-repeat/README.md) in an eight-shaft WIF. A finite check passes while the repeated draft exceeds the limit.
- [Compare planned bouts with a 72-end draft](weaving-bouts/README.md). The WIF supplies a total. The person winding the warp supplies the planned counts.
- [Check an SVG scale box](garment-scale/README.md). An unchanged page size can hide a halved reference rectangle.

## Before using a file

1. Read the supported inputs and the limits in the guide. Follow the setup link to install the required version in an approved environment.
2. Run the version check in that same environment. Its JSON pointer identifies the version in the CLI response. Stop if the version differs or is missing.
3. The step arguments are templates. Substitute filenames and returned IDs, read the conditions and inspect each response before the next step. An exit code of zero can accompany a finding that needs review.

The [public catalog](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json) embeds these guides under `first_check`. To try a workflow before using your own files, see the [checked synthetic examples](../../examples/verified/README.md). Use only synthetic details in optional public reports.

## Two common input questions

- [How do I turn a video cut list into original-time deletions?](../../examples/decisions/subtitles/README.md) Compare two SRT cues at a boundary and across a cut.
- [Do my two fixed product cards fit the input profile?](../../examples/decisions/publishing/fit.md) Check approved assets and SKU fields locally before rendering.
