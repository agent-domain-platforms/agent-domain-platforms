# SPDX-License-Identifier: Apache-2.0
"""Write a synthetic vector PDF for the inspect-linework example."""
import argparse
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="new file for the synthetic PDF")
    args = parser.parse_args()
    writer = PdfWriter()
    page = writer.add_blank_page(width=432, height=360)
    stream = DecodedStreamObject()
    stream.set_data(b"10 10 120 90 re S\n"
                    b"10 70 m 130 70 l S 130 70 m 10 70 l S\n"
                    b"70 10 m 70 49 l S 70 50 m 70 100 l S\n")
    page[NameObject("/Contents")] = stream
    with args.pdf.open("xb") as output:
        writer.write(output)


if __name__ == "__main__":
    main()
