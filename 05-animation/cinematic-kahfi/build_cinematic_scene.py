"""
build_cinematic_scene.py
Kahfi Kerja Surabaya - 18 s vertical cinematic test scene.

Usage (Blender 4.3+ / 5.x, background mode):
    blender -b Aset_Sampel_Cinematic_Kahfi.blend --python build_cinematic_scene.py -- \
        --out Kahfi_Cinematic_TestScene.blend

Rules this script follows (see README_CINEMATIC.md):
  * No existing object is renamed, deleted, re-parented, rescaled or re-skinned.
  * No character mesh gets a new modifier. Character base colours, image textures,
    normal maps and face atlas are never touched (only a tiny roughness variation).
  * Original actions (including CAM_02_HERO_LOWAction) stay in the file untouched.
  * Everything new is prefixed so it is easy to find / remove:
        BG_*  LEAF_*  AIM_*  CINE_*  (objects)   CINE_* (materials)
"""
import sys
import math
import random

import bpy
import bmesh
from mathutils import Vector

# ----------------------------------------------------------------------------
# arguments
# ----------------------------------------------------------------------------
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = None
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = argv[i + 1]

random.seed(7)
scene = bpy.context.scene

FPS = 30
# shot list: (camera object, first frame, last frame)
SHOTS = [
    ("CAM_01_ESTABLISHING", 1, 105),
    ("CAM_02_HERO_LOW", 106, 240),
    ("CAM_03_ORBIT_LEFT", 241, 345),
    ("CAM_04_ORBIT_RIGHT", 346, 450),
    ("CAM_05_GROUP_HIGH", 451, 540),
]
F_START, F_END = 1, 540  # 18.0 s at 30 fps

# Optional custom shot plan (used by the VO video): CINE_PLAN=<json file>
#   {"fend": 2196, "shots": [["CAM_06_X", 1, 108, "CAM_01_ESTABLISHING"], ...]}
# A 4th element names the original camera whose move/lens is cloned into a new camera object.
BASE = {}
import os, json as _json
if os.environ.get("CINE_PLAN"):
    _plan = _json.load(open(os.environ["CINE_PLAN"]))
    F_END = int(_plan["fend"])
    SHOTS = [(s_[0], int(s_[1]), int(s_[2])) for s_ in _plan["shots"]]
    BASE = {s_[0]: s_[3] for s_ in _plan["shots"] if len(s_) > 3}
PERF_SCALE = (F_END - F_START) / 539.0

report = []


def log(msg):
    print("[CINE]", msg)
    report.append(msg)


def obj(name):
    o = bpy.data.objects.get(name)
    if o is None:
        raise RuntimeError("missing object " + name)
    return o


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def char_meshes():
    """All meshes that live under a character anchor (skinned character parts)."""
    names = ("ANCHOR_hrd", "ANCHOR_mahasiswa_hoodie", "ANCHOR_rektor",
             "ANCHOR_ibu_ibu", "ANCHOR_mahasiswi_hijab", "ANCHOR_mahasiswa_kemeja")
    out = set()
    for n in names:
        a = bpy.data.objects.get(n)
        if a:
            for c in a.children_recursive:
                out.add(c.name)
    return out


CHAR_OBJS = char_meshes()


def char_material_names():
    mats = set()
    for n in CHAR_OBJS:
        o = bpy.data.objects[n]
        for s in o.material_slots:
            if s.material:
                mats.add(s.material.name)
    return mats


CHAR_MATS = char_material_names()


def principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def set_in(node, names, value):
    """Set the first input that exists (Blender renamed several sockets between versions)."""
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


# ----------------------------------------------------------------------------
# 1. procedural PBR materials
# ----------------------------------------------------------------------------
# kind -> (rough amplitude, bump strength, bump scale, tonal variation, ao distance)
PBR_KINDS = {
    "concrete": (0.20, 0.55, 14.0, 0.07, 0.8),
    "asphalt": (0.16, 0.70, 60.0, 0.08, 0.5),
    "grass": (0.14, 0.60, 90.0, 0.10, 0.6),
    "bark": (0.18, 0.80, 22.0, 0.10, 0.4),
    "leaf": (0.10, 0.25, 40.0, 0.09, 0.4),
    "paint": (0.10, 0.30, 55.0, 0.05, 0.5),
    "paper": (0.07, 0.18, 120.0, 0.035, 0.3),
    "plaster": (0.14, 0.40, 26.0, 0.05, 0.6),
    "wood": (0.12, 0.45, 35.0, 0.07, 0.4),
    "metal": (0.16, 0.25, 140.0, 0.05, 0.3),
    "glass": (0.04, 0.05, 40.0, 0.0, 0.0),
    "fabric": (0.05, 0.0, 1.0, 0.0, 0.0),  # character materials: roughness only
}

ENV_MAT_KIND = {
    "PBR_Concrete": "concrete", "PBR_Asphalt": "asphalt", "PBR_Grass": "grass",
    "PBR_Bark": "bark", "PBR_Leaves": "leaf", "Card_Paper": "paper",
    "Warm_White": "plaster", "Dark_Outline": "metal",
    "Satin_Yellow": "paint", "Satin_Blue": "paint", "Satin_Red": "paint",
    "Satin_Teal": "paint", "Satin_Green": "paint", "Satin_Purple": "paint",
    # building flat-colour materials
    "Accent": "paint", "Glass": "glass", "Dark": "metal", "Wood": "wood",
    "Light": "paint", "Floor": "concrete", "Wall": "plaster", "White": "plaster",
    "Metal": "metal",
}


