"""Golden-hour art render of the campus model, used by the web loading screen.

blender --background --python pipeline/render_loading_art.py -- <repo> <out_prefix> <width> <height> <samples> <view>...

The shipped images are `ab1` at 1920x1200 and `phone` at 900x1600 (48 samples), saved as quality-78 WebP to
`web/public/images/loading-wide.webp` (1920 px wide) and `loading-tall.webp` (810 px wide).
"""

import json
import math
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

repo, out, width, height, samples, *views = sys.argv[sys.argv.index("--") + 1:]

VIEWS = {
    # name: (camera, target, lens) in Blender coordinates (x east, y north, z up)
    "library": ((95, -175, 118), (-205, 215, 14), 42),
    "ab1": ((452, -512, 128), (178, -150, 52), 37),
    "phone": ((405, -515, 150), (215, -195, 62), 34),
    "wide": ((330, -520, 230), (-90, 90, 0), 38),
    "guest": ((60, -300, 90), (-210, 130, 12), 36),
    "tall": ((-40, -330, 210), (-215, 190, 6), 42),
}


def lin(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4 for u in c) + (1.0,)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f"{repo}/web/public/models/campus.glb")
scene = bpy.context.scene

HAZE = lin("#F1C9A0")
FAR_HAZE = lin("#9DAFD0")


def haze_wrap(mat, ground=False):
    """Mix the surface towards warm haze with distance; give ground a mottled, lived-in colour."""
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    surface = output.inputs["Surface"].links[0].from_socket
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Roughness"].default_value = max(0.55, bsdf.inputs["Roughness"].default_value)
    if ground and bsdf is not None:
        base = bsdf.inputs["Base Color"]
        source = base.links[0].from_socket if base.links else None
        geo = nodes.new("ShaderNodeNewGeometry")

        def noise_fac(scale, low, high):
            tex = nodes.new("ShaderNodeTexNoise")
            tex.inputs["Scale"].default_value = scale
            tex.inputs["Detail"].default_value = 6.0
            tex.inputs["Roughness"].default_value = 0.62
            links.new(geo.outputs["Position"], tex.inputs["Vector"])
            ramp = nodes.new("ShaderNodeMapRange")
            ramp.inputs["From Min"].default_value = low
            ramp.inputs["From Max"].default_value = high
            links.new(tex.outputs["Fac"], ramp.inputs["Value"])
            return ramp.outputs["Result"]

        def mix(fac, a, b, blend="MIX"):
            node = nodes.new("ShaderNodeMix")
            node.data_type = "RGBA"
            node.blend_type = blend
            links.new(fac, node.inputs["Factor"]) if hasattr(fac, "is_linked") else setattr(node.inputs["Factor"], "default_value", fac)
            for sock, value in ((node.inputs["A"], a), (node.inputs["B"], b)):
                if hasattr(value, "is_linked"):
                    links.new(value, sock)
                else:
                    sock.default_value = value
            return node.outputs["Result"]

        start = source if source else tuple(base.default_value)
        warm = mix(0.55, start, lin("#7C9446"))
        olive = mix(noise_fac(0.011, 0.45, 0.68), warm, lin("#A89A55"))
        earth = mix(noise_fac(0.028, 0.58, 0.70), olive, lin("#B48A5E"))
        field = mix(noise_fac(0.19, 0.35, 0.65), mix(0.22, earth, lin("#56702F")), earth)
        xyz = nodes.new("ShaderNodeSeparateXYZ")
        links.new(geo.outputs["Position"], xyz.inputs[0])
        hill = nodes.new("ShaderNodeMapRange")
        hill.inputs["From Min"].default_value = 34.0
        hill.inputs["From Max"].default_value = 90.0
        links.new(xyz.outputs["Z"], hill.inputs["Value"])
        forest = mix(noise_fac(0.021, 0.40, 0.62), lin("#23402A"), lin("#3D5A33"))
        links.new(mix(hill.outputs["Result"], field, forest), base)

    cam = nodes.new("ShaderNodeCameraData")
    far = nodes.new("ShaderNodeMapRange")
    far.inputs["From Min"].default_value = 470.0
    far.inputs["From Max"].default_value = 2500.0
    far.inputs["To Max"].default_value = 0.66
    links.new(cam.outputs["View Distance"], far.inputs["Value"])
    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = FAR_HAZE
    glow.inputs["Strength"].default_value = 0.72
    blend = nodes.new("ShaderNodeMixShader")
    links.new(far.outputs["Result"], blend.inputs["Fac"])
    links.new(surface, blend.inputs[1])
    links.new(glow.outputs["Emission"], blend.inputs[2])
    links.new(blend.outputs["Shader"], output.inputs["Surface"])


