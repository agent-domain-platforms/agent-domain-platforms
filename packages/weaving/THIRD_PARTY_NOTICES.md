# Third-party notices and provenance

The release implementation and both synthetic WIFs under `examples/` are original project material under Apache-2.0. The WIF reader, numeric-token patcher and float analysis adapt code from the project's earlier weaving prototypes. The bounded treadling search uses the same project float rules and the Python standard library. External compatibility inputs are not bundled.

## References examined in preceding validation

- **Weave Generator 1.0.0**, commit `391fd1e962642045432e129e28a665b62355117f`, CC0-1.0. Earlier compatibility experiments used its editor and the draft implementation in `weavegen/core/draft.py`. The alpha's drawdown is computed with its own standard library implementation. Weave Generator code, assets and NumPy are absent from the distribution. [Pinned upstream project](https://github.com/TrumanFung/Weave-Generator/tree/391fd1e962642045432e129e28a665b62355117f)
- **WIF 1.1 specification**, Ravi Nielsen, 20 April 1997. Used as a format reference. The specification text is external and is absent from the distribution. [Specification](http://www.tantradharma.com/maplehill/wif/wif1-1.txt)

The earlier research corpora are separate from this release. The runnable examples and their test variants are synthetic.

Build-time tools are setuptools (MIT) and the optional `build` frontend (MIT). They are used from the build environment. [Setuptools license](https://github.com/pypa/setuptools/blob/main/LICENSE) · [build license](https://github.com/pypa/build/blob/main/LICENSE)