def kind_for(mat):
    n = mat.name
    base = n.split(".")[0]
    if n in ENV_MAT_KIND:
        return ENV_MAT_KIND[n]
    if base in ENV_MAT_KIND:
        return ENV_MAT_KIND[base]
    return None


def enhance_material(mat, kind):
    """Add roughness variation, layered bump and (env only) AO/tonal variation.
    Base colour hue is preserved. Existing bump/noise nodes are left alone and
    stacked with a second finer layer."""
    if not mat.use_nodes or mat.node_tree is None:
        return False
    nt = mat.node_tree
    bsdf = principled(mat)
    if bsdf is None or mat.get("cine_enhanced"):
        return False
    amp, bump_str, bump_scale, tone, ao_dist = PBR_KINDS[kind]
    nodes, links = nt.nodes, nt.links
    x0 = bsdf.location.x - 900
    y0 = bsdf.location.y - 300

    # texture coordinates: object space so scale is consistent in metres
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (x0, y0)

    # --- roughness variation (large + fine noise) ---
    n_big = nodes.new("ShaderNodeTexNoise")
    n_big.location = (x0 + 200, y0)
    n_big.inputs["Scale"].default_value = max(1.5, bump_scale * 0.12)
    n_big.inputs["Detail"].default_value = 6
    n_big.inputs["Roughness"].default_value = 0.62
    links.new(tc.outputs["Object"], n_big.inputs["Vector"])

    n_fine = nodes.new("ShaderNodeTexNoise")
    n_fine.location = (x0 + 200, y0 - 220)
    n_fine.inputs["Scale"].default_value = bump_scale
    n_fine.inputs["Detail"].default_value = 8
    n_fine.inputs["Roughness"].default_value = 0.7
    links.new(tc.outputs["Object"], n_fine.inputs["Vector"])

    mix_n = nodes.new("ShaderNodeMix")
    mix_n.data_type = "FLOAT"
    mix_n.location = (x0 + 420, y0 - 100)
    mix_n.inputs["Factor"].default_value = 0.35
    links.new(n_big.outputs["Fac"], mix_n.inputs[2])
    links.new(n_fine.outputs["Fac"], mix_n.inputs[3])

    if not bsdf.inputs["Roughness"].is_linked:
        r0 = bsdf.inputs["Roughness"].default_value
        mr = nodes.new("ShaderNodeMapRange")
        mr.location = (x0 + 620, y0 - 100)
        mr.inputs["To Min"].default_value = max(0.04, r0 - amp)
        mr.inputs["To Max"].default_value = min(1.0, r0 + amp)
        mr.clamp = True
        links.new(mix_n.outputs[0], mr.inputs["Value"])
        links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    if kind == "fabric":
        mat["cine_enhanced"] = True
        return True

    # --- layered bump on top of whatever bump already exists ---
    existing_bump = None
    for n in nodes:
        if n.type == "BUMP":
            existing_bump = n
            break
    bump = nodes.new("ShaderNodeBump")
    bump.location = (x0 + 620, y0 - 320)
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.02
    links.new(n_fine.outputs["Fac"], bump.inputs["Height"])
    if existing_bump is not None and existing_bump.outputs["Normal"].links:
        # feed the old normal into our bump so both layers stack
        bump.inputs["Normal"].default_value = (0, 0, 0)
        links.new(existing_bump.outputs["Normal"], bump.inputs["Normal"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif not bsdf.inputs["Normal"].is_linked:
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # --- tonal variation + AO crevice darkening on base colour (same hue) ---
    if tone > 0 and not bsdf.inputs["Base Color"].is_linked:
        base = tuple(bsdf.inputs["Base Color"].default_value)
        n_tone = nodes.new("ShaderNodeTexNoise")
        n_tone.location = (x0 + 200, y0 - 440)
        n_tone.inputs["Scale"].default_value = max(1.0, bump_scale * 0.06)
        n_tone.inputs["Detail"].default_value = 4
        links.new(tc.outputs["Object"], n_tone.inputs["Vector"])

        ramp = nodes.new("ShaderNodeMapRange")
        ramp.location = (x0 + 420, y0 - 440)
        ramp.inputs["To Min"].default_value = 1.0 - tone
        ramp.inputs["To Max"].default_value = 1.0 + tone * 0.6
        links.new(n_tone.outputs["Fac"], ramp.inputs["Value"])

        col = nodes.new("ShaderNodeMix")
        col.data_type = "RGBA"
        col.blend_type = "MULTIPLY"
        col.location = (x0 + 640, y0 - 480)
        col.inputs["Factor"].default_value = 1.0
        col.inputs[6].default_value = base  # A = original colour
        # B = grey from tonal ramp
        comb = nodes.new("ShaderNodeCombineColor")
        comb.location = (x0 + 560, y0 - 560)
        for ch in ("Red", "Green", "Blue"):
            links.new(ramp.outputs["Result"], comb.inputs[ch])
        links.new(comb.outputs["Color"], col.inputs[7])

        last = col.outputs[2]
        if ao_dist > 0:
            try:
                ao = nodes.new("ShaderNodeAmbientOcclusion")
                ao.location = (x0 + 640, y0 - 700)
                ao.inputs["Distance"].default_value = ao_dist
                ao.samples = 8
                ao_mix = nodes.new("ShaderNodeMix")
                ao_mix.data_type = "RGBA"
                ao_mix.blend_type = "MULTIPLY"
                ao_mix.location = (x0 + 860, y0 - 560)
                ao_mix.inputs["Factor"].default_value = 1.0
                ao_rng = nodes.new("ShaderNodeMapRange")
                ao_rng.location = (x0 + 800, y0 - 760)
                ao_rng.inputs["To Min"].default_value = 0.55
                ao_rng.inputs["To Max"].default_value = 1.0
                links.new(ao.outputs["AO"], ao_rng.inputs["Value"])
                comb2 = nodes.new("ShaderNodeCombineColor")
                comb2.location = (x0 + 960, y0 - 760)
                for ch in ("Red", "Green", "Blue"):
                    links.new(ao_rng.outputs["Result"], comb2.inputs[ch])
                links.new(last, ao_mix.inputs[6])
                links.new(comb2.outputs["Color"], ao_mix.inputs[7])
                last = ao_mix.outputs[2]
            except Exception as e:  # AO node missing on some builds
                log("AO node skipped for %s: %s" % (mat.name, e))
        links.new(last, bsdf.inputs["Base Color"])

    mat["cine_enhanced"] = True
    return True


def run_materials():
    n_env = n_char = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        if mat.name in CHAR_MATS:
            # characters: identity-safe. Skip faces and transparent lenses entirely.
            if mat.name.startswith(("mat_wajah", "mat_lensa")):
                continue
            if principled(mat) and enhance_material(mat, "fabric"):
                n_char += 1
            continue
        k = kind_for(mat)
        if k and enhance_material(mat, k):
            n_env += 1
    log("materials enhanced: %d environment/prop, %d character (roughness only)" % (n_env, n_char))


# ----------------------------------------------------------------------------
# 2. bevels on environment meshes (never on characters)
# ----------------------------------------------------------------------------
def run_bevels():
    skip_prefix = ("Tree_Leaf", "TEXT_", "SIGN_", "Icosphere", "BG_", "LEAF_", "RoadMark")
    added = 0
    for o in bpy.data.objects:
        if o.type != "MESH" or o.name in CHAR_OBJS:
            continue
        if o.name.startswith(skip_prefix):
            continue
        if any(m.type == "BEVEL" for m in o.modifiers):
            continue
        if o.find_armature() is not None or any(m.type == "ARMATURE" for m in o.modifiers):
            continue
        dims = o.dimensions
        mind = min(d for d in dims if d > 1e-4) if any(d > 1e-4 for d in dims) else 0.1
        w = max(0.008, min(0.05, mind * 0.06))
        m = o.modifiers.new("CINE_Bevel", "BEVEL")
        m.width = w
        m.segments = 2
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(35)
        added += 1
    log("bevel modifiers added to %d environment meshes (characters excluded)" % added)


# ----------------------------------------------------------------------------
# 3. world: procedural sky + drifting clouds
# ----------------------------------------------------------------------------
KEY_LOC = Vector((-24.0, -2.0, 10.5))      # warm key: camera-left, front, ~35 deg elevation


def run_world():
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (900, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (700, 0)
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (100, 120)
    types = [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items]
    sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in types else "NISHITA"
    # align sky sun with the key light direction
    d = KEY_LOC.normalized()
    sky.sun_elevation = math.asin(d.z)
    sky.sun_rotation = math.atan2(d.x, d.y) % (2 * math.pi)  # azimuth, 0 = +Y
    sky.sun_disc = False          # the real sun lamp does the lighting; avoids double sun
    sky.air_density = 1.15
    sky.aerosol_density = 1.6     # slightly hazy -> atmospheric depth
    sky.ozone_density = 1.0

    # clouds: noise in direction space, animated drift
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, -250)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-500, -250)
    mp.name = "CINE_CloudMap"
    links = nt.links
    links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.location = (-300, -250)
    nz.inputs["Scale"].default_value = 3.2
    nz.inputs["Detail"].default_value = 7
    nz.inputs["Roughness"].default_value = 0.58
    links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeMapRange")
    cr.location = (-100, -250)
    cr.inputs["From Min"].default_value = 0.52
    cr.inputs["From Max"].default_value = 0.78
    links.new(nz.outputs["Fac"], cr.inputs["Value"])
    # clouds only above the horizon
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-500, -500)
    links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    hz = nt.nodes.new("ShaderNodeMapRange")
    hz.location = (-300, -500)
    hz.inputs["From Min"].default_value = 0.02
    hz.inputs["From Max"].default_value = 0.30
    links.new(sep.outputs["Z"], hz.inputs["Value"])
    mulc = nt.nodes.new("ShaderNodeMath")
    mulc.operation = "MULTIPLY"
    mulc.location = (100, -300)
    links.new(cr.outputs["Result"], mulc.inputs[0])
    links.new(hz.outputs["Result"], mulc.inputs[1])
    cloud_col = nt.nodes.new("ShaderNodeRGB")
    cloud_col.location = (100, -450)
    cloud_col.outputs[0].default_value = (3.6, 3.2, 2.7, 1.0)  # warm-white morning cloud
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.location = (400, 0)
    links.new(mulc.outputs[0], mixc.inputs["Factor"])
    links.new(sky.outputs["Color"], mixc.inputs[6])
    links.new(cloud_col.outputs[0], mixc.inputs[7])
    mixc.inputs["Factor"].default_value = 0.0
    links.new(mixc.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.13
    links.new(bg.outputs["Background"], out.inputs["Surface"])

    # slow cloud drift over the whole clip
    mp.inputs["Location"].default_value = (0, 0, 0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=F_START)
    mp.inputs["Location"].default_value = (0.35, 0.05, 0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=F_END)
    # linear drift
    ad = nt.animation_data
    if ad and ad.action:
        for fc in iter_fcurves(ad.action, nt):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    # world sun extraction off (we light with real lamps)
    if hasattr(w, "sun_threshold"):
        w.sun_threshold = 1000.0
    log("world: procedural sky (%s) + drifting cloud layer" % sky.sky_type)


def iter_fcurves(action, owner=None):
    """fcurves across the legacy (<=4.3) and layered-action (>=4.4/5.x) APIs."""
    if hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc
        return
    try:
        slot = None
        if owner is not None and getattr(owner, "animation_data", None):
            slot = owner.animation_data.action_slot
        for layer in action.layers:
            for strip in layer.strips:
                if slot is not None:
                    cb = strip.channelbag(slot)
                    if cb:
                        for fc in cb.fcurves:
                            yield fc
                else:
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            yield fc
    except Exception:
        return


# ----------------------------------------------------------------------------
# 4. lighting: warm key, cool fill, warm rim
# ----------------------------------------------------------------------------
def aim_light(light_obj, target):
    d = (Vector(target) - light_obj.location)
    light_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def run_lighting():
    key = obj("KEY_SUN_WARM")
    fill = obj("FILL_COOL")
    rim = obj("RIM_LIGHT")
    focus = obj("CAMERA_FOCUS")
    target = focus.matrix_world.translation.copy()
    target.z = 3.0

    key.location = KEY_LOC
    aim_light(key, (0, 1.0, 3.0))
    kd = key.data
    kd.color = (1.0, 0.80, 0.58)
    kd.energy = 4.2
    kd.angle = math.radians(1.6)          # defined but not razor-hard
    kd.use_shadow = True
    for k, v in (("shadow_maximum_resolution", 0.001), ("shadow_filter_radius", 0.6),
                 ("use_shadow_jitter", True), ("shadow_jitter_overblur", 10.0),
                 ("shadow_cascade_count", 4), ("shadow_cascade_max_distance", 90.0)):
        if hasattr(kd, k):
            setattr(kd, k, v)

    fill.location = Vector((17.0, -15.0, 11.0))     # opposite side of the key
    aim_light(fill, (0, 1.0, 5.0))
    fd = fill.data
    fd.color = (0.50, 0.68, 1.0)
    fd.energy = 220.0
    fd.size = 16.0
    fd.use_shadow = True
    if hasattr(fd, "shadow_filter_radius"):
        fd.shadow_filter_radius = 1.5

    rim.location = Vector((2.0, 15.0, 13.0))        # behind subjects, shining back toward camera
    aim_light(rim, (0, 0.5, 6.0))
    rd = rim.data
    rd.color = (1.0, 0.72, 0.45)
    rd.energy = 1900.0
    rd.size = 7.0
    rd.use_shadow = True
    if hasattr(rd, "specular_factor"):
        rd.specular_factor = 1.0
    # interior lamps: keep, but cast shadows cheaply
    log("lights: warm sun key (camera-left), cool fill (camera-right), warm rim (behind)")


# ----------------------------------------------------------------------------
# 5. render settings
# ----------------------------------------------------------------------------
def run_render_settings():
    r = scene.render
    ids = [i.identifier for i in r.bl_rna.properties["engine"].enum_items]
    r.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in ids else "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
    r.fps, r.fps_base = FPS, 1.0
    scene.frame_start, scene.frame_end = F_START, F_END
    r.film_transparent = False
    r.filter_size = 1.2
    ev = scene.eevee
    ev.taa_render_samples = 64
    ev.taa_samples = 16
    ev.use_shadows = True
    ev.shadow_ray_count = 2
    ev.shadow_step_count = 8
    for k, v in (("shadow_resolution_scale", 1.0), ("shadow_pool_size", "1024")):
        if hasattr(ev, k):
            try:
                setattr(ev, k, v)
            except Exception:
                pass
    # screen-space ray tracing + horizon-scan GI = AO + bounce light
    if hasattr(ev, "use_raytracing"):
        ev.use_raytracing = True
        ev.ray_tracing_method = "SCREEN"
        ro = ev.ray_tracing_options
        ro.resolution_scale = "2"
        ro.screen_trace_quality = 0.5
        ro.trace_max_roughness = 0.6
        ro.use_denoise = True
    if hasattr(ev, "use_fast_gi"):
        ev.use_fast_gi = True
        ev.fast_gi_method = "GLOBAL_ILLUMINATION"
        ev.fast_gi_distance = 3.0         # AO / contact darkening radius in metres
        ev.fast_gi_quality = 0.5
        ev.fast_gi_ray_count = 2
        ev.fast_gi_step_count = 8
        ev.fast_gi_thickness_near = 0.25
    # motion blur 0.3
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.3
    # colour management
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = "AgX - Medium High Contrast"
    except TypeError:
        vs.look = "Medium High Contrast"
    vs.exposure = 0.0
    vs.gamma = 1.0
    scene.display_settings.display_device = "sRGB"
    log("render: %s, 1080x1920 @%dfps, frames %d-%d, AgX %s" % (r.engine, FPS, F_START, F_END, vs.look))


# ----------------------------------------------------------------------------
# 6. layered outdoor depth (new BG_* objects only)
# ----------------------------------------------------------------------------
def make_mat(name, color, rough=0.9, bump=0.2, scale=8.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    set_in(bsdf, ["Specular IOR Level", "Specular"], 0.2)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 8
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def ridge_mesh(name, y, width, base_z, amp, seg, seed, depth=14.0):
    """A hill ridge strip: noisy skyline, closed at the bottom, with some depth."""
    rnd = random.Random(seed)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    phase = [rnd.uniform(0, 6.28) for _ in range(4)]
    top_f, top_b, bot_f, bot_b = [], [], [], []
    for i in range(seg + 1):
        t = i / seg
        x = (t - 0.5) * width
        h = (math.sin(t * 9 + phase[0]) * 0.5 + math.sin(t * 23 + phase[1]) * 0.28 +
             math.sin(t * 51 + phase[2]) * 0.12 + 0.6)
        z = base_z + amp * max(0.05, h)
        top_f.append(bm.verts.new((x, y, z)))
        top_b.append(bm.verts.new((x, y + depth, z)))
        bot_f.append(bm.verts.new((x, y, base_z - 6)))
        bot_b.append(bm.verts.new((x, y + depth, base_z - 6)))
    for i in range(seg):
        bm.faces.new((top_f[i], top_f[i + 1], top_b[i + 1], top_b[i]))   # top
        bm.faces.new((bot_f[i], bot_f[i + 1], top_f[i + 1], top_f[i]))   # front
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def run_depth_layers():
    # one big far ground so the horizon is never an empty void
    me = bpy.data.meshes.new("BG_FarGround")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=1.0)
    for v_ in bm.verts:
        v_.co.x *= 260.0
        v_.co.y *= 220.0
    bm.to_mesh(me)
    bm.free()
    ground = bpy.data.objects.new("BG_FarGround", me)
    scene.collection.objects.link(ground)
    ground.location = (0, 120, -0.30)
    grass = bpy.data.materials.get("PBR_Grass")
    # reuse the (already enhanced) project grass so the ground reads as the same lawn
    ground.data.materials.append(grass)

    # three ridge layers, nearer = deeper green, farther = lighter & bluer (aerial perspective)
    layers = [
        ("BG_Hills_Near", 48.0, 330, 0.0, 16.0, (0.16, 0.30, 0.22, 1), 101),
        ("BG_Hills_Mid", 85.0, 380, 0.0, 26.0, (0.30, 0.46, 0.40, 1), 202),
        ("BG_Hills_Far", 130.0, 430, 0.0, 36.0, (0.52, 0.66, 0.70, 1), 303),
    ]
    for name, y, wdt, bz, amp, col, seed in layers:
        o = ridge_mesh(name, y, wdt, bz, amp, 90, seed)
        m = make_mat("CINE_" + name, col, rough=1.0, bump=0.15, scale=3.0)
        o.data.materials.append(m)
    # paved walkway = leading lines toward the podiums, real-metre geometry
    me = bpy.data.meshes.new("BG_Walkway")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v_ in bm.verts:
        v_.co.x *= 7.0
        v_.co.y *= 48.0
        v_.co.z *= 0.26
    bm.to_mesh(me)
    bm.free()
    walk = bpy.data.objects.new("BG_Walkway", me)
    scene.collection.objects.link(walk)
    walk.location = (0, -37.0, -0.17)
    walk.data.materials.append(bpy.data.materials.get("PBR_Concrete"))
    bv = walk.modifiers.new("CINE_Bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method, bv.angle_limit = 0.04, 2, "ANGLE", math.radians(35)

    # planters / bushes lining the walkway and the plaza corners (blurred by DOF in wide shots)
    bush_mat = bpy.data.materials.get("PBR_Leaves")
    rnd = random.Random(11)
    spots = [(-5.0, -17.0, 1.1), (5.0, -17.5, 1.1), (-5.2, -24.0, 1.2), (5.2, -24.5, 1.2),
             (-5.4, -32.0, 1.3), (5.4, -32.5, 1.3), (-12.5, -9.0, 1.6), (12.8, -9.5, 1.6),
             (-15.0, -15.0, 1.9), (15.0, -14.0, 1.9)]
    for i, (bx, by, br) in enumerate(spots):
        for j in range(3):
            me = bpy.data.meshes.new("BG_Bush_%d_%d" % (i, j))
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            bm.to_mesh(me)
            bm.free()
            for p_ in me.polygons:
                p_.use_smooth = True
            o = bpy.data.objects.new("BG_Bush_%d_%d" % (i, j), me)
            scene.collection.objects.link(o)
            o.location = (bx + rnd.uniform(-0.8, 0.8) * br, by + rnd.uniform(-0.6, 0.6) * br,
                          br * rnd.uniform(0.35, 0.7))
            o.scale = (br * rnd.uniform(0.7, 1.0), br * rnd.uniform(0.7, 1.0), br * rnd.uniform(0.6, 0.9))
            o.data.materials.append(bush_mat)
    log("depth layers: far ground + 3 aerial-perspective hill ridges + foreground bushes (new BG_* objects)")


# ----------------------------------------------------------------------------
# 7. environmental motion
# ----------------------------------------------------------------------------
def run_motion():
    # tree canopy sway: tiny rotation + scale breathing, phase-offset per canopy
    leaves = [o for o in bpy.data.objects if o.name.startswith("Tree_Leaf_")]
    for i, o in enumerate(leaves):
        ph = random.uniform(0, 6.28)
        base_rot = o.rotation_euler.copy()
        base_scale = o.scale.copy()
        sway = 0.025 + 0.012 * random.random()
        for f in range(F_START, F_END + 1, 12):
            t = (f - F_START) / FPS
            o.rotation_euler = (base_rot.x + sway * math.sin(t * 1.7 + ph),
                                base_rot.y + sway * 0.7 * math.sin(t * 1.3 + ph * 1.7),
                                base_rot.z + sway * 0.5 * math.sin(t * 1.1 + ph * 0.5))
            k = 1.0 + 0.012 * math.sin(t * 2.1 + ph)
            o.scale = (base_scale.x * k, base_scale.y * k, base_scale.z * k)
            o.keyframe_insert("rotation_euler", frame=f)
            o.keyframe_insert("scale", frame=f)
        o.rotation_euler = base_rot
        o.scale = base_scale
    log("tree canopy sway on %d leaf clusters (phase-offset, 12-frame keys)" % len(leaves))

    # drifting leaves: small new planes, curved falling paths
    leaf_mat = make_mat("CINE_DriftLeaf", (0.42, 0.62, 0.20, 1), rough=0.6, bump=0.1, scale=30)
    bsdf = principled(leaf_mat)
    set_in(bsdf, ["Subsurface Weight", "Subsurface"], 0.0)
    coll = bpy.data.collections.new("CINE_DriftLeaves")
    scene.collection.children.link(coll)
    n = 28
    for i in range(n):
        me = bpy.data.meshes.new("LEAF_%02d" % i)
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((0, -0.09, 0), (0.05, 0, 0), (0, 0.11, 0), (-0.05, 0, 0))]
        bm.faces.new(v)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(leaf_mat)
        o = bpy.data.objects.new("LEAF_%02d" % i, me)
        coll.objects.link(o)
        # start somewhere around the trees / plaza, drift left->right with the breeze
        x0 = random.uniform(-16, 8)
        y0 = random.uniform(-6, 12)
        z0 = random.uniform(6, 13)
        drift = random.uniform(9, 18)
        fall = random.uniform(6, 11)
        ph = random.uniform(0, 6.28)
        spin = random.uniform(1.5, 3.5)
        t_off = random.uniform(0, 1.0)
        for f in range(F_START, F_END + 1, 6):
            t = (f - F_START) / (F_END - F_START)
            o.location = (x0 + drift * t + 0.5 * math.sin(t * 14 + ph),
                          y0 + 0.8 * math.sin(t * 9 + ph * 0.7),
                          z0 - fall * t + 0.35 * math.sin(t * 17 + ph))
            tt = (f - F_START) / FPS
            o.rotation_euler = (tt * spin + ph, 0.6 * math.sin(tt * 3 + ph), tt * spin * 0.6)
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
    log("%d drifting leaves added (LEAF_*, collection CINE_DriftLeaves)" % n)


# ----------------------------------------------------------------------------
# 8. character performance: sequence existing actions via the existing NLA tracks
# ----------------------------------------------------------------------------
CHARS = ["hrd", "mahasiswa_hoodie", "rektor", "ibu_ibu", "mahasiswi_hijab", "mahasiswa_kemeja"]

# per-character timeline: list of (action name, start frame). Idle fills the gaps.
PERF = {
    "hrd": [("Talk_Natural", 100), ("Present_Gesture", 150), ("Talk_Natural", 205), ("Celebrate_Emotion", 452)],
    "mahasiswa_hoodie": [("Wave_Interaction", 250), ("Celebrate_Emotion", 458)],
    "rektor": [("Present_Gesture", 352), ("Celebrate_Emotion", 462)],
    "ibu_ibu": [("Talk_Natural", 228), ("Celebrate_Emotion", 466)],
    "mahasiswi_hijab": [("Talk_Natural", 296), ("Celebrate_Emotion", 470)],
    "mahasiswa_kemeja": [("Wave_Interaction", 380), ("Celebrate_Emotion", 474)],
}


def run_performance():
    for ci, c in enumerate(CHARS):
        arm = obj(c + "_SmoothRig")
        ad = arm.animation_data
        ad.action = None  # NLA drives the pose; the original actions stay untouched
        tracks = {t.name: t for t in ad.nla_tracks}
        for t in ad.nla_tracks:
            t.mute = True
            for st in t.strips:
                st.mute = True
        # looping idle for the whole clip, phase shifted per character
        idle = tracks["Idle_Smooth"]
        st = idle.strips[0]
        length = st.action_frame_end - st.action_frame_start
        st.mute = False
        st.extrapolation = "HOLD"
        st.frame_end = F_END + 1
        st.frame_start = F_START - 7 * ci
        st.repeat = max(1.0, math.ceil((F_END - st.frame_start) / max(length, 1)) + 1)
        st.blend_in = 0
        idle.mute = False
        # timed overlays
        for action, start in PERF[c]:
            start = F_START + int(round((start - F_START) * PERF_SCALE))
            tr = tracks[action]
            s = tr.strips[0]
            alen = s.action_frame_end - s.action_frame_start
            end_limit = F_END if action == "Celebrate_Emotion" else None
            s.mute = False
            s.extrapolation = "NOTHING"
            s.blend_type = "REPLACE"
            s.frame_end = start + alen + 1
            s.frame_start = start
            if action == "Celebrate_Emotion":
                s.repeat = max(1.0, math.ceil((F_END - start) / max(alen, 1)))
                s.frame_end = min(s.frame_end, F_END + 1) if s.frame_end > F_END + 1 else s.frame_end
            s.blend_in = 8
            s.blend_out = 8
            s.use_auto_blend = False
            tr.mute = False
    log("characters: Idle_Smooth loop + timed Talk/Present/Wave/Celebrate via existing NLA tracks")


# ----------------------------------------------------------------------------
# 9. cameras: shots, smooth moves, DOF, safe-area report
# ----------------------------------------------------------------------------
def ensure_empty(name, loc):
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, None)
        o.empty_display_type = "PLAIN_AXES"
        o.empty_display_size = 0.4
        scene.collection.objects.link(o)
    o.location = loc
    return o


