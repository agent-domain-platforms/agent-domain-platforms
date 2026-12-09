# SPDX-License-Identifier: Apache-2.0
"""Reproduce the original synthetic input using only the standard library.

This program contains no validation verdicts or corrected typography settings.
It does not read other files or access the network.
"""
from pathlib import Path

PAYLOAD = "2345678901234"
L = ("0001101", "0011001", "0010011", "0111101", "0100011",
     "0110001", "0101111", "0111011", "0110111", "0001011")
G = ("0100111", "0110011", "0011011", "0100001", "0011101",
     "0111001", "0000101", "0010001", "0001001", "0010111")
PARITY = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def barcode_path(payload):
    if len(payload) != 13 or not payload.isascii() or not payload.isdigit():
        raise ValueError("Expected thirteen ASCII digits")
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
        if bit == "1":
            x = 36.25 + i * 0.5
            bottom = 79.5 if i in (0, 2, 46, 48, 92, 94) else 77
            segments.append(f"M{x:g} 55 L{x+0.5:g} 55 L{x+0.5:g} {bottom:g} L{x:g} {bottom:g} Z")
    return " ".join(segments)


def svg():
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="100mm" viewBox="0 0 120 100">
  <desc>Original synthetic label task input; not customer artwork or production approval.</desc>
  <rect x="0" y="0" width="120" height="100" fill="#ffffff"/>
  <path id="cut_outline" data-type="cut" d="M13 8 L107 8 A3 3 0 0 1 110 11 L110 89 A3 3 0 0 1 107 92 L13 92 A3 3 0 0 1 10 89 L10 11 A3 3 0 0 1 13 8 Z" fill="none" stroke="#d40000" stroke-width="0.25"/>
  <text id="product" x="33" y="28" font-family="Helvetica" font-size="5" fill="#111111">HAND SOAP</text>
  <text id="quantity" x="20" y="43" font-family="Helvetica" font-size="4.75" fill="#111111">250 ml</text>
  <g id="barcode" fill="#000000">
    <path id="barcode_bars" d="{barcode_path(PAYLOAD)}"/>
    <text id="barcode_hri" x="60" y="85" text-anchor="middle" font-family="Helvetica" font-size="4.75">{PAYLOAD}</text>
  </g>
</svg>
'''


if __name__ == "__main__":
    Path(__file__).with_name("input-label.svg").write_text(svg(), encoding="utf-8")
