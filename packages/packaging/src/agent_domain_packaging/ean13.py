# SPDX-License-Identifier: Apache-2.0
"""Original EAN-13 encoding shared by generated artwork and raster measurement."""

import re

L = ("0001101", "0011001", "0010011", "0111101", "0100011",
     "0110001", "0101111", "0111011", "0110111", "0001011")
G = ("0100111", "0110011", "0011011", "0100001", "0011101",
     "0111001", "0000101", "0010001", "0001001", "0010111")
PARITY = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def modules(payload):
    requirement = "Only a 13-digit EAN-13 payload is supported."
    if not isinstance(payload, str):
        raise ValueError(f"{requirement} Set barcode.expected to a quoted JSON string to preserve leading zeroes.")
    if re.fullmatch(r"[0-9]{12}", payload):
        raise ValueError(f"{requirement} barcode.expected has 12 digits. Confirm the symbology and exact value "
                         "in the work order before retrying. The checker does not pad the value.")
    if not re.fullmatch(r"[0-9]{13}", payload):
        raise ValueError(f"{requirement} barcode.expected must contain 13 ASCII digits.")
    checksum = (-sum(int(char) * (1 if i % 2 == 0 else 3)
                     for i, char in enumerate(payload[:12]))) % 10
    if checksum != int(payload[-1]):
        raise ValueError("EAN-13 payload has an invalid check digit")
    left = "".join((L if kind == "L" else G)[int(char)]
                   for kind, char in zip(PARITY[int(payload[0])], payload[1:7]))
    right = "".join("".join("1" if bit == "0" else "0" for bit in L[int(char)])
                    for char in payload[7:])
    return "101" + left + "01010" + right + "101"


def path_data(payload, box):
    x0, top, x1, body_bottom = box
    module = (x1 - x0) / 95
    guard_bottom = body_bottom + 5 * module
    segments = []
    for index, bit in enumerate(modules(payload)):
        if bit == "1":
            left = x0 + index * module
            right = x0 + (index + 1) * module
            bottom = guard_bottom if index in (0, 2, 46, 48, 92, 94) else body_bottom
            segments.append(f"M{left:.12g} {top:.12g} L{right:.12g} {top:.12g} "
                            f"L{right:.12g} {bottom:.12g} L{left:.12g} {bottom:.12g} Z")
    return " ".join(segments)
