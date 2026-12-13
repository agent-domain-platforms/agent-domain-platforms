# Can Alpha 9 use my fixed-card inputs?

Use this local check when you already have two product rows, approved copy, and the PNGs cleared for each SKU. It checks the `fixed-card-a4@2` inputs used by Alpha 9 (`agent-domain-publishing` 0.1.0a5). Use the Python environment where that release is installed so the check can use its Pillow dependency. The check runs offline and reads from one local folder.

## Prepare the input folder

| File | Required contents |
| --- | --- |
| `document.json` | UTF-8 JSON with `"schema_version": 1` and a `products` list of exactly two rows, `SKU-A` first and `SKU-B` second. Each row contains the six strings `sku`, `name`, `price`, `spec`, `description`, and `image`. Use approved copy, a quoted price in whole KRW digits such as `"14900"`, and the selected PNG basename in `image`. |
| `approved-assets.json` | Explicit approval for both SKUs. For example, `{"SKU-A":["sku-a.png","sku-a-alt.png"],"SKU-B":["sku-b.png"]}`. Each SKU can instead use an object mapping each approved basename to its lowercase SHA-256. Include the selected image in its SKU's approvals. |
| Approved PNGs | Put each listed image directly in the same folder. The combined approvals must reference 2–16 distinct files. Each must be a single-frame 700 × 300 pixel RGB PNG of at most 8 MiB. Use lowercase letters, digits, hyphens, and underscores in basenames. Start with a letter or digit. The check rejects path components, links, and malformed PNGs. |

The two SKU strings are printed on the cards. Choose another workflow for different product IDs, table profiles, or editing an existing PDF. Supply approved PNGs that already match the profile. The checker preserves the text, SKUs, and image bytes. It reads only the two named JSON files and approved basenames. Each JSON file can be up to 1 MiB, and the assembled request must fit the CLI's 48 MiB limit. Use a folder under your control while the check runs.

## Check, then try the actual CLI

Review the [input checker](check_input.py) and [test script](test_input.py). Run the check from the central repository root with your prepared folder at `card-input`.

```sh
python examples/decisions/publishing/check_input.py --input-dir ./card-input
```

`decision: "eligible_for_init"` means the local input checks passed. Exit 1 returns `decision: "blocked"` and the first blocking code and field under `reasons`. Exit 2 indicates invalid arguments. An `/assets/<index>` location refers to the zero-based index in the sorted set of approved basenames. The report omits input values, filenames supplied by the caller, image bytes, and local paths.

To build a local request and run the release's actual fit check, use a fresh request filename and state location. Install Typst 0.15.1 and configure the pinned Noto Sans KR font directory as described in the tagged package guide. The request directory must support same-directory hard links so the checker can write a complete request without replacing another file. Keep the request and state in a private directory. The request contains the original product values and base64-encoded PNG bytes. Windows file permissions follow the destination directory. [Tagged publishing guide](https://github.com/agent-domain-platforms/agent-domain-platforms/blob/v0.1.0-alpha.9/packages/publishing/README.md#install-locally)

```sh
python examples/decisions/publishing/check_input.py --input-dir ./card-input --emit-request ./card-init.private.json
adp-publishing --state ./card-local-check init --request ./card-init.private.json
adp-publishing --state ./card-local-check inspect
```

Run `init` after `request_written: true`. A successful `init` establishes revision 0. For `INITIAL_VALIDATION_FAILED`, read `error.diagnostics` locally and use approved replacement copy if appropriate. A failed initialization can leave local state files. `inspect` returns `NOT_INITIALIZED` when no revision was committed. The CLI makes the final determination for this profile, including actual layout and overflow. Inspect the result before publication.

## Reproduce with bundled synthetic inputs

With the same installed Python and CLI on `PATH`, run this from the repository root. The output directory must be new. The test copies the [bundled synthetic product rows](../../../packages/publishing/src/agent_domain_publishing/resources/example.json) and their images and checks both acceptance and refusal. It also sends a structurally eligible long description to the CLI and expects `DESCRIPTION_OVERFLOW`.

```sh
python -B -O examples/decisions/publishing/test_input.py --package packages/publishing --out trial-card-fit
```
