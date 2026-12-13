# Compare planned warp bouts with the WIF end count

The synthetic draft specifies 72 warp ends. Entered bouts of 24, 24, and 16 total 64 ends, so the plan is eight ends short.

```sh
adp-weaving inspect --input eight-shaft-72-ends.wif
```

In Alpha 9 (`adp-weaving 0.1.0a5`), `result.domain.ends` is the draft's warp-end count. It matched `[WARP] Threads=72` and the 72 explicit threading entries in this file. The CLI reads the draft. The operator supplies the ends planned per bout, and the comparison sums those values separately. The CLI has no native bout-count command.

| Entered ends per bout | Total | Entered total minus draft ends |
| --- | ---: | ---: |
| 24, 24, 16 | 64 | −8 |
| 24, 24, 24 | 72 | 0 |
| 28, 20, 24 | 72 | 0 |

The last two plans match the same total despite different allocations. A matching total leaves the distribution across bouts and the physical count, threading, sleying, and tension to the operator. This test used hypothetical entries and synthetic files. No real warp was counted.

A second WIF declared 72 ends but omitted threading entry 72. `inspect` rejected it as `UNSUPPORTED_SPARSE_OR_EXTRA` in `THREADING`. Both inputs stayed unchanged and no workspace was created. [Positive WIF](eight-shaft-72-ends.wif) · [Negative WIF](eight-shaft-missing-end.wif) · [Field values, comparisons and hashes](verification.json)
