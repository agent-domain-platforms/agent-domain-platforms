# SPDX-License-Identifier: Apache-2.0
"""Regenerate this package's original synthetic label using only stdlib.

The approval and expected workflow JSON files are independently authored.
No upstream fixture, font file, network, or path outside this directory is used.
"""
from pathlib import Path

PAYLOAD = "1234567890128"  # Synthetic data; no GS1 allocation claim.
L = ("0001101", "0011001", "0010011", "0111101", "0100011",
     "0110001", "0101111", "0111011", "0110111", "0001011")
G = ("0100111", "0110011", "0011011", "0100001", "0011101",
     "0111001", "0000101", "0010001", "0001001", "0010111")
PARITY = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def barcode_path(payload: str) -> str:
    """Encode the standard EAN-13 module grammar, not an imported image."""
    if len(payload) != 13 or not payload.isascii() or not payload.isdigit():
        raise ValueError("Expected 13 ASCII digits")
    checksum = (-sum(int(c) * (1 if i % 2 == 0 else 3)
                     for i, c in enumerate(payload[:12]))) % 10
    if checksum != int(payload[-1]):
        raise ValueError("Invalid check digit")
    left = "".join((L if kind == "L" else G)[int(c)]
                   for kind, c in zip(PARITY[int(payload[0])], payload[1:7]))
    right = "".join("".join("1" if bit == "0" else "0"
                             for bit in L[int(c)]) for c in payload[7:])
    bits = "101" + left + "01010" + right + "101"
    assert len(bits) == 95
    segments = []
    for i, bit in enumerate(bits):
        if bit != "1":
            continue
        x = 27.25 + i * 0.5  # 11X quiet zone before first bar.
        bottom = 97.5 if i in (0, 2, 46, 48, 92, 94) else 95.0
        segments.append(f"M{x:g} 70 L{x+0.5:g} 70 L{x+0.5:g} {bottom:g} L{x:g} {bottom:g} Z")
    return " ".join(segments)


def svg() -> str:
    bars = barcode_path(PAYLOAD)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="120mm" viewBox="0 0 100 120">
  <desc>Original synthetic label for a bounded agent workflow; not customer artwork or print approval.</desc>
  <rect x="0" y="0" width="100" height="120" fill="#ffffff"/>
  <path id="cut_outline" data-type="cut" d="M13 10 L87 10 A3 3 0 0 1 90 13 L90 107 A3 3 0 0 1 87 110 L13 110 A3 3 0 0 1 10 107 L10 13 A3 3 0 0 1 13 10 Z" fill="none" stroke="#d40000" stroke-width="0.25"/>
  <text id="product" x="35" y="27" font-family="Helvetica" font-size="5" fill="#111111">SOAP</text>
  <text id="quantity" x="20" y="44" font-family="Helvetica" font-size="4" fill="#111111">100 g</text>
  <g id="barcode" fill="#000000">
    <path id="barcode_bars" d="{bars}"/>
    <text id="barcode_hri" x="50" y="103" text-anchor="middle" font-family="Helvetica" font-size="4">{PAYLOAD}</text>
  </g>
</svg>
'''


if __name__ == "__main__":
    Path(__file__).with_name("label.svg").write_text(svg(), encoding="utf-8")
