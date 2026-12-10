// SPDX-License-Identifier: Apache-2.0
#import "@local/adp-catalog-insert:0.1.0": catalog-insert
#let edition = json("edition.json")
#set text(font: "Noto Sans KR")

#page(paper: "a4")[
  = Sample product catalog
  Committed edition

  #text(size: 8pt, edition.revision_id)
]
#catalog-insert(read("catalog.pdf", encoding: none), alt: "Two sample product cards.")
