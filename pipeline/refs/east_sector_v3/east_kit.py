"""Modelling kit for the east-sector rebuild (v2): colour handling, procedural textures, Part/Ground builders.

Frames: local Z-up (E, N, U) while modelling -> glTF Y-up (x=E, y=U, z=-N) at export.
Colour: every colour below is an sRGB hex; glTF baseColorFactor is LINEAR, so mat() converts.
"""
from __future__ import annotations

import math
import random

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter
from shapely.affinity import rotate as s_rotate
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
from trimesh.visual.material import PBRMaterial

M_TO_GLTF = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)

# ---------------------------------------------------------------- palette (sampled from the supplied photos / satellite)
HEX = {
    "cream": "#F1EDD8", "peach": "#E6A383", "chajja": "#E39A72", "plinth": "#C98466", "cornice": "#E6A383",
    "roof_concrete": "#D8D5CC", "roof_light": "#DEDACF", "solar": "#2B3A52", "red_roof": "#A65846", "mess_roof": "#A65846",
    "annex_roof": "#9A7461", "teal_roof": "#5FA9A0", "post": "#6F6B64", "alu": "#8E959B", "glass_dark": "#3C4752",
    "blue_fin": "#5B86C0", "wall_stone": "#8C7F70", "kerb": "#A39E94", "water": "#2C4436", "rim": "#B7B1A5",
    "steel": "#7B6F66", "rust": "#8A5A44", "tarp": "#3F7FC4", "bark": "#6B4E37", "leaf_a": "#4C7A3A", "leaf_b": "#5E8C44",
    "palm_leaf": "#3F7A35", "lamp": "#3A3D42", "leaf_red": "#B5452E", "leaf_c": "#3E6B35", "leaf_d": "#6E8F3F", "bike": "#2E3A4A", "sign_blue": "#2F5DA8",
}


def srgb_to_linear_u8(hexcol: str) -> list[int]:
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(int(round((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * 255)))
    return out + [255]


# ---------------------------------------------------------------- procedural textures (small, tileable, sRGB PNG)
def _noise(w, h, amp, seed):
    rnd = np.random.RandomState(seed)
    return (rnd.randn(h, w) * amp).astype(np.float32)


def _tex_from_array(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def tex_jali() -> Image.Image:
    im = Image.new("RGB", (256, 256), "#B5604A"); d = ImageDraw.Draw(im)
    for r in range(16):
        for c in range(16):
            ox = 8 if r % 2 else 0
            cx, cy = c * 16 + 8 + ox, r * 16 + 8
            d.ellipse([cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5], fill="#3A2018")
    a = np.array(im).astype(np.float32) + _noise(256, 256, 4, 1)[..., None]
    return _tex_from_array(a).filter(ImageFilter.GaussianBlur(0.4))


def tex_window_grille() -> Image.Image:
    """Classic Amrita hostel window: dark aluminium frame, blue-grey glass, vertical grille bars."""
    im = Image.new("RGB", (128, 192), "#454345"); d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 119, 183], fill="#5C6B7C")
    for y in range(8, 184):
        t = (y - 8) / 176
        d.line([(8, y), (119, y)], fill=(int(96 - 30 * t), int(112 - 30 * t), int(132 - 30 * t)))
    d.polygon([(20, 8), (50, 8), (14, 80), (14, 40)], fill="#7F90A3")
    for x in range(14, 120, 12):
        d.line([(x, 8), (x, 183)], fill="#D5D6D2", width=2)
    d.line([(64, 8), (64, 183)], fill="#3A393B", width=5)
    d.rectangle([0, 0, 127, 191], outline="#2E2D2F", width=6)
    return im


