# Quilt, subtitle and lighting workflows in alpha 7

Release [v0.1.0-alpha.7](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.7) groups the first experimental Python packages for three tasks. Each package has version `0.1.0a1`. The other five packages retain their prior archives and tags.

| Package | Local tests | Profile exercised | What remains unverified |
| --- | ---: | --- | --- |
| [Quilting](tasks/quilting.md) | 10 | Two valid size tables and three incorrect tables, candidate resize, commit replay and kit verification | Physical fabric yield, arbitrary PDFs and curved pieces |
| [Subtitles](tasks/subtitles.md) | 5 | Korean and English SRT, three source-clock deletions, boundary review, commit replay and ZIP readback | Audio alignment, translation quality and editor interoperability |
| [Lighting](tasks/lighting.md) | 13 | Synthetic MVR 1.6 and field patch CSV, blocked conflicts, commit replay and handoff verification | Vendor-generated files, GDTF interpretation and consoles |

Local verification used Python 3.12 on Windows. All three wheels were installed together in one clean environment. All three source distributions were installed in a second environment. Both passed dependency checks and the installed command workflows. The fixtures are synthetic. These tests do not measure external adoption.

## Reproduce

From a checkout of the matching tag, activate a clean Python environment. Install the three wheels listed in [the release manifest](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.7/release-manifest.json) after verifying their SHA-256 digests. Run these commands at the repository root.

```sh
python -m pip check
python tools/check_alpha7_installs.py
```

Repeat in another clean environment with the three source distributions. The check uses the installed executables and the checkout's examples. It writes temporary state and artifacts. For package-level tests, run `python tools/release.py check quilting subtitles lighting`.
