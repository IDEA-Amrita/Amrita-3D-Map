"""Traces the AB-3 porch signs and the sports ground banner into `data/ab3_lettering.json` (same outline format as `gate_lettering.json`).

Dev tool, run only when the wording changes: `pip install fonttools`, then
`python pipeline/make_ab3_lettering.py <bold sans .ttf/.otf> <serif .ttf/.otf>`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

EM = 100.0
CURVE_STEPS = 2  # the signs are read from across the road, so keep the letters light
LINES = {
    "amrita": ("AMRITA", 1, 0.05),
    "cse": ("COMPUTER SCIENCE AND ENGINEERING", 0, 0.03),
    "computing": ("SCHOOL OF COMPUTING", 0, 0.03),
    "international": ("INTERNATIONAL", 0, 0.03),
    "law": ("SCHOOL OF LAW", 0, 0.03),
    "board": ("ACADEMIC BLOCK - III", 0, 0.04),
    "ground1": ("See life as a game,", 0, 0.0),  # sports ground pavilion
    "ground2": ("where every rise and", 0, 0.0),
    "ground3": ("fall brings joy", 0, 0.0),
}


class _Outline(BasePen):
    def __init__(self, glyphs, dx: float, k: float) -> None:
        super().__init__(glyphs)
        self.loops, self.dx, self.k = [], dx, k

    def _put(self, p) -> None:
        self.loops[-1].append([round(p[0] * self.k + self.dx, 1), round(p[1] * self.k, 1)])

    def _moveTo(self, p) -> None:
        self.loops.append([])
        self._put(p)

    def _lineTo(self, p) -> None:
        self._put(p)

    def _curveToOne(self, a, b, c) -> None:
        s = self._getCurrentPoint()
        for i in range(1, CURVE_STEPS + 1):
            t = i / CURVE_STEPS
            self._put([(1 - t) ** 3 * s[n] + 3 * (1 - t) ** 2 * t * a[n] + 3 * (1 - t) * t * t * b[n] + t ** 3 * c[n]
                       for n in (0, 1)])


def main() -> None:
    fonts = [TTFont(p) for p in sys.argv[1:3]]
    out = {}
    for key, (text, which, tracking) in LINES.items():
        font = fonts[which]
        glyphs, cmap, k = font.getGlyphSet(), font.getBestCmap(), EM / font["head"].unitsPerEm
        x, loops = 0.0, []
        for ch in text:
            glyph = glyphs[cmap[ord(ch)]]
            pen = _Outline(glyphs, x, k)
            glyph.draw(pen)
            loops += [loop[:-1] if loop[0] == loop[-1] else loop for loop in pen.loops if len(loop) > 2]
            x += glyph.width * k + tracking * EM
        out[key] = loops
    path = Path(__file__).resolve().parent / "data" / "ab3_lettering.json"
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(path, {k: sum(len(loop) for loop in v) for k, v in out.items()})


if __name__ == "__main__":
    main()