def tex_window_slide() -> Image.Image:
    """Modern sliding-glass bay (photo A): 3 panes, aluminium frame, reflective blue-grey glass, cream sill."""
    im = Image.new("RGB", (384, 192), "#D9D6C4"); d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 377, 160], fill="#C9CDD0")
    for p in range(3):
        x0 = 10 + p * 123
        for y in range(10, 157):
            t = (y - 10) / 147
            d.line([(x0, y), (x0 + 118, y)], fill=(int(150 - 55 * t + 6 * p), int(168 - 55 * t), int(190 - 50 * t)))
        d.polygon([(x0 + 14, 10), (x0 + 52, 10), (x0 + 8, 90), (x0 + 8, 50)], fill="#B2C2D2")
    d.rectangle([0, 160, 383, 191], fill="#EFEBD6")
    d.line([(0, 160), (383, 160)], fill="#B9B5A2", width=2)
    d.rectangle([0, 0, 383, 191], outline="#AEB2B5", width=3)
    return im


def tex_railing() -> Image.Image:
    im = Image.new("RGB", (128, 128), "#CFC9B2"); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 127, 127], fill="#D6D0BA")
    d.rectangle([6, 20, 121, 24], fill="#F2F2EF"); d.rectangle([6, 100, 121, 104], fill="#F2F2EF")
    for x in range(10, 122, 9):
        d.rectangle([x, 20, x + 2, 104], fill="#F2F2EF")
    return im


def tex_paver(striped=False) -> Image.Image:
    im = Image.new("RGB", (256, 256), "#B3ADA5"); d = ImageDraw.Draw(im)
    rnd = random.Random(3)
    for r in range(8):
        for c in range(8):
            ox = 16 if r % 2 else 0
            x0, y0 = c * 32 + ox - 16, r * 32
            tone = rnd.randint(-10, 10)
            col = (179 + tone, 173 + tone, 165 + tone)
            d.rectangle([x0 + 1, y0 + 1, x0 + 30, y0 + 30], fill=col)
    a = np.array(im).astype(np.float32) + _noise(256, 256, 3, 2)[..., None]
    im = _tex_from_array(a)
    if striped:
        d = ImageDraw.Draw(im)
        for k in range(-256, 512, 128):
            d.polygon([(k, 0), (k + 40, 0), (k + 296, 256), (k + 256, 256)], fill="#B8756B")
        im = im.filter(ImageFilter.GaussianBlur(0.3))
    return im


def tex_roof_tile() -> Image.Image:
    a = np.zeros((256, 256, 3), np.float32); a[:] = (166, 88, 70)
    for y in range(0, 256, 16):
        a[y:y + 2] *= 0.82
    a += _noise(256, 256, 7, 4)[..., None]
    a[:, ::32] *= 0.9
    return _tex_from_array(a)


def tex_concrete() -> Image.Image:
    a = np.zeros((256, 256, 3), np.float32); a[:] = (216, 213, 204)
    a += _noise(256, 256, 5, 5)[..., None]
    a[:, :2] *= 0.88; a[:2, :] *= 0.88
    return _tex_from_array(a)


def tex_noise(rgb, amp, seed, blotch=0.0):
    a = np.zeros((256, 256, 3), np.float32); a[:] = rgb
    a += _noise(256, 256, amp, seed)[..., None]
    if blotch:
        b = np.array(Image.fromarray(np.clip(_noise(32, 32, 40, seed + 9) + 128, 0, 255).astype(np.uint8)).resize((256, 256), Image.BICUBIC)).astype(np.float32) - 128
        a += (b * blotch)[..., None]
    return _tex_from_array(a)


def tex_laterite() -> Image.Image:
    """Warm red-ochre Tamil Nadu laterite (#9E6B4B) with olive scrub patches and faint tyre tracks."""
    rnd = random.Random(31)
    a = np.zeros((256, 256, 3), np.float32); a[:] = (158, 107, 75)
    a += _noise(256, 256, 6, 31)[..., None]
    b = np.array(Image.fromarray(np.clip(_noise(24, 24, 40, 33) + 128, 0, 255).astype(np.uint8)).resize((256, 256), Image.BICUBIC)).astype(np.float32) - 128
    a += (b * 0.35)[..., None]
    im = _tex_from_array(a); d = ImageDraw.Draw(im)
    for _ in range(10):
        x, y, r = rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(4, 9)
        for dx in (-256, 0, 256):
            for dy in (-256, 0, 256):
                d.ellipse([x + dx - r, y + dy - r * .7, x + dx + r, y + dy + r * .7], fill=(118 + rnd.randint(-8, 8), 110, 66))
    for x0 in (60, 76, 190, 204):
        d.line([(x0, 0), (x0 + 6, 255)], fill=(138, 92, 64), width=2)
    return im.filter(ImageFilter.GaussianBlur(1.1))