ground_mats = set()
for obj in bpy.data.objects:
    if obj.type == "MESH" and obj.name.startswith("TERRAIN_"):
        ground_mats.update(m for m in obj.data.materials if m)
for mat in list(bpy.data.materials):
    if mat.use_nodes and any(n.type == "OUTPUT_MATERIAL" for n in mat.node_tree.nodes):
        haze_wrap(mat, ground=mat in ground_mats)


def leaf_material(name, hex_color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = lin(hex_color)
    bsdf.inputs["Roughness"].default_value = 0.85
    haze_wrap(mat)
    return mat


CANOPY = ["#3F6A32", "#56803A", "#6E9040", "#35592F", "#7FA23F", "#94AE45", "#C25A2C", "#8C8440"]
PALM = ["#4F7A38", "#5E8A3E", "#466E34", "#6E9446", "#7DAA3C", "#94BE48"]
canopy_mats = [leaf_material(f"canopy{i}", c) for i, c in enumerate(CANOPY)]
palm_mats = [leaf_material(f"palm{i}", c) for i, c in enumerate(PALM)]
bark = leaf_material("bark", "#6B4E37")


def canopy_mesh(seed):
    """A lumpy, many-lobed crown."""
    rng = random.Random(seed)
    bm = bmesh.new()
    lobes = [((0.0, 0.0, 4.6), 2.0)]
    for i in range(6):
        ang = i / 6 * math.tau + rng.uniform(-0.3, 0.3)
        lobes.append(((math.cos(ang) * rng.uniform(1.1, 1.7), math.sin(ang) * rng.uniform(1.1, 1.7),
                       rng.uniform(3.4, 4.9)), rng.uniform(0.85, 1.35)))
    lobes.append(((0.2, -0.1, 5.9), 1.15))
    for centre, radius in lobes:
        made = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=radius, matrix=Matrix.Translation(centre))
        for v in made["verts"]:
            d = v.co - Vector(centre)
            v.co += d.normalized() * noise.noise(v.co * 2.3 + Vector((seed, 0, 0))) * radius * 0.42
    trunk = bmesh.ops.create_cone(bm, cap_ends=False, segments=7, radius1=0.32, radius2=0.18, depth=3.6,
                                  matrix=Matrix.Translation((0, 0, 1.8)))
    for f in {f for v in trunk["verts"] for f in v.link_faces}:
        f.material_index = 1
    mesh = bpy.data.meshes.new(f"canopy{seed}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def palm_mesh(seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    spine = [Vector((0.55 * (t ** 2), 0.0, 8.4 * t)) for t in (i / 7 for i in range(8))]
    rings = []
    for i, p in enumerate(spine):
        r = 0.27 - 0.13 * i / 7 + (0.025 if i % 2 else 0.0)
        rings.append([bm.verts.new(p + Vector((math.cos(a) * r, math.sin(a) * r, 0)))
                      for a in (k / 7 * math.tau for k in range(7))])
    for a, b in zip(rings, rings[1:]):
        for k in range(7):
            bm.faces.new((a[k], a[(k + 1) % 7], b[(k + 1) % 7], b[k])).material_index = 1
    top = spine[-1]
    for i in range(11):
        ang = i / 11 * math.tau + rng.uniform(-0.2, 0.2)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0))
        side = Vector((-math.sin(ang), math.cos(ang), 0))
        rise, length = rng.uniform(0.5, 1.7), rng.uniform(3.1, 4.0)
        prev = None
        for s in range(8):
            t = s / 7
            mid = top + out_dir * (length * t) + Vector((0, 0, rise * t * 2.4 - (rise + 1.5) * t * t * 1.55))
            w = 0.6 * math.sin(math.pi * min(0.95, t * 0.9 + 0.06)) * (0.72 if s % 2 else 1.0)
            row = [bm.verts.new(mid - side * w - Vector((0, 0, w * 0.55))), bm.verts.new(mid),
                   bm.verts.new(mid + side * w - Vector((0, 0, w * 0.55)))]
            if prev:
                bm.faces.new((prev[0], prev[1], row[1], row[0]))
                bm.faces.new((prev[1], prev[2], row[2], row[1]))
            prev = row
    mesh = bpy.data.meshes.new(f"palm{seed}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


variants = {}


def variant(kind, v, shade):
    key = (kind, v, shade)
    if key not in variants:
        base = variants.setdefault((kind, v), palm_mesh(v) if kind == 0 else canopy_mesh(v))
        mesh = base.copy()
        mesh.materials.clear()
        mesh.materials.append((palm_mats if kind == 0 else canopy_mats)[shade % (len(PALM) if kind == 0 else len(CANOPY))])
        mesh.materials.append(bark)
        variants[key] = mesh
    return variants[key]


rng = random.Random(11)
for x, y, z, scale, rot, kind, shade in json.load(open(f"{repo}/web/public/data/trees.json", encoding="utf-8"))["trees"]:
    if kind == 2:  # bushes are too small to read in the aerial art
        continue
    obj = bpy.data.objects.new("t", variant(kind, rng.randrange(4), shade))
    obj.location = (x, -z, y - 0.2)
    obj.scale = (scale, scale, scale * rng.uniform(0.9, 1.12))
    obj.rotation_euler.z = rot
    scene.collection.objects.link(obj)

# warm evening sun from the south-west, long soft shadows
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 5.2
sun.data.color = (1.0, 0.74, 0.47)
sun.data.angle = math.radians(1.6)
sun.rotation_euler = (math.radians(68), 0, math.radians(-62))
scene.collection.objects.link(sun)

world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
nt = world.node_tree
coord = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(coord.outputs["Generated"], sep.inputs[0])
ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
stops = ramp.color_ramp.elements
stops[0].position, stops[0].color = 0.0, HAZE
stops[1].position, stops[1].color = 0.62, lin("#4A73B8")
for pos, col in ((0.05, "#F6D6AE"), (0.17, "#BFD0E4"), (0.34, "#86AEDD")):
    stops.new(pos).color = lin(col)
stretch = nt.nodes.new("ShaderNodeMapping")
stretch.inputs["Scale"].default_value = (1.4, 1.4, 6.0)
nt.links.new(coord.outputs["Generated"], stretch.inputs["Vector"])
cloud = nt.nodes.new("ShaderNodeTexNoise")
cloud.inputs["Scale"].default_value = 1.7
cloud.inputs["Detail"].default_value = 9.0
cloud.inputs["Roughness"].default_value = 0.64
nt.links.new(stretch.outputs["Vector"], cloud.inputs["Vector"])
cover = nt.nodes.new("ShaderNodeMapRange")
cover.inputs["From Min"].default_value = 0.50
cover.inputs["From Max"].default_value = 0.72
nt.links.new(cloud.outputs["Fac"], cover.inputs["Value"])
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
nt.links.new(cover.outputs["Result"], mix.inputs["Factor"])
nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
mix.inputs["B"].default_value = lin("#FFE9D0")
bg = nt.nodes["Background"]
nt.links.new(mix.outputs["Result"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.78

scene.render.engine = "CYCLES"
scene.cycles.samples = int(samples)
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.25
scene.render.resolution_x, scene.render.resolution_y = int(width), int(height)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_end = 8000
for name in views:
    loc, target, lens = VIEWS[name]
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    scene.render.filepath = f"{out}_{name}.png"
    bpy.ops.render.render(write_still=True)
    print("ART", name, "done")
