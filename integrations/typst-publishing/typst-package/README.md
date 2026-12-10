# adp-catalog-insert

Local package for Typst 0.15.1. Given bytes from a validated, single-page A4 PDF, it inserts that page into the calling document. The caller supplies the file bytes and can pass alternative text.

```typst
#import "@local/adp-catalog-insert:0.1.0": catalog-insert
#catalog-insert(read("catalog.pdf", encoding: none), alt: "Two product cards.")
```

See the [end-to-end catalog recipe](https://agent-domain-platforms.github.io/agent-domain-platforms/integrations/typst-publishing/) for the versioned CLI workflow and native PDF readback. The code is Apache-2.0.