def tex_scrub() -> Image.Image:
    rnd = random.Random(41)
    im = tex_noise((150, 112, 76), 7, 41, 0.4); d = ImageDraw.Draw(im)
    for _ in range(90):
        x, y, r = rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(3, 9)
        for dx in (-256, 0, 256):
            for dy in (-256, 0, 256):
                d.ellipse([x + dx - r, y + dy - r, x + dx + r, y + dy + r], fill=(104 + rnd.randint(-10, 10), 114 + rnd.randint(-8, 8), 62))
    return im.filter(ImageFilter.GaussianBlur(0.9))


def tex_parapet_grille() -> Image.Image:
    im = Image.new("RGB", (256, 96), "#7A7264"); d = ImageDraw.Draw(im)
    for k in range(-96, 300, 32):
        d.line([(k, 0), (k + 96, 96)], fill="#F1EDD8", width=4); d.line([(k + 96, 0), (k, 96)], fill="#F1EDD8", width=4)
    d.rectangle([0, 0, 255, 95], outline="#F1EDD8", width=5)
    return im


def tex_sign(text="YAGNAVALKYA BHAVANAM") -> Image.Image:
    from PIL import ImageFont
    im = Image.new("RGB", (512, 128), "#2F5DA8"); d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 507, 123], outline="#F2F2EF", width=4)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
    except Exception:
        f = ImageFont.load_default()
    w = d.textlength(text, font=f)
    d.text(((512 - w) / 2, 38), text, font=f, fill="#F2F2EF")
    return im


# name -> (texture factory, metres per tile)
TEXTURES = {
    "jali": (tex_jali, 0.4), "paver": (tex_paver, 2.0), "paver_striped": (lambda: tex_paver(True), 4.0),
    "roof_tile": (tex_roof_tile, 2.0), "roof_conc": (tex_concrete, 3.0),
    "lawn": (lambda: tex_noise((86, 128, 60), 9, 6, 0.35), 4.0), "soil": (tex_laterite, 12.0), "scrub": (tex_scrub, 10.0),
    "asphalt": (lambda: tex_noise((74, 77, 82), 5, 8, 0.1), 4.0), "soil_path": (lambda: tex_noise((196, 160, 124), 6, 9, 0.2), 4.0),
    "concrete_raw": (lambda: tex_noise((168, 164, 156), 7, 10, 0.25), 3.0),
}
# materials that use a hand-UV'd quad texture (window bays etc.) rather than box projection
QUAD_TEXTURES = {"win_grille": tex_window_grille, "win_slide": tex_window_slide, "railing": tex_railing, "parapet_grille": tex_parapet_grille, "sign_yagna": tex_sign}
SPEC = {  # name -> (roughness, metallic)
    "glass_dark": (0.2, 0.2), "alu": (0.45, 0.6), "solar": (0.35, 0.3), "blue_fin": (0.6, 0.0), "water": (0.08, 0.0),
    "win_grille": (0.35, 0.2), "win_slide": (0.18, 0.25), "lamp": (0.5, 0.4), "steel": (0.6, 0.5),
}
MATS: dict[str, PBRMaterial] = {}
_TEXCACHE: dict[str, Image.Image] = {}


def mat(name: str) -> PBRMaterial:
    if name in MATS:
        return MATS[name]
    rough, metal = SPEC.get(name, (0.9, 0.0))
    if name in TEXTURES or name in QUAD_TEXTURES:
        fac = TEXTURES[name][0] if name in TEXTURES else QUAD_TEXTURES[name]
        img = _TEXCACHE.setdefault(name, fac())
        m = PBRMaterial(name=name, baseColorTexture=img, baseColorFactor=[255, 255, 255, 255], roughnessFactor=rough, metallicFactor=metal)
    else:
        m = PBRMaterial(name=name, baseColorFactor=srgb_to_linear_u8(HEX[name]), roughnessFactor=rough, metallicFactor=metal)
    m.alphaMode = "OPAQUE"
    MATS[name] = m
    return m


