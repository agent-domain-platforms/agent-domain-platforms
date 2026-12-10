// SPDX-License-Identifier: Apache-2.0
#let catalog-insert(pdf, alt: none) = page(
  paper: "a4",
  margin: 0pt,
  image(pdf, format: "pdf", page: 1, width: 100%, alt: alt),
)
