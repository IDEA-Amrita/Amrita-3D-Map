"""Give every stretch of water the viewer's ripples.

The web viewer animates meshes named `WATER_*`. Ponds, fountains and the pool are drawn inside larger ground and
building meshes, so this pass (run last) lifts their faces out, found by the colours in `water_colours`, into one
`WATER_*` mesh per source and map square. No triangles are added. Keeping each mesh small also keeps Draco's
position grid fine enough that the water cannot collapse onto the basin under it.
"""

from __future__ import annotations

from typing import Any

from hero_models.geom_helpers import srgb_hex_to_linear_rgba
from hero_models.site_kit import seen
from water_colours import BLUE_ALREADY_HEX, WATER_HEX

POOL_MATERIAL = "MAT_PoolWater"
POOL_HEX = "#1CB5D8"
TOLERANCE = 0.006
GROUP_M = 90.0  # one mesh per source per square this wide


def _match(colour: Any, targets: list[tuple[str, tuple[float, ...]]]) -> str | None:
    for value, target in targets:
        if all(abs(colour[i] - target[i]) < TOLERANCE for i in range(3)):
            return value
    return None


def build_hero(context: dict[str, Any]) -> None:
    import bmesh
    import bpy

    values = (*WATER_HEX.values(), *BLUE_ALREADY_HEX)
    # sources write either form into their vertex colours
    targets = [(value, convert(value)) for value in values for convert in (srgb_hex_to_linear_rgba, seen)]
    material = bpy.data.materials.new("MAT_CampusWater")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.12
    attribute = nodes.new("ShaderNodeVertexColor")
    attribute.layer_name = "Color"
    material.node_tree.links.new(attribute.outputs["Color"], shader.inputs["Base Color"])

    moved = 0
    for obj in [o for o in bpy.context.scene.collection.all_objects if o.type == "MESH"]:
        if obj.name.startswith(("WATER_", "TERRAIN_", "ROADS_")):
            continue
        source = bmesh.new()
        source.from_mesh(obj.data)
        layer = source.loops.layers.color.get("Color") or source.loops.layers.float_color.get("Color")
        pool_slots = {i for i, m in enumerate(obj.data.materials) if m and m.name == POOL_MATERIAL}
        groups: dict[tuple[int, int], list[tuple[Any, Any]]] = {}
        for face in source.faces:
            colour = None
            if face.material_index in pool_slots:
                colour = seen(POOL_HEX)
            elif layer:
                value = _match(face.loops[0][layer], targets)
                if value in BLUE_ALREADY_HEX:
                    colour = tuple(face.loops[0][layer])
                elif value:
                    colour = seen(value)
            if colour:
                centre = obj.matrix_world @ face.calc_center_median()
                groups.setdefault((round(centre.x / GROUP_M), round(centre.y / GROUP_M)), []).append((face, colour))
        for n, faces in enumerate(groups.values()):
            water = bmesh.new()
            colours = water.loops.layers.color.new("Color")
            for face, colour in faces:
                new = water.faces.new([water.verts.new(obj.matrix_world @ v.co) for v in face.verts])
                for loop in new.loops:
                    loop[colours] = colour
            bmesh.ops.remove_doubles(water, verts=water.verts[:], dist=0.001)
            name = f"WATER_{obj.name}_{n}"
            mesh = bpy.data.meshes.new(name)
            water.to_mesh(mesh)
            water.free()
            mesh.materials.append(material)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
            moved += len(faces)
        if groups:
            bmesh.ops.delete(source, geom=[face for faces in groups.values() for face, _ in faces], context="FACES")
            source.to_mesh(obj.data)
        source.free()
    print(f"  Water: {moved} faces moved into WATER_ meshes")