# ---------------------------------------------------------------- geometry helpers
def box_uv(mesh: trimesh.Trimesh, tile_m: float) -> np.ndarray:
    """Box-projection UVs from face normals (mesh must be unmerged). Returns per-vertex uv (len == len(vertices))."""
    f = mesh.faces; v = mesh.vertices; n = mesh.face_normals
    uv = np.zeros((len(v), 2))
    ax = np.argmax(np.abs(n), axis=1)
    for i in range(3):
        sel = ax == i
        idx = f[sel].reshape(-1)
        if i == 2:
            uv[idx] = v[idx][:, [0, 1]]
        elif i == 0:
            uv[idx] = v[idx][:, [1, 2]]
        else:
            uv[idx] = v[idx][:, [0, 2]]
    return uv / tile_m


class Part:
    """One glTF node worth of geometry, collected per material (Z-up local frame)."""

    def __init__(self, node_name: str, **meta):
        self.node_name, self.meta = node_name, meta
        self.by_mat: dict[str, list[trimesh.Trimesh]] = {}
        self.quads: dict[str, tuple[list, list, list]] = {}
        self.footprints: list[Polygon] = []

    # -- primitives
    def add(self, mesh, m):
        self.by_mat.setdefault(m, []).append(mesh)

    def quad(self, pts3, m, uv=None):
        v, f, t = self.quads.setdefault(m, ([], [], []))
        i = len(v); v.extend(pts3); f.extend([[i, i + 1, i + 2], [i, i + 2, i + 3]])
        t.extend(uv if uv is not None else [(0, 0), (1, 0), (1, 1), (0, 1)])

    def flat(self, poly: Polygon, z: float, m: str):
        """Upward-facing planar polygon (triangulated), no thickness."""
        for g in (poly.geoms if hasattr(poly, "geoms") else [poly]):
            if g.is_empty or g.area < 1e-4:
                continue
            mesh = trimesh.creation.extrude_polygon(g, 0.001, engine="earcut")
            top = mesh.vertices[:, 2] > 0.0005
            keep = np.all(top[mesh.faces], axis=1)
            sub = trimesh.Trimesh(mesh.vertices[:, :], mesh.faces[keep], process=False)
            sub.vertices[:, 2] = z
            self.add(sub, m)

    def slab(self, poly, z0, z1, m):
        if poly is None or poly.is_empty or z1 <= z0:
            return
        for g in (poly.geoms if hasattr(poly, "geoms") else [poly]):
            if g.is_empty or g.geom_type != "Polygon" or g.area < 1e-4:
                continue
            mesh = trimesh.creation.extrude_polygon(g, z1 - z0, engine="earcut")
            mesh.apply_translation([0, 0, z0])
            self.add(mesh, m)

    def box(self, cx, cy, sx, sy, z0, z1, m, rot=0.0):
        self.slab(s_rotate(sbox(cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2), rot, origin=(cx, cy)), z0, z1, m)

    def cyl(self, cx, cy, r, z0, z1, m, sides=8):
        mesh = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sides)
        mesh.apply_translation([cx, cy, (z0 + z1) / 2]); self.add(mesh, m)

    def ring(self, poly, thick, z0, z1, m):
        inner = poly.buffer(-thick)
        self.slab(poly.difference(inner) if not inner.is_empty else poly, z0, z1, m)

    def _prism_mesh(self, verts, faces):
        return trimesh.Trimesh(np.array(verts, float), np.array(faces), process=False)

    def gable(self, cx, cy, w, ln, z_eave, z_ridge, m, rot=0.0, overhang=0.45, fascia=None):
        """Gable roof, ridge along local +Y. Built from explicit faces (outward winding, closed with soffit)."""
        hw, hl = w / 2 + overhang, ln / 2 + overhang
        ze = z_eave
        V = [(-hw, -hl, ze), (hw, -hl, ze), (hw, hl, ze), (-hw, hl, ze), (0, -hl, z_ridge), (0, hl, z_ridge)]
        F = [(0, 1, 4), (2, 3, 5),                       # gable ends (front -y, back +y)
             (1, 2, 5), (1, 5, 4),                       # right slope
             (3, 0, 4), (3, 4, 5),                       # left slope
             (0, 3, 2), (0, 2, 1)]                       # soffit (faces down)
        self._place(V, F, cx, cy, rot, m)

    def hip(self, cx, cy, w, ln, z_eave, z_ridge, m, rot=0.0, overhang=0.45):
        hw, hl = w / 2 + overhang, ln / 2 + overhang
        rl = max(hl - hw, 0.6)
        ze = z_eave
        V = [(-hw, -hl, ze), (hw, -hl, ze), (hw, hl, ze), (-hw, hl, ze), (0, -rl, z_ridge), (0, rl, z_ridge)]
        F = [(0, 1, 4), (2, 3, 5), (1, 2, 5), (1, 5, 4), (3, 0, 4), (3, 4, 5), (0, 3, 2), (0, 2, 1)]
        self._place(V, F, cx, cy, rot, m)

    def _place(self, V, F, cx, cy, rot, m):
        V = np.array(V, float); a = math.radians(rot)
        c, s = math.cos(a), math.sin(a)
        x = V[:, 0] * c - V[:, 1] * s + cx; y = V[:, 0] * s + V[:, 1] * c + cy
        mesh = trimesh.Trimesh(np.column_stack([x, y, V[:, 2]]), np.array(F), process=False)
        self.add(mesh, m)

    def prism_mesh(self, mesh, m):
        self.add(mesh, m)

    # -- export (Z-up -> glTF Y-up, per-material merged meshes with proper normals/UVs)
    def meshes_gltf(self) -> dict[str, trimesh.Trimesh]:
        out = {}
        for m in set(self.by_mat) | set(self.quads):
            verts, faces, uvs = [], [], []
            off = 0
            for mesh in self.by_mat.get(m, []):
                mesh = mesh.copy()
                mesh.process(validate=False)
                mesh.unmerge_vertices()
                if m in TEXTURES:
                    uv = box_uv(mesh, TEXTURES[m][1])
                else:
                    uv = np.zeros((len(mesh.vertices), 2))
                verts.append(mesh.vertices); faces.append(mesh.faces + off); uvs.append(uv); off += len(mesh.vertices)
            if m in self.quads:
                v, f, t = self.quads[m]
                verts.append(np.array(v, float)); faces.append(np.array(f) + off); uvs.append(np.array(t, float)); off += len(v)
            V = np.vstack(verts); F = np.vstack(faces); UV = np.vstack(uvs)
            mesh = trimesh.Trimesh(V, F, process=False)
            mesh.apply_transform(M_TO_GLTF)
            mesh.visual = trimesh.visual.TextureVisuals(uv=UV, material=mat(m))
            out[m] = mesh
        return out