def smooth(fc_owner_list):
    for o in fc_owner_list:
        ad = o.animation_data
        if not ad or not ad.action:
            continue
        for fc in iter_fcurves(ad.action, o):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):  # smootherstep
    return t * t * t * (t * (t * 6 - 15) + 10)


def v3(a, b, t):
    return Vector((lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)))


def orbit(pivot, radius, az0, az1, t, z0, z1):
    """az measured from -Y axis; positive = camera moves toward -X (camera-left)."""
    az = math.radians(lerp(az0, az1, t))
    return Vector((pivot[0] - radius * math.sin(az), pivot[1] - radius * math.cos(az), lerp(z0, z1, t)))


# ---- per-shot definitions. each returns (camera position, aim point) for t in [0,1]
def shot1(t):   # establishing, 30 mm: slow push-in
    e = ease(t)
    return v3((-0.8, -47.0, 2.6), (0.4, -40.5, 3.2), e), v3((0.0, 3.0, 6.2), (0.0, 2.0, 6.0), e)


def shot2(t):   # hero low angle, 38 mm: dolly in + tiny drift right
    e = ease(t)
    return v3((1.9, -11.6, 5.5), (0.9, -8.9, 5.9), e), v3((0.0, 0.3, 6.6), (0.0, 0.3, 7.0), e)


