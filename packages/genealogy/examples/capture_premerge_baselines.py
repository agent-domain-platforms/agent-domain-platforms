"""Generate and capture two independent synthetic GEDCOM 7 media baselines."""

import argparse
import json
import subprocess
from pathlib import Path

from make_demo import png


def make_sources(folder):
    folder.mkdir()
    sources = []
    for label, context, color in (
        ("source-1", "1 OBJE @M@\n", (15, 100, 230)),
        ("source-2", "1 EVEN\n2 OBJE @M@\n", (230, 90, 15)),
    ):
        root = folder / label
        (root / "media").mkdir(parents=True)
        ged = root / "tree.ged"
        ged.write_bytes((
            "0 HEAD\n1 GEDC\n2 VERS 7.0\n0 @I1@ INDI\n" + context
            + "0 @M@ OBJE\n1 FILE media/photo.png\n2 FORM image/png\n0 TRLR\n"
        ).encode("utf-8"))
        (root / "media/photo.png").write_bytes(png(color))
        sources.append((label, ged, root))
    return sources


def capture_baselines(cli, sources):
    """Keep results namespaced. Return earlier captures and stop at a failed input."""
    report = {"scope": "independent_media_baselines", "status": "complete", "sources": []}
    for label, ged, media_root in sources:
        row = {"source": label, "status": "not_attempted"}
        report["sources"].append(row)
        if report["status"] == "incomplete":
            continue
        argv = [*cli, "baseline", "--ged", str(ged), "--media-root", str(media_root)]
        try:
            result = subprocess.run(argv, capture_output=True, check=False)
            if result.returncode:
                row.update(status="failed", reason="baseline_command_failed", exit_code=result.returncode)
            else:
                data = json.loads(result.stdout)
                baseline = data.get("baseline") if isinstance(data, dict) else None
                if (isinstance(baseline, dict) and data.get("ok") is True
                        and isinstance(baseline.get("id"), str)
                        and isinstance(baseline.get("references"), dict)):
                    row.update(status="captured", baseline=baseline)
                else:
                    row.update(status="failed", reason="invalid_baseline_response")
        except OSError:
            row.update(status="failed", reason="baseline_command_unavailable")
        except ValueError:
            row.update(status="failed", reason="invalid_baseline_response")
        if row["status"] == "failed":
            report["status"] = "incomplete"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the synthetic inputs")
    parser.add_argument("--cli", default="adp-genealogy", help="Path to the installed executable")
    args = parser.parse_args()
    try:
        result = capture_baselines([args.cli], make_sources(args.output))
    except OSError:
        result = {"scope": "independent_media_baselines", "status": "incomplete",
                  "reason": "fixture_creation_failed", "sources": []}
    print(json.dumps(result, ensure_ascii=True))
    raise SystemExit(0 if result["status"] == "complete" else 1)