# ---------------------------------------------------------------- facades
def _outward(poly, mx, my, nx, ny):
    return (nx, ny) if not poly.contains(Point(mx + nx * 0.3, my + ny * 0.3)) else (-nx, -ny)


def facade(part: Part, poly: Polygon, floors: int, fh: float, style: str, bay=3.6, skip=None):
    """Dress every wall of `poly` (outer + courtyard faces).

    style 'classic' (photo B, Kashyapa Bhavan / older Amrita hostels): cream wall, brick-jali bands, salmon chajja
                    over grilled windows, salmon pilasters + floor bands.
    style 'modern'  (photo A, Kashyapa Bhavanam new block): peach pilaster/slab grid, 3-pane sliding glass bays,
                    balcony-railing bays, cream sill bands.
    """
    if hasattr(poly, "geoms"):
        for g in poly.geoms:
            facade(part, g, floors, fh, style, bay, skip)
        return
    H = floors * fh
    for r in [poly.exterior] + list(poly.interiors):
        pts = list(r.coords)
        for a, b in zip(pts[:-1], pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 3.0:
                continue
            ux, uy = dx / L, dy / L
            nx, ny = _outward(poly, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, uy, -ux)
            flip = not (abs(nx - uy) < 1e-6 and abs(ny + ux) < 1e-6)
            ang = math.degrees(math.atan2(dy, dx))
            nb = max(1, int(round(L / bay)))
            bw = L / nb
            # floor bands (peach) at each slab line + roof fascia
            for f in range(1, floors + 1):
                zc = f * fh
                cx_, cy_ = (a[0] + b[0]) / 2 + nx * 0.07, (a[1] + b[1]) / 2 + ny * 0.07
                h = 0.34 if style == "modern" else 0.22
                part.box(cx_, cy_, L, 0.14, zc - h / 2 - (0.1 if f == floors else 0), zc + h / 2 - (0.1 if f == floors else 0), "peach", ang)
            # pilasters at every bay edge (modern) / every 2nd (classic)
            step = 1 if style == "modern" else 2
            for i in range(0, nb + 1, step):
                t = i * bw
                px, py = a[0] + ux * t, a[1] + uy * t
                part.box(px + nx * 0.11, py + ny * 0.11, 0.32, 0.22, 0.0, H, "peach", ang)
            # bay contents
            for i in range(nb):
                tc = (i + 0.5) * bw
                px, py = a[0] + ux * tc, a[1] + uy * tc
                if skip and skip(px, py):
                    continue
                for f in range(floors):
                    z0 = f * fh
                    if style == "modern":
                        balcony = (i % 3 == 1) and f > 0
                        if balcony:
                            _qwall(part, px, py, ux, uy, nx, ny, 1.5, z0 + 0.35, z0 + 1.2, "railing", flip, 0.03)
                            _qwall(part, px, py, ux, uy, nx, ny, bw - 1.0, z0 + 1.2, z0 + fh - 0.45, "cream", flip, 0.0, skip_quad=True)
                        else:
                            _qwall(part, px, py, ux, uy, nx, ny, bw - 0.9, z0 + (0.95 if f == 0 else 0.55), z0 + fh - 0.55, "win_slide", flip, 0.04)
                    else:
                        if i % 2 == 0:
                            _qwall(part, px, py, ux, uy, nx, ny, 1.0, z0 + 0.8, z0 + 2.45, "win_grille", flip, 0.04)
                            part.box(px + nx * 0.28, py + ny * 0.28, 1.6, 0.6, z0 + 2.45, z0 + 2.53, "chajja", ang)      # chajja (sunshade)
                        else:
                            _qwall(part, px, py, ux, uy, nx, ny, bw - 1.1, z0 + 1.1, z0 + 2.35, "jali", flip, 0.04)


def _qwall(part, px, py, ux, uy, nx, ny, w, z0, z1, m, flip, off, skip_quad=False):
    if skip_quad:
        return
    hw = w / 2
    p0 = (px - ux * hw + nx * off, py - uy * hw + ny * off); p1 = (px + ux * hw + nx * off, py + uy * hw + ny * off)
    q = [(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    if m == "jali":                          # keep jali holes square: tile by metres
        uv = [(0, 0), (w / 0.4, 0), (w / 0.4, (z1 - z0) / 0.4), (0, (z1 - z0) / 0.4)]
    if flip:
        q = q[::-1]; uv = uv[::-1]
    part.quad(q, m, uv)


def building_shell(part: Part, poly, floors, fh, style, roof="roof_conc", parapet=0.9, windows=True, skip=None):
    """Walls + roof slab + parapet + plinth + facade dressing."""
    if hasattr(poly, "geoms"):
        for g in poly.geoms:
            building_shell(part, g, floors, fh, style, roof, parapet, windows, skip)
        return
    H = floors * fh
    part.footprints.append(poly)
    part.slab(poly.buffer(0.12), 0.0, 0.7, "plinth")
    part.slab(poly, 0.0, H, "cream")
    part.slab(poly, H, H + 0.25, roof)
    part.ring(poly, 0.3, H + 0.25, H + parapet, "cream")
    if windows:
        facade(part, poly, floors, fh, style, skip=skip)
