"""Raised block capitals for signs, drawn from a 5 x 7 pixel font."""

from __future__ import annotations

from typing import Any

from .facade_kit import Kit

# The letters the signs need, one string per pixel row
_FONT: dict[str, tuple[str, ...]] = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "N": ("10001", "11001", "10101", "10101", "10011", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
}


def block_text(
    kit: Kit, a: Any, b: Any, text: str, d0: float, d1: float, z0: float, z1: float, rgba: Any, proud: float = 0.17,
    max_pixel: float = 0.055,
) -> None:
    """Lettering centred between d0..d1 on the wall a->b. Runs of lit pixels are merged into one quad each."""
    cols = 6 * len(text) - 1
    px_w, px_h = min((d1 - d0) / cols, max_pixel), (z1 - z0) / 7.0
    left, top = (d0 + d1) / 2.0 - px_w * cols / 2.0, z1
    for ci, glyph in enumerate(_FONT.get(ch, ()) for ch in text):
        for ri, row in enumerate(glyph):
            x = 0
            while x < 5:
                if row[x] != "1":
                    x += 1
                    continue
                start = x
                while x < 5 and row[x] == "1":
                    x += 1
                kit.strip(a, b, left + (ci * 6 + start) * px_w, left + (ci * 6 + x) * px_w,
                          top - (ri + 1) * px_h, top - ri * px_h, rgba, proud=proud)
