# Read a checked label PDF with PyMuPDF and ZXing-C++

Use [the runnable recipe](../../integrations/pymupdf-zxing-label/check.py) to fit approved copy in the synthetic [refill label](../../packages/packaging/examples/consumer/task.md) and verify the exported page through a downstream PDF reader. The checked profile is `basic-label-v1`.

## Run the recipe

Use Python 3.12 or 3.13 and an activated virtual environment. Download the [packaging alpha.10 wheel](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/agent_domain_packaging-0.1.0a5-py3-none-any.whl), and match its SHA-256 against the [release checksums](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.10/SHA256SUMS) before installing. Run from a repository checkout and pass a fresh output directory with an existing parent.

```sh
python -m pip install ./agent_domain_packaging-0.1.0a5-py3-none-any.whl PyMuPDF==2.2
```

Before running the recipe, use `adp-packaging describe` and check that `/result/version` is `0.1.0a5`. Stop if the version differs.

```sh
python integrations/pymupdf-zxing-label/check.py label-output
```

The recipe copies the approval JSON into its output folder and encodes the task's 4.25 mm minimum there. The first PDF exports at the original size. The subsequent `validate` call reports `fail` with `TEXT_UNSAFE`. A size-only edit retains the product anchor and the next CLI validation passes. Before committing, the recipe matches the PDF hash against the export receipt. PyMuPDF opens that PDF, checks the page size, measures Helvetica text spans and their bounds inside the specified safe area, and rasterizes the approved barcode region in grayscale at 600 DPI. ZXing-C++ reads the EAN-13 from those pixels. [PyMuPDF text extraction](https://pymupdf.readthedocs.io/en/latest/app1.html) · [PyMuPDF rasterization](https://pymupdf.readthedocs.io/en/latest/recipes-images.html) · [ZXing-C++ Python bindings](https://github.com/zxing-cpp/zxing-cpp/blob/master/wrappers/python/README.md)

## Separate label checks

Two [recorded CLI checks](label-command-results.json) used package 0.1.0a5 with synthetic inputs. The font comparison flagged unsafe text at 5 mm and undersized type at 4 mm. The 4.25 mm candidate passed. The approval audit flagged the same EAN-13 on two distinct SKUs for review. These checks run separately from the PyMuPDF and ZXing recipe.

## Observed scope

In the 0.1.0a4 run, the 5 mm candidate failed with `TEXT_UNSAFE`. The revised PDF matched the digest in the earlier run. The wheel, PyMuPDF 2.2 and ZXing-C++ 3.2.1 passed on Windows with Python 3.12.0. The product name appears at x = 33 mm, y = 28 mm in 4.25 mm Helvetica, and the barcode decodes as `2345678901234`. [Earlier 0.1.0a3 run](../../integrations/pymupdf-zxing-label/observed.json)

PyMuPDF is an optional external dependency for this recipe under its own AGPL/commercial licensing. The package's validator uses a different PDF stack and the same ZXing-C++ decoder. This fixture check covers PDF text-span geometry and raster decoding. Print tolerances, barcode grading and legal approval are outside the check. [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html)
