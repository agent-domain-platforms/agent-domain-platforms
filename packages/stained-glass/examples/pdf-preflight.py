# SPDX-License-Identifier: Apache-2.0
"""Generate and inspect a synthetic straight-vector PDF in a fresh directory."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new directory for the synthetic PDF")
    directory = parser.parse_args().directory
    directory.mkdir()
    source = directory / "synthetic-panel.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=360, height=288)
    stream = DecodedStreamObject()
    stream.set_data(b"q 1 0 0 1 14 18 cm 0 0 144 144 re S 144 0 144 144 re S Q\n")
    page[NameObject("/Contents")] = stream
    writer.write(source)
    command = [
        sys.executable, "-m", "adp_stained_glass.cli", "inspect-pdf",
        "--pdf", str(source), "--page", "1", "--region-mm", "0", "0", "110", "70",
        "--outline", "closed-1", "--reference-mm", "51", "50.8",
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True)
    result = json.loads(completed.stdout)["result"]
    assert len(result["closed_outlines"]) == 2
    assert result["open_paths"] == []
    assert result["target"]["fit"] == "requires_piece_and_material_mapping"
    measured = result["reference"]["measured_mm"]
    delta = result["reference"]["reference_minus_measured_mm"]
    assert all(abs(n - 50.8) < 1e-10 for n in measured)
    assert abs(delta[0] - 0.2) < 1e-10 and abs(delta[1]) < 1e-10
    print(completed.stdout, end="")


if __name__ == "__main__":
    main()
