#!/usr/bin/env python3
"""PWA用アイコンを作る（標準ライブラリのみ）。

コバルト（#1f4fd8）の背景に、白い数字の窓を4つ並べた絵。窓の数字は紺（#121833）。
maskable でも欠けないよう、絵は中央80%に収める。4倍で描いてから縮小してなめらかにする。

使い方: python scripts/make_icons.py   → icons/icon-192.png, icon-512.png, apple-touch-icon.png(180)
"""
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "icons"
BG = (0x1F, 0x4F, 0xD8)
WIN = (0xFF, 0xFF, 0xFF)
INK = (0x12, 0x18, 0x33)
YEL = (0xFF, 0xD2, 0x3F)
DIGITS = "0582"  # 先頭0の4桁（このアプリでは0も大事な1桁）

# 5x7 のドット数字
FONT = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
}


def render(size: int, ss: int = 4) -> list[list[tuple]]:
    S = size * ss
    px = [[BG] * S for _ in range(S)]

    def rrect(x0, y0, x1, y1, rad, col):
        for y in range(int(y0), int(y1)):
            for x in range(int(x0), int(x1)):
                dx = max(x0 + rad - x - 0.5, 0, x + 0.5 - (x1 - rad))
                dy = max(y0 + rad - y - 0.5, 0, y + 0.5 - (y1 - rad))
                if dx * dx + dy * dy <= rad * rad:
                    px[y][x] = col

    # 4つの窓（中央80%の安全領域内）
    safe0, safe1 = S * 0.14, S * 0.86
    gap = S * 0.03
    w = (safe1 - safe0 - gap * 3) / 4
    h = w * 1.45
    y0 = (S - h) / 2
    for i, ch in enumerate(DIGITS):
        x0 = safe0 + i * (w + gap)
        rrect(x0, y0, x0 + w, y0 + h, w * 0.2, WIN)
        # 数字
        cw = w * 0.62
        cell = cw / 5
        gx0 = x0 + (w - cw) / 2
        gy0 = y0 + (h - cell * 7) / 2
        for r, row in enumerate(FONT[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    rrect(gx0 + c * cell - cell * 0.04, gy0 + r * cell - cell * 0.04, gx0 + (c + 1) * cell + cell * 0.04, gy0 + (r + 1) * cell + cell * 0.04, cell * 0.08, INK)
    # 下の黄色いバー（固定・強調の色）
    rrect(S * 0.30, y0 + h + S * 0.06, S * 0.70, y0 + h + S * 0.06 + S * 0.035, S * 0.0175, YEL)

    # 縮小（平均）
    out = []
    for y in range(size):
        row = []
        for x in range(size):
            acc = [0, 0, 0]
            for yy in range(y * ss, y * ss + ss):
                for xx in range(x * ss, x * ss + ss):
                    p = px[yy][xx]
                    acc[0] += p[0]; acc[1] += p[1]; acc[2] += p[2]
            n = ss * ss
            row.append((acc[0] // n, acc[1] // n, acc[2] // n))
        out.append(row)
    return out


def png(pixels: list[list[tuple]]) -> bytes:
    h, w = len(pixels), len(pixels[0])
    raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in pixels)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main():
    OUT.mkdir(exist_ok=True)
    for name, size in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
        (OUT / name).write_bytes(png(render(size)))
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
