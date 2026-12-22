"""Traced sign lettering (make_gate_lettering.ps1) laid onto a wall or board built with `facade_kit.Kit`."""

from __future__ import annotations

import json

from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from gate_signage import LETTERING_PATH, _shapes  # noqa: PLC2701

from .facade_kit import RGBA, Kit, along_segment


def draw_text(
    kit: Kit, a: tuple[float, float], b: tuple[float, float], key: str, d_mid: float, z: float,
    height: float, max_width: float, ink: RGBA, proud: float = 0.1,
) -> None:
    """Line `key` centred `d_mid` metres along the face a->b (reading direction), baseline at `z`."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs = [p[0] for loop in loops for p in loop]
    ys = [p[1] for loop in loops for p in loop]
    scale = min(height / (max(ys) - min(ys)), max_width / (max(xs) - min(xs)))
    mid, low = (max(xs) + min(xs)) / 2.0, min(ys)
    for shape in _shapes([[(p[0], p[1]) for p in loop] for loop in loops]):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in loop] for loop in shape]):
            p0, p1, p2 = (points[i] for i in tri)
            if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) < 0.0:
                p1, p2 = p2, p1  # face the reader
            kit.tri([(*along_segment(a, b, d_mid + (p[0] - mid) * scale, proud), z + (p[1] - low) * scale)
                     for p in (p0, p1, p2)], ink)