def shot3(t):   # orbit left, 34 mm around the left-hand pair
    e = ease(t)
    pivot = (-5.2, 2.0, 6.2)
    return orbit(pivot, 14.5, 12, 36, e, 4.6, 5.6), v3((-5.2, 2.0, 6.0), (-4.2, 2.0, 6.3), e)


def shot4(t):   # orbit right, 34 mm around the right-hand pair
    e = ease(t)
    pivot = (6.8, 3.4, 6.2)
    return orbit(pivot, 15.0, -6, -24, e, 4.6, 5.8), v3((6.8, 3.0, 6.0), (6.2, 3.0, 6.3), e)


def shot5(t):   # elevated group, 32 mm: slow crane + push
    e = ease(t)
    return v3((-2.8, -48.0, 17.5), (2.2, -44.0, 19.0), e), v3((0.0, 1.6, 4.4), (0.0, 1.6, 4.7), e)


SHOT_FN = {
    "CAM_01_ESTABLISHING": (shot1, 30.0, 4.5),
    "CAM_02_HERO_LOW": (shot2, 38.0, 3.2),
    "CAM_03_ORBIT_LEFT": (shot3, 34.0, 3.6),
    "CAM_04_ORBIT_RIGHT": (shot4, 34.0, 3.6),
    "CAM_05_GROUP_HIGH": (shot5, 32.0, 4.2),
}


