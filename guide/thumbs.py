"""Placeholder program thumbnails.

The contract references thumbnails by URL (`/thumbs/<program-id>.png`). In
production these come from a CDN; here they are generated on the fly as small
PNG cards with a color derived from the program id, so the app needs no assets
and no network.
"""

import hashlib
import struct
import zlib

WIDTH, HEIGHT = 320, 180
_cache = {}


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def _color(seed):
    h = hashlib.md5(seed.encode()).digest()
    # Keep colors in a dark, saturated TV-friendly range.
    return tuple(70 + b % 150 for b in h[:3])


def thumbnail_png(program_id):
    """Return PNG bytes: a diagonal gradient card unique to the program id."""
    if program_id in _cache:
        return _cache[program_id]
    r, g, b = _color(program_id)
    rows = []
    for y in range(HEIGHT):
        row = bytearray([0])  # filter type: none
        for x in range(WIDTH):
            shade = 1 - 0.55 * ((x / WIDTH) * 0.6 + (y / HEIGHT) * 0.4)
            row += bytes((int(r * shade), int(g * shade), int(b * shade)))
        rows.append(bytes(row))
    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + _chunk(b"IEND", b"")
    _cache[program_id] = png
    return png
