#!/usr/bin/env python3
"""Generate a small, OLED-black teal-circuit Android wallpaper using stdlib only."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import sys
import zlib

# The Note 9's portrait panel is 720x1600 (18:9). Drawing coordinates
# remain in the original 620x1386 design space and are scaled on rasterization.
BASE_WIDTH = 620
BASE_HEIGHT = 1386
WIDTH = 720
HEIGHT = 1600
BLACK = (0, 0, 0)


def png_chunk(kind: bytes, data: bytes) -> bytes:
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)


def make_canvas() -> bytearray:
    pixels = bytearray(WIDTH * HEIGHT * 3)
    for y in range(HEIGHT):
        row = y * WIDTH * 3
        source_y = y * BASE_HEIGHT / max(1, HEIGHT - 1)
        for x in range(WIDTH):
            source_x = x * BASE_WIDTH / max(1, WIDTH - 1)
            top_right = math.exp(-(((source_x - 610) / 210) ** 2 + ((source_y - 65) / 300) ** 2) * 1.65)
            bottom_left = math.exp(-(((source_x + 25) / 230) ** 2 + ((source_y - 1360) / 285) ** 2) * 1.55)
            glow = min(1.0, top_right * 0.72 + bottom_left * 0.58)
            grid = (int(source_x) % 62 == 0 or int(source_y) % 62 == 0)
            r = 0
            g = min(15, int(11 * glow + (2 if grid and glow > 0.06 else 0)))
            b = min(22, int(18 * glow + (3 if grid and glow > 0.06 else 0)))
            if int(source_y) % 4 == 0 and glow > 0.1:
                g = max(0, g - 1)
                b = max(0, b - 1)
            offset = row + x * 3
            pixels[offset:offset + 3] = bytes((r, g, b))
    return pixels


def put_pixel(canvas: bytearray, x: int, y: int, color: tuple[int, int, int]) -> None:
    if 0 <= x <= BASE_WIDTH and 0 <= y <= BASE_HEIGHT:
        target_x = min(WIDTH - 1, round(x * (WIDTH - 1) / BASE_WIDTH))
        target_y = min(HEIGHT - 1, round(y * (HEIGHT - 1) / BASE_HEIGHT))
        offset = (target_y * WIDTH + target_x) * 3
        canvas[offset:offset + 3] = bytes(color)


def disk(canvas: bytearray, cx: int, cy: int, radius: int,
         color: tuple[int, int, int]) -> None:
    radius_sq = radius * radius
    for y in range(cy - radius, cy + radius + 1):
        for x in range(cx - radius, cx + radius + 1):
            if (x - cx) ** 2 + (y - cy) ** 2 <= radius_sq:
                put_pixel(canvas, x, y, color)


def line(canvas: bytearray, x0: int, y0: int, x1: int, y1: int,
         color: tuple[int, int, int]) -> None:
    dx = abs(x1 - x0)
    sx = 1 if x0 < x1 else -1
    dy = -abs(y1 - y0)
    sy = 1 if y0 < y1 else -1
    error = dx + dy
    while True:
        put_pixel(canvas, x0, y0, color)
        if x0 == x1 and y0 == y1:
            break
        twice = 2 * error
        if twice >= dy:
            error += dy
            x0 += sx
        if twice <= dx:
            error += dx
            y0 += sy


def decorate(canvas: bytearray) -> None:
    dim = (0, 38, 45)
    mid = (0, 67, 76)
    bright = (0, 137, 148)

    paths = [
        # Upper-right circuit traces.
        [(320, 0), (422, 0), (492, 70), (620, 70)],
        [(385, 0), (452, 67), (548, 67), (620, 139)],
        [(620, 205), (566, 151), (566, 106), (505, 106), (445, 46)],
        [(620, 328), (574, 282), (574, 202), (520, 148)],
        [(620, 470), (589, 439), (589, 350), (546, 307)],
        [(620, 552), (603, 535), (603, 458)],
        [(0, 1115), (72, 1187), (72, 1260), (182, 1260), (255, 1333), (390, 1333)],
        [(0, 1184), (42, 1226), (42, 1305), (165, 1305), (235, 1375)],
        [(0, 1272), (70, 1342), (158, 1342)],
        [(0, 1360), (85, 1360), (110, 1385)],
        [(0, 1040), (0, 1130)],
        [(515, 1386), (470, 1341), (388, 1341)],
    ]
    for index, points in enumerate(paths):
        color = mid if index in (0, 5, 6, 8, 11) else dim
        for start, end in zip(points, points[1:]):
            line(canvas, start[0], start[1], end[0], end[1], color)

    highlights = [
        ((486, 70), (620, 70)),
        ((548, 67), (620, 139)),
        ((72, 1260), (182, 1260)),
        ((165, 1305), (235, 1375)),
        ((255, 1333), (390, 1333)),
    ]
    for start, end in highlights:
        line(canvas, start[0], start[1], end[0], end[1], bright)

    for x, y in ((492, 70), (566, 202), (603, 458), (72, 1260),
                 (182, 1260), (255, 1333), (390, 1333), (158, 1342)):
        disk(canvas, x, y, 3, bright)
        disk(canvas, x, y, 7, mid)

    # Small hardware-style indicator blocks near the outer edges.
    for x, y in ((582, 92), (600, 114), (578, 360), (594, 386),
                 (18, 1230), (18, 1252), (74, 1320), (95, 1340)):
        for dy in range(5):
            for dx in range(5):
                put_pixel(canvas, x + dx, y + dy, mid)


def encode_png(canvas: bytearray) -> bytes:
    row_bytes = WIDTH * 3
    raw = bytearray()
    for y in range(HEIGHT):
        raw.append(0)  # PNG filter: None
        start = y * row_bytes
        raw.extend(canvas[start:start + row_bytes])
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + png_chunk(b"IEND", b"")
    )


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} OUTPUT.png", file=sys.stderr)
        return 2
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas = make_canvas()
    decorate(canvas)
    output.write_bytes(encode_png(canvas))
    print(f"Generated {WIDTH}x{HEIGHT} OLED wallpaper: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
