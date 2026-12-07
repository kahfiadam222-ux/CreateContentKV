"""
bake_to_glb.py
Bakes the procedural look of a styled asset (.blend from style_assets.py) into image textures and
exports a GLB, so the roughness variation, bump and tonal variation survive in glTF pipelines.

    python bake_to_glb.py -- <styled.blend> <out.glb> [texture_px=512]

Per mesh object: base colour, roughness and tangent-space normal are baked with Cycles (CPU is fine
for these small assets) into 3 images, and the object gets ONE baked material. Glass/lens (alpha < 1)
and emissive materials keep their original material because baking would flatten them.
Objects without UVs get an automatic smart-project UV in this temporary session only.
Bevel modifiers are applied by the exporter. The source .blend is never saved.
"""
import math
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
src, out_glb = argv[0], argv[1]
PX = int(argv[2]) if len(argv) > 2 else 512

bpy.ops.wm.open_mainfile(filepath=src)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 4
scene.cycles.use_denoising = False
scene.render.bake.margin = 4
scene.render.bake.use_clear = True


def keep_original(mat):
    if mat is None or not mat.use_nodes:
        return True
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return True
    em = b.inputs["Emission Strength"].default_value if "Emission Strength" in b.inputs else 0
    return em > 0.05 or b.inputs["Alpha"].default_value < 0.99 or getattr(mat, "blend_method", "") == "BLEND"


def select_only(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def bake_object(o):
    mats = [s.material for s in o.material_slots]
    if not mats or any(keep_original(m) for m in mats):
        return "kept"
    me = o.data
    if not me.uv_layers:
        select_only(o)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")
    select_only(o)
    imgs = {}
    for kind, cs in (("color", "sRGB"), ("rough", "Non-Color"), ("normal", "Non-Color")):
        im = bpy.data.images.new("%s_%s" % (o.name.replace("/", "_"), kind), PX, PX, alpha=False)
        im.colorspace_settings.name = cs
        imgs[kind] = im
    nodes_added = []
    for kind, bake_type in (("color", "DIFFUSE"), ("rough", "ROUGHNESS"), ("normal", "NORMAL")):
        for m in set(mats):
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = imgs[kind]
            m.node_tree.nodes.active = n
            n.select = True
            nodes_added.append((m, n))
        if bake_type == "DIFFUSE":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_clear=True)
        else:
            bpy.ops.object.bake(type=bake_type, use_clear=True)
        for m, n in nodes_added:
            m.node_tree.nodes.remove(n)
        nodes_added = []
    # one baked material for the whole object
    nm = bpy.data.materials.new("BAKED_" + o.name.replace("/", "_"))
    nm.use_nodes = True
    nt = nm.node_tree
    b = nt.nodes["Principled BSDF"]
    t_c = nt.nodes.new("ShaderNodeTexImage"); t_c.image = imgs["color"]
    t_r = nt.nodes.new("ShaderNodeTexImage"); t_r.image = imgs["rough"]
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = imgs["normal"]
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_c.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])      # glTF reads roughness from green
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])
    # keep metalness of the first source material
    src_b = next(n for n in mats[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Metallic"].default_value = src_b.inputs["Metallic"].default_value
    me.materials.clear()
    me.materials.append(nm)
    return "baked"


counts = {"baked": 0, "kept": 0}
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    if o.hide_render:
        continue
    counts[bake_object(o)] += 1
bpy.ops.export_scene.gltf(filepath=out_glb, export_format="GLB", export_apply=True,
                          export_image_format="JPEG", export_jpeg_quality=90)
print("[BAKE] %s -> %s  objects: %s  (%d px)" % (os.path.basename(src), os.path.basename(out_glb), counts, PX))