def run_cameras():
    # clear old camera markers
    for m in list(scene.timeline_markers):
        scene.timeline_markers.remove(m)
    for cam_name, f0, f1 in SHOTS:
        if cam_name in BASE and bpy.data.objects.get(cam_name) is None:
            src = obj(BASE[cam_name])
            cam = src.copy()
            cam.data = src.data.copy()
            cam.name = cam_name
            cam.data.name = cam_name
            cam.animation_data_clear()
            for c_ in list(cam.constraints):
                cam.constraints.remove(c_)
            for col in src.users_collection:
                col.objects.link(cam)
        cam = obj(cam_name)
        fn, lens, fstop = SHOT_FN[BASE.get(cam_name, cam_name)]
        cd = cam.data
        cd.lens = lens
        cd.sensor_fit = "AUTO"
        cd.clip_start, cd.clip_end = 0.1, 500.0
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 0
        # aim empty doubles as the DOF focus target and keeps the horizon level
        aim = ensure_empty("AIM_" + cam_name[4:], fn(0.0)[1])
        cd.dof.focus_object = aim
        # remove any previous constraint of ours, then Track-To the aim
        for c in list(cam.constraints):
            if c.name == "CINE_TrackAim":
                cam.constraints.remove(c)
        con = cam.constraints.new("TRACK_TO")
        con.name = "CINE_TrackAim"
        con.target = aim
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
        # keys: every 5 frames, bezier-smoothed
        # (original CAM_02_HERO_LOWAction is left in the file untouched, just no longer assigned)
        if cam.animation_data:
            if cam.animation_data.action:
                cam.animation_data.action.use_fake_user = True   # keep the original action in the file
            cam.animation_data.action = None
        step = 5
        frames = list(range(f0, f1 + 1, step))
        if frames[-1] != f1:
            frames.append(f1)
        for f in frames:
            t = (f - f0) / max(1, (f1 - f0))
            pos, tgt = fn(t)
            cam.location = pos
            aim.location = tgt
            cam.keyframe_insert("location", frame=f)
            aim.keyframe_insert("location", frame=f)
        smooth([cam, aim])
        mk = scene.timeline_markers.new("SHOT_" + cam_name[4:], frame=f0)
        mk.camera = cam
    scene.camera = obj(SHOTS[0][0])
    log("cameras: %d shots," % len(SHOTS) + " 30-38 mm, f/3.2-4.5, Track-To aim empties (AIM_*), bezier-smoothed, camera cuts bound to markers")


