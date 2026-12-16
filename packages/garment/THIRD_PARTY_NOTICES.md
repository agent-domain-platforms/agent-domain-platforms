# Third-party notices

Original release code and the synthetic settings examples are licensed under Apache-2.0; see LICENSE. Dependencies keep their original licenses. This package references npm dependencies and does not vendor their source, research corpora, pattern PDFs, photographs, body datasets, or upstream binaries. Generated FreeSewing output is not a transfer of upstream authorship or an assurance of physical fit.

License inspection date: 2026-12-10. The installed package manifests and available license/README notices were inspected. The FreeSewing repository license was also retrieved directly from its upstream URL below. Version numbers below describe the pinned dependency resolution; reinstall with the repository lockfile. npm installation without that lockfile may resolve allowed transitive ranges differently.

## FreeSewing (MIT)

Upstream: https://codeberg.org/freesewing/freesewing
License source: https://codeberg.org/freesewing/freesewing/src/commit/ba3f3f4eae37271af6754a1d4f9543ca6e30aa45/LICENSE

| Package | Version | Relationship |
| --- | --- | --- |
| @freesewing/config | 4.10.2 | Direct |
| @freesewing/core | 4.10.2 | Direct |
| @freesewing/plugin-bin-pack | 4.10.2 | Direct |
| @freesewing/plugin-ringsector | 4.10.2 | Direct |
| @freesewing/plugin-theme | 4.10.2 | Direct |
| @freesewing/plugin-transform | 4.10.2 | Direct |
| @freesewing/sandy | 4.10.2 | Direct |
| @freesewing/snapseries | 4.10.2 | Direct |
| @freesewing/core-plugins | 4.10.2 | Transitive |
| @freesewing/plugin-annotations | 4.10.2 | Transitive |
| @freesewing/plugin-measurements | 4.10.2 | Transitive |
| @freesewing/plugin-mirror | 4.10.2 | Transitive |
| @freesewing/plugin-round | 4.10.2 | Transitive |
| @freesewing/plugin-sprinkle | 4.10.2 | Transitive |

Package manifests declare MIT. Direct-package author credits include Joost De Cock, Wouter van Wageningen (plugin-transform), and AlfaLyr (Sandy). The installed FreeSewing packages do not include a standalone LICENSE file; the actual upstream repository notice follows.

```text
MIT License

Copyright (c) 2022 Joost De Cock

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

```

## SVG XML reader

The source candidate uses `saxes` 6.0.0 (ISC) by Louis-Dominique Dubeau. The npm package declares ISC in `package.json` and identifies its upstream repository at https://github.com/lddubeau/saxes. Its transitive dependency `xmlchars` 2.2.0 (MIT) ships an MIT LICENSE credited to Louis-Dominique Dubeau and contributors. Both versions and licenses were checked against the npm archives on 2026-12-16. The package installs these dependencies separately.

## Other transitive dependencies

| Package | Version | License and evidence | Author/upstream |
| --- | --- | --- | --- |
| bezier-js | 6.1.4 | MIT in installed package.json, README and src/bezier.js header | Pomax; https://github.com/Pomax/bezierjs |
| hooks | 0.3.2 | MIT in installed package.json licenses array and README | Brian Noguchi; https://github.com/bnoguchi/hooks-js |
| lodash.clonedeep | 4.5.0 | MIT; installed LICENSE reproduced below | https://github.com/lodash/lodash |
| lodash.get | 4.4.2 | MIT; same installed LICENSE | https://github.com/lodash/lodash |
| lodash.set | 4.3.2 | MIT; same installed LICENSE | https://github.com/lodash/lodash |
| lodash.unset | 4.5.2 | MIT; same installed LICENSE | https://github.com/lodash/lodash |

bezier-js and hooks ship MIT declarations but no standalone full LICENSE text in the inspected distributions. Their original attribution/declarations remain in the installed dependency files; this notice does not invent a missing copyright date or relicense them. The MIT permission/warranty terms are reproduced above. Preserve dependency notices when distributing bundled dependency code.

The four lodash distributions carry this identical notice, including its documentation-sample and external-library qualifications:

```text
Copyright jQuery Foundation and other contributors <https://jquery.org/>

Based on Underscore.js, copyright Jeremy Ashkenas,
DocumentCloud and Investigative Reporters & Editors <http://underscorejs.org/>

This software consists of voluntary contributions made by many
individuals. For exact contribution history, see the revision history
available at https://github.com/lodash/lodash

The following license applies to all parts of this software except as
documented below:

====

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

====

Copyright and related rights for sample code are waived via CC0. Sample
code is defined as all source code displayed within the prose of the
documentation.

CC0: http://creativecommons.org/publicdomain/zero/1.0/

====

Files located in the node_modules and vendor directories are externally
maintained libraries used by this software which have their own
licenses; we recommend you read them, as their terms may differ from the
terms above.

```

No GarmentCode, GarmentCodeData, Valentina, Purl Soho, Peppermint, or FabricLove source patterns or assets are bundled. Their appearance in earlier research does not grant rights to reuse them in this release. All settings in examples/sandy.json and examples/size-table.json are synthetic. The S/M/L labels in the size table are illustrative identifiers, not a published sizing standard or personal measurement records. The unchanged examples/public-task.json is the historical alpha.3 synthetic task. No dependency or third-party license changes accompany these examples.
