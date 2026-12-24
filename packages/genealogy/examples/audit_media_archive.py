"""Compare one GEDCOM 7 tree's source media against a separate local archive."""

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from adp_genealogy.paths import check, file_path, inventory, overlap


def compare(cli, ged, media_root, archive_root):
    ged = check(ged)
    source = check(media_root, directory=True)
    archive = check(archive_root, directory=True)
    if overlap(archive, source) or overlap(archive, ged):
        raise ValueError("Archive must be separate from the source media and GEDCOM")

    result = subprocess.run(
        [*cli, "baseline", "--ged", str(ged), "--media-root", str(source)],
        capture_output=True, check=False,
    )
    response = json.loads(result.stdout)
    if result.returncode or response.get("ok") is not True:
        raise ValueError(response.get("error", "The baseline command failed"))
    baseline = response["baseline"]

    files, excluded = inventory(archive)
    by_digest, by_name = defaultdict(list), defaultdict(list)
    for path, digest in files.items():
        by_digest[digest].append(path)
        by_name[Path(path).name].append(path)
    source_paths = {slot: file_path(entry["payload"])[1]
                    for slot, entry in baseline["references"].items()}
    source_slots = defaultdict(list)
    for slot, path in source_paths.items():
        if path is not None:
            source_slots[path].append(slot)

    rows = []
    for slot, entry in baseline["references"].items():
        source_path = source_paths[slot]
        expected = entry["sha256"]
        copies = sorted(by_digest.get(expected, []))
        conflicts = []
        if expected is None:
            status = "no_source_digest"
        else:
            if source_path is not None:
                conflicts = sorted(path for path in by_name[Path(source_path).name]
                                   if files[path] != expected)
            status = {0: "not_found_in_scanned_files", 1: "one_copy"}.get(len(copies), "multiple_copies")
        rows.append({
            "slot": slot, "source_payload": entry["payload"], "source_path": source_path,
            "source_sha256": expected, "attachments": entry["attachments"],
            "slots_sharing_source_path": source_slots.get(source_path, []),
            "status": status, "archive_copies": copies,
            "same_filename_different_digest": conflicts,
        })

    if not any(row["source_sha256"] for row in rows):
        status = "inconclusive"
    elif excluded or any(row["status"] != "one_copy" or row["same_filename_different_digest"]
                         for row in rows):
        status = "findings"
    else:
        status = "complete"
    return {
        "ok": True, "status": status, "baseline": baseline["id"], "slots": rows,
        "counts": dict(Counter(row["status"] for row in rows)),
        "archive_file_count": len(files), "archive_excluded_entries": excluded,
    }


def make_fixture(folder):
    from make_demo import png

    folder.mkdir()
    (folder / "source/media").mkdir(parents=True)
    (folder / "archive/copies").mkdir(parents=True)
    (folder / "archive/other").mkdir()
    (folder / "tree.ged").write_bytes(b"""0 HEAD
1 GEDC
2 VERS 7.0
0 @I1@ INDI
1 OBJE @A@
1 OBJE @B@
1 OBJE @C@
0 @I2@ INDI
1 EVEN
2 OBJE @A@
1 OBJE @D@
0 @A@ OBJE
1 FILE media/shared.png
2 FORM image/png
0 @B@ OBJE
1 FILE media/single.png
2 FORM image/png
0 @C@ OBJE
1 FILE media/absent.png
2 FORM image/png
0 @D@ OBJE
1 FILE media/unavailable.png
2 FORM image/png
0 TRLR
""")
    shared, single, absent, wrong = [png(color) for color in [
        (20, 90, 230), (230, 40, 20), (12, 130, 50), (99, 12, 88),
    ]]
    for path, data in {
        "source/media/shared.png": shared,
        "source/media/single.png": single,
        "source/media/absent.png": absent,
        "archive/copies/shared-one.png": shared,
        "archive/other/shared-two.png": shared,
        "archive/copies/single-copy.png": single,
        "archive/other/shared.png": wrong,
        "archive/other/unavailable.png": wrong,
    }.items():
        (folder / path).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("folder", type=Path)
    audit = commands.add_parser("compare")
    audit.add_argument("--ged", type=Path, required=True)
    audit.add_argument("--media-root", type=Path, required=True)
    audit.add_argument("--archive-root", type=Path, required=True)
    audit.add_argument("--cli", default="adp-genealogy")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            make_fixture(args.folder)
            return 0
        report = compare([args.cli], args.ged, args.media_root, args.archive_root)
    except (OSError, ValueError, KeyError) as error:
        print(json.dumps({"ok": False, "status": "error", "error": str(error)}, ensure_ascii=True))
        return 2
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
