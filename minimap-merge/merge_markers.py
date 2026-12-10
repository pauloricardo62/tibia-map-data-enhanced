"""Merge two minimapmarkers.bin files.

Your markers win: when both files have a marker on the same tile (x, y, z),
the one from MINE is kept and the one from NEW is dropped.

Usage:
  python merge_markers.py MINE.bin NEW.bin OUTPUT.bin
"""

import argparse
import sys
from pathlib import Path

from tibia_markers import parse_markers, write_markers


def merge_marker_lists(mine, new):
    """Return mine + new, keeping the first marker seen for each (x, y, z)."""
    seen = set()
    merged = []
    for marker in list(mine) + list(new):
        key = (marker["x"], marker["y"], marker["z"])
        if key not in seen:
            seen.add(key)
            merged.append(marker)
    return merged


def merge_markers(mine_path, new_path, output_path):
    """Merge two .bin files into output_path and return a stats dict.

    A missing MINE file is treated as "no personal markers".
    """
    mine = parse_markers(mine_path)
    new = parse_markers(new_path)
    merged = merge_marker_lists(mine, new)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_markers(merged, output_path)

    stats = {
        "mine": len(mine),
        "new": len(new),
        "duplicates": len(mine) + len(new) - len(merged),
        "total": len(merged),
    }
    print("yours: {mine} | downloaded: {new} | duplicates (yours kept): {duplicates}".format(**stats))
    print("{} markers written to {}".format(stats["total"], output_path))
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Merge two Tibia minimapmarkers.bin files; your markers win on the same tile.")
    parser.add_argument("mine", type=Path, help="your minimapmarkers.bin (takes priority)")
    parser.add_argument("new", type=Path, help="the downloaded minimapmarkers.bin")
    parser.add_argument("output", type=Path, help="where to write the merged file")
    args = parser.parse_args(argv)

    if not args.new.is_file():
        parser.error("file not found: {}".format(args.new))
    merge_markers(args.mine, args.new, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
