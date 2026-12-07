"""
render_asset_preview.py
Renders one asset .blend under the same cinematic rig as the Kahfi scene (warm key sun, cool fill,
warm rim, procedural sky, 35 mm, AgX Medium High Contrast, 9:16). The rig is built in memory only,
nothing is written back to the asset.

    xvfb-run -a python render_asset_preview.py -- <pct> <samples> <in.blend> <out.png> [<in.blend> <out.png> ...]
"""
import math
import sys

import bpy
from mathutils import Vector


def world_bbox():
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            mn = Vector((min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)))
            mx = Vector((max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)))
    return mn, mx


def add_sun(name, direction_from, energy, color, angle_deg):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle_deg)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(direction_from)).to_track_quat("-Z", "Y").to_euler()
    return o


def render(src, out, pct, samples):
    bpy.ops.wm.open_mainfile(filepath=src)
    s = bpy.context.scene
    mn, mx = world_bbox()
    ctr = (mn + mx) / 2
    size = mx - mn
    # ground
    gs = max(size.x, size.y) * 6 + 4
    me = bpy.data.meshes.new("PV_Ground")
    me.from_pydata([(-gs, -gs, 0), (gs, -gs, 0), (gs, gs, 0), (-gs, gs, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("PV_Ground", me)
    s.collection.objects.link(g)
    g.location.z = mn.z
    gm = bpy.data.materials.new("PV_GroundMat")
    gm.use_nodes = True
    b = gm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.43, 0.42, 1)
    b.inputs["Roughness"].default_value = 0.85
    me.materials.append(gm)
    # lights (suns => independent of asset scale)
    add_sun("PV_Key", (-0.85, -0.35, 0.55), 4.2, (1.0, 0.80, 0.58), 1.6)
    add_sun("PV_Fill", (0.8, -0.5, 0.3), 0.55, (0.50, 0.68, 1.0), 8)
    add_sun("PV_Rim", (0.2, 0.9, 0.45), 2.0, (1.0, 0.72, 0.45), 2)
    # sky
    w = bpy.data.worlds.new("PV_World")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    types = [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items]
    sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in types else "NISHITA"
    sky.sun_disc = False
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.13
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out_n.inputs["Surface"])
    s.world = w
    # camera 35 mm, 3/4 view
    lens = 35.0
    vfov = 2 * math.atan(18 / lens)
    hfov = 2 * math.atan(0.5625 * 18 / lens)
    diag = math.hypot(size.x, size.y)
    dist = 1.25 * max(size.z / (2 * math.tan(vfov / 2)), diag / (2 * math.tan(hfov / 2))) + diag * 0.5
    az, el = math.radians(28), math.radians(10)
    cp = ctr + Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    cd = bpy.data.cameras.new("PV_Cam")
    cd.lens = lens
    cd.clip_start, cd.clip_end = 0.05, 5000
    co = bpy.data.objects.new("PV_Cam", cd)
    s.collection.objects.link(co)
    co.location = cp
    co.rotation_euler = (ctr - cp).to_track_quat("-Z", "Y").to_euler()
    s.camera = co
    # render settings: same as the cinematic scene
    r = s.render
    r.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [i.identifier for i in r.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, pct
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        s.view_settings.look = "Medium High Contrast"
    s.eevee.taa_render_samples = samples
    if hasattr(s.eevee, "use_raytracing"):
        s.eevee.use_raytracing = True
        s.eevee.use_fast_gi = True
        s.eevee.fast_gi_method = "GLOBAL_ILLUMINATION"
        s.eevee.fast_gi_distance = max(1.0, size.z * 0.4)
    r.filepath = out
    bpy.ops.render.render(write_still=True)
    print("RENDERED", out, flush=True)


argv = sys.argv[sys.argv.index("--") + 1:]
pct, samples = int(argv[0]), int(argv[1])
pairs = argv[2:]
for i in range(0, len(pairs), 2):
    render(pairs[i], pairs[i + 1], pct, samples)
