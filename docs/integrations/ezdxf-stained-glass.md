# Read a stained-glass DXF with ezdxf

Use [the runnable recipe](../../integrations/ezdxf-stained-glass/check.py) to move a shared seam in the synthetic [two-piece panel](../../packages/stained-glass/examples/two-rectangles.json), recover from a material-cap failure, and read the resulting DXF into a downstream Python CAD workflow. The checked profile is `two-rectilinear-pieces-mm-v1`.

## Run the recipe

Use Python 3.11 or later and an activated virtual environment. Download the [stained-glass alpha.10 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_stained_glass-0.1.0a6-py3-none-any.whl), and match its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) before installing. Run from a repository checkout and pass a fresh output directory with an existing parent.

```sh
python -m pip install ./agent_domain_stained_glass-0.1.0a6-py3-none-any.whl
```

Before running the recipe, use `adp-stained-glass capabilities` and check that `/result/version` is `0.1.0a6`. Stop if the version differs.

```sh
python integrations/ezdxf-stained-glass/check.py glass-output
```

The CLI rejects the seam-only candidate under the amber allocation cap. The recipe reassigns the left piece to blue, reuses the same caps and exports the passing committed revision. It then checks the file hash against the CLI receipt and calls `ezdxf.readfile` and the ezdxf auditor. Four modelspace polylines are read and checked against explicit task geometry. The recipe calculates the area from their vertices and reads the piece, material and shared-seam identities from `SGPROBE` XDATA. [ezdxf file reading](https://ezdxf.readthedocs.io/en/stable/usage_for_beginners.html) · [LWPOLYLINE fields](https://ezdxf.readthedocs.io/en/stable/dxfentities/lwpolyline.html)

## Observed scope

The 0.1.0a5 wheel and ezdxf 1.4.3 passed on Windows with Python 3.12.0. The reader confirmed millimetres, a seam at x = 80 mm, contiguous pieces of 4,800 and 1,200 mm², and 6,000 mm² assigned to blue. The DXF audit reported zero errors and zero fixes. [Earlier 0.1.0a3 run](../../integrations/ezdxf-stained-glass/observed.json)

The CLI also uses ezdxf to write the DXF. This is a public-library readback and geometry comparison with the task fixture. The verified handoff covers this R2010 file with straight polylines and project-specific XDATA. Fabrication and other CAD/CAM readers are outside the check.
