#!/usr/bin/env python3
"""contrast.py: WCAG 2.1 contrast ratio between two colors. Compute, never eyeball.

    python tools/contrast.py "#cc0000" "#ffffff"
    python tools/contrast.py 0,0,255 255,255,255        (0-255 sRGB)
    python tools/contrast.py 0.2,0.4,0.6 1,1,1 --unit   (0-1 values, as in xcolor rgb)

Thresholds: 4.5:1 for normal text (1.4.3), 3:1 for large text (18 pt, or 14 pt
bold, and up) and for the parts of a graphic needed to understand it (1.4.11).
"""
import argparse


def parse(s, unit):
    s = s.strip()
    if s.startswith("#"):
        s = s[1:]
        return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))
    parts = [float(x) for x in s.split(",")]
    return tuple(p if unit else p / 255 for p in parts)


def lum(rgb):
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fg"); ap.add_argument("bg"); ap.add_argument("--unit", action="store_true")
    a = ap.parse_args()
    r = ratio(parse(a.fg, a.unit), parse(a.bg, a.unit))
    print(f"contrast {r:.2f}:1")
    print(f"  normal text, needs 4.5:1        {'PASS' if r >= 4.5 else 'FAIL'}")
    print(f"  large text or graphics, 3:1     {'PASS' if r >= 3 else 'FAIL'}")
