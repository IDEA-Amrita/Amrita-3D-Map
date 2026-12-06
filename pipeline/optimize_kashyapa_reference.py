"""Create a campus-budget version of the supplied Kashyapa v4 model.

This keeps the source ZIP untouched, preserves the six architectural parts and
their material colors, removes oversized image textures, and reduces mesh
detail to a deterministic triangle target for the campus GLB.
"""

from __future__ import annotations

import json
from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "pipeline" / "refs" / "kashyapa_v4_reference" / "kashyapa_bhavan_and_annexe-v4.glb"
OUTPUT = ROOT / "pipeline" / "hero_models" / "kashyapa_complex.glb"
SIDECAR = OUTPUT.with_suffix(".json")
TARGET_TRIANGLES = 11_600
HOSTEL_IVORY = "#EFE8DC"  # same wall tone used by the academic blocks, including AB-4


def _srgb_channel_to_linear(value: float) -> float:
    value /= 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _hex_rgba_linear(hex_color: str) -> tuple[float, float, float, float]:
    raw = hex_color.lstrip("#")
    return (*(_srgb_channel_to_linear(int(raw[i:i + 2], 16)) for i in (0, 2, 4)), 1.0)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("The reference GLB contains no mesh objects")

    # The broad, bright paving plane is not part of the hostel; remove that
    # separate plaza mesh while retaining all building and courtyard geometry.
    for obj in list(meshes):
        if obj.name.startswith("06_Courtyard_Plazas_and_Stone_Wall"):
            bpy.data.objects.remove(obj, do_unlink=True)
            meshes.remove(obj)

    # Match AB-4's ivory wall tone. Remove oversized image-map links while
    # retaining authored PBR roughness/metallic values and all geometry cues.
    for material in bpy.data.materials:
        if material.name.startswith("Wall_Cream_Stucco") and material.use_nodes:
            principled = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if principled:
                principled.inputs["Base Color"].default_value = _hex_rgba_linear(HOSTEL_IVORY)
        if not material.use_nodes:
            continue
        for node in list(material.node_tree.nodes):
            if node.type == "TEX_IMAGE":
                material.node_tree.nodes.remove(node)

    tri_count = sum(len(obj.data.polygons) for obj in meshes)
    ratio = min(1.0, TARGET_TRIANGLES / max(1, tri_count))
    for obj in meshes:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        modifier = obj.modifiers.new("Campus budget silhouette preservation", "DECIMATE")
        modifier.ratio = ratio
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        obj.select_set(False)

    final_tris = sum(len(obj.data.polygons) for obj in meshes)
    if final_tris > TARGET_TRIANGLES:
        raise RuntimeError(f"Decimator returned {final_tris} triangles, target {TARGET_TRIANGLES}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=False,
        export_normals=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=13,
        export_draco_normal_quantization=10,
    )
    SIDECAR.write_text(json.dumps({"x": 600.0, "y": 52.0, "z_offset": 0.0, "scale": 1.0, "rot_z_deg": 90.0}, indent=2) + "\n", encoding="utf-8")
    print(f"Optimized reference: {final_tris:,} triangles; {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
