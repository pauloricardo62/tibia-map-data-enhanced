"""Read and write Tibia's minimapmarkers.bin (bin <-> JSON), pure Python.

Port of tibia-maps-script (src/from-minimap.mjs and src/array-to-minimap-marker.mjs).
The file is a sequence of Protocol Buffers wire-format messages:

  0x0A, marker size (varint)
    0x0A, coordinates block size (varint, 10 in the official map)
      0x08, x (varint)  0x10, y (varint)  0x18, z (varint)
    0x10, icon id (varint)
    0x1A, description length (varint), UTF-8 description (max. 100 chars)
    0x20, unknown field (varint, usually 0)

Usage:
  python tibia_markers.py decode <minimapmarkers.bin> <markers.json>
  python tibia_markers.py encode <markers.json> <minimapmarkers.bin>
"""

import json
import sys
from pathlib import Path

ICONS_BY_ID = {
    0x00: "checkmark", 0x01: "?", 0x02: "!", 0x03: "star",
    0x04: "crossmark", 0x05: "cross", 0x06: "mouth", 0x07: "spear",
    0x08: "sword", 0x09: "flag", 0x0A: "lock", 0x0B: "bag",
    0x0C: "skull", 0x0D: "$", 0x0E: "red up", 0x0F: "red down",
    0x10: "red right", 0x11: "red left", 0x12: "up", 0x13: "down",
}
ICONS_BY_NAME = {name: icon_id for icon_id, name in ICONS_BY_ID.items()}
UNKNOWN_ICON_PREFIX = "unknown-"
MAX_DESCRIPTION_LENGTH = 100


def read_varint(data, i):
    """Read a varint from data at offset i; return (value, next_offset)."""
    value = 0
    shift = 0
    while True:
        if i >= len(data):
            raise ValueError("unexpected end of file while reading a varint")
        byte = data[i]
        i += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, i
        shift += 7


def write_varint(value):
    if value < 0:
        raise ValueError("varints must be non-negative")
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def icon_name(icon_id):
    return ICONS_BY_ID.get(icon_id, UNKNOWN_ICON_PREFIX + str(icon_id))


def icon_id_from_name(name):
    if name in ICONS_BY_NAME:
        return ICONS_BY_NAME[name]
    if name.startswith(UNKNOWN_ICON_PREFIX):
        return int(name[len(UNKNOWN_ICON_PREFIX):])
    raise ValueError("unknown marker icon: {!r}".format(name))


def _expect(data, i, expected, what):
    if i >= len(data) or data[i] != expected:
        found = "end of file" if i >= len(data) else "0x{:02X}".format(data[i])
        raise ValueError(
            "found {} at offset {}, expected 0x{:02X} ({})".format(found, i, expected, what)
        )
    return i + 1


def _sort_key(marker):
    # same order as tibia-maps-script's sort-markers.mjs: floor (z), then x, then y
    return (marker["z"], marker["x"], marker["y"])


def decode_markers(data):
    """Decode the bytes of a minimapmarkers.bin into a sorted, de-duplicated list of dicts."""
    markers = []
    i = 0
    while i < len(data):
        i = _expect(data, i, 0x0A, "start of marker")
        marker_size, i = read_varint(data, i)
        end = i + marker_size

        i = _expect(data, i, 0x0A, "start of coordinates block")
        _coord_size, i = read_varint(data, i)
        i = _expect(data, i, 0x08, "start of x")
        x, i = read_varint(data, i)
        i = _expect(data, i, 0x10, "start of y")
        y, i = read_varint(data, i)
        i = _expect(data, i, 0x18, "start of z")
        z, i = read_varint(data, i)

        i = _expect(data, i, 0x10, "start of icon")
        icon_id, i = read_varint(data, i)
        i = _expect(data, i, 0x1A, "start of description")
        desc_len, i = read_varint(data, i)
        description = data[i:i + desc_len].decode("utf-8")
        i += desc_len

        # trailing field (0x20): usually 0, but the client stores a timestamp-like
        # value on some markers; keep it so decode + encode is byte-for-byte faithful
        unknown = 0
        if i < end and data[i] == 0x20:
            unknown, i = read_varint(data, i + 1)
        i = end

        marker = {
            "description": description,
            "icon": icon_name(icon_id),
            "x": x,
            "y": y,
            "z": z,
        }
        if unknown:
            marker["unknown"] = unknown
        markers.append(marker)

    markers.sort(key=_sort_key)

    seen = set()
    unique = []
    for marker in markers:
        key = (marker["x"], marker["y"], marker["z"], marker["icon"],
               marker["description"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(marker)
    return unique


def parse_markers(path):
    """Read a minimapmarkers.bin file. A missing or empty file yields an empty list."""
    path = Path(path)
    if not path.is_file():
        return []
    return decode_markers(path.read_bytes())


def markers_to_bytes(markers):
    result = bytearray()
    for marker in sorted(markers, key=_sort_key):
        description = marker["description"]
        if len(description) > MAX_DESCRIPTION_LENGTH:
            raise ValueError("description longer than {} characters: {!r}".format(
                MAX_DESCRIPTION_LENGTH, description))
        encoded_description = description.encode("utf-8")

        coord = (
            b"\x08" + write_varint(marker["x"])
            + b"\x10" + write_varint(marker["y"])
            + b"\x18" + write_varint(marker["z"])
        )
        body = (
            b"\x0A" + write_varint(len(coord)) + coord
            + b"\x10" + write_varint(icon_id_from_name(marker["icon"]))
            + b"\x1A" + write_varint(len(encoded_description)) + encoded_description
            + b"\x20" + write_varint(marker.get("unknown", 0))
        )
        result += b"\x0A" + write_varint(len(body)) + body
    return bytes(result)


def write_markers(markers, path):
    Path(path).write_bytes(markers_to_bytes(markers))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3 or argv[0] not in ("decode", "encode"):
        print("usage: python tibia_markers.py decode <minimapmarkers.bin> <markers.json>")
        print("       python tibia_markers.py encode <markers.json> <minimapmarkers.bin>")
        return 1

    command, source, target = argv
    if command == "decode":
        markers = parse_markers(source)
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(markers, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    else:
        with open(source, encoding="utf-8") as handle:
            markers = json.load(handle)
        write_markers(markers, target)
    print("{} markers written to {}".format(len(markers), target))
    return 0


if __name__ == "__main__":
    sys.exit(main())