# ---- safe-area audit ------------------------------------------------------
def safe_area_audit():
    from bpy_extras.object_utils import world_to_camera_view
    pts = {
        "hero_head": obj("TOP_SURABAYA"),
    }
    names = {
        "CAM_01_ESTABLISHING": ["CARD_SURABAYA", "CARD_GRESIK", "CARD_SIDOARJO", "CARD_LAMONGAN", "CARD_MOJOKERTO", "CARD_BANGKALAN"],
        "CAM_02_HERO_LOW": ["CARD_SURABAYA"],
        "CAM_03_ORBIT_LEFT": ["CARD_GRESIK"],
        "CAM_04_ORBIT_RIGHT": ["CARD_SIDOARJO"],
        "CAM_05_GROUP_HIGH": ["CARD_SURABAYA", "CARD_GRESIK", "CARD_SIDOARJO", "CARD_LAMONGAN", "CARD_MOJOKERTO", "CARD_BANGKALAN"],
    }
    head_of = {"hrd": "ANCHOR_hrd", "mahasiswa_hoodie": "ANCHOR_mahasiswa_hoodie", "rektor": "ANCHOR_rektor",
               "ibu_ibu": "ANCHOR_ibu_ibu", "mahasiswi_hijab": "ANCHOR_mahasiswi_hijab",
               "mahasiswa_kemeja": "ANCHOR_mahasiswa_kemeja"}
    char_for_shot = {
        "CAM_01_ESTABLISHING": list(head_of), "CAM_02_HERO_LOW": ["hrd"],
        "CAM_03_ORBIT_LEFT": ["mahasiswa_hoodie"], "CAM_04_ORBIT_RIGHT": ["rektor"],
        "CAM_05_GROUP_HIGH": list(head_of),
    }
    lines = []
    worst = 0
    for cam_name, f0, f1 in SHOTS:
        cam = obj(cam_name)
        bname = BASE.get(cam_name, cam_name)
        for f in (f0, (f0 + f1) // 2, f1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            bad = []
            for cn in names[bname]:
                co = obj(cn)
                for corner in co.bound_box:
                    p = co.matrix_world @ Vector(corner)
                    x, y, z = world_to_camera_view(scene, cam, p)
                    if not (0.07 <= x <= 0.93 and 0.07 <= y <= 0.99) or z < 0:
                        bad.append((cn, round(x, 2), round(y, 2)))
                        break
            for ch in char_for_shot[bname]:
                a = obj(head_of[ch]).matrix_world.translation
                for dz in (0.0, 2.9):   # feet and head
                    p = Vector((a.x, a.y, a.z + dz))
                    x, y, z = world_to_camera_view(scene, cam, p)
                    if not (0.07 <= x <= 0.93 and 0.19 <= y <= 0.97) or z < 0:
                        bad.append((ch + ("_head" if dz else "_feet"), round(x, 2), round(y, 2)))
            lines.append("%s f%03d  %s" % (cam_name, f, "OK" if not bad else "OUTSIDE: " + str(bad)))
            worst += len(bad)
    scene.frame_set(F_START)
    return lines, worst


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    run_render_settings()
    run_materials()
    run_bevels()
    run_world()
    run_lighting()
    run_depth_layers()
    run_motion()
    run_performance()
    run_cameras()
    lines, worst = safe_area_audit()
    for l in lines:
        log("AUDIT " + l)
    log("AUDIT outside-count: %d" % worst)
    if OUT:
        bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
        log("saved " + OUT)
    return report


main()
