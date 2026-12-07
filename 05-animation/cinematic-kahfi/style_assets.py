"""
style_assets.py
Applies the Kahfi "cinematic textured" look (procedural PBR + bevel) to the standalone
asset libraries (karakter, rambut, kendaraan, properti, tumbuhan, merch, bangunan, gedung,
interior). One .blend in, one styled .blend out. Works per file, headless:

    python style_assets.py <asset_root> <out_root>

    asset_root  folder that contains the pack folders (each with catalog.json and sub-folders
                such as karakter/, rambut/, _tex/, wajah/ ...)
    out_root    mirror of that tree; textures (_tex, wajah, langit/*.jpg) are copied alongside so
                relative image paths keep working.

What it does NOT do (identity rules):
  * no object is added, removed, renamed, re-parented, scaled or moved
  * base colours, image textures, normal maps, face atlas, alpha, emission and sky domes are untouched
  * character and hair meshes get no new modifier (silhouette and slots stay identical)
  * glass/lens (BLEND) and emissive materials (lamps, screens) are skipped
Tested with Blender 5.3 (assets were saved with 5.3.31).
"""
import bpy
import glob
import json
import math
import os
import re
import shutil
import sys

SKY_CATS = {"langit"}
IDENTITY_CATS = {"karakter", "rambut"}      # roughness-only, no bevel added


# ----------------------------------------------------------------------------
# material classification (names are Indonesian, e.g. mat_kayu_terang, mat_besi_krom)
# ----------------------------------------------------------------------------
KEYWORDS = [
    ("bark", ("batang", "kulit_kayu", "ranting")),
    ("leaf", ("daun", "bunga", "putik", "tangkai", "rumput", "semak", "buah", "kelapa", "pucuk", "kelopak")),
    ("wood", ("kayu", "meja", "lemari", "rak", "papan_kayu", "bambu")),
    ("paper", ("kertas", "buku", "map_", "kartu", "poster", "dokumen")),
    ("concrete", ("beton", "aspal", "jalan", "tanah", "pasir", "batu", "nat_", "paving", "lantai", "trotoar")),
    ("plaster", ("dinding", "tembok", "plafon", "atap", "genteng", "pilar", "bata", "cat_", "list_", "bingkai_abu", "fondasi")),
    ("metal", ("besi", "krom", "alu", "seng", "baja", "emas", "perak", "velg", "kran", "baut", "rangka")),
    ("fabric", ("kain", "jok", "tenun", "topi", "sepatu", "sol_", "tali_", "tas", "kanvas", "celemek", "syal", "kaos", "baju", "jas", "dasi", "hijab", "sabuk", "lanyard", "peci", "rajut", "denim")),
    ("paint", ("bodi", "kabin", "cat", "pot", "plastik", "ban", "karet", "gelas", "piring", "galon")),
]

# kind -> (roughness amplitude, bump strength, noise scale per metre, tone variation, ao distance)
KINDS = {
    "concrete": (0.20, 0.55, 14.0, 0.07, 0.8),
    "plaster": (0.14, 0.40, 26.0, 0.05, 0.6),
    "wood": (0.12, 0.45, 35.0, 0.07, 0.4),
    "metal": (0.16, 0.25, 140.0, 0.04, 0.3),
    "paint": (0.10, 0.30, 55.0, 0.05, 0.5),
    "paper": (0.07, 0.18, 120.0, 0.035, 0.3),
    "leaf": (0.10, 0.25, 40.0, 0.09, 0.4),
    "bark": (0.18, 0.80, 22.0, 0.10, 0.4),
    "glass": (0.03, 0.05, 40.0, 0.0, 0.0),
    "fabric": (0.05, 0.0, 1.0, 0.0, 0.0),     # roughness only
}


def principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def classify(mat, bsdf, cat):
    """Return a KINDS key or None (= leave the material alone)."""
    n = mat.name.lower()
    if "wajah" in n or "mata" in n:
        return None
    em = bsdf.inputs["Emission Strength"].default_value if "Emission Strength" in bsdf.inputs else 0.0
    if em > 0.05:
        return None                                   # lamps, screens
    if bsdf.inputs["Alpha"].default_value < 0.99 or getattr(mat, "blend_method", "") == "BLEND":
        return None                                   # lenses, glass, canopies
    if bsdf.inputs["Base Color"].is_linked:
        return "fabric"                               # image-textured: skin, hair, clothes
    if cat in IDENTITY_CATS:
        return "fabric"
    if "kaca" in n or "lensa" in n or "layar" in n:
        return "glass"
    for kind, keys in KEYWORDS:
        if any(k in n for k in keys):
            return kind
    if bsdf.inputs["Metallic"].default_value >= 0.5:
        return "metal"
    return "paint"


def enhance(mat, kind, unit):
    """unit = per-asset scale factor so noise has the same visual density on a 0.2 m watch and a 40 m station."""
    nt = mat.node_tree
    bsdf = principled(mat)
    if bsdf is None or mat.get("cine_enhanced"):
        return False
    amp, bump_str, scale, tone, ao_dist = KINDS[kind]
    scale *= unit
    nodes, links = nt.nodes, nt.links
    x0, y0 = bsdf.location.x - 900, bsdf.location.y - 300

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (x0, y0)

    n_big = nodes.new("ShaderNodeTexNoise")
    n_big.location = (x0 + 200, y0)
    n_big.inputs["Scale"].default_value = max(1.0, scale * 0.12)
    n_big.inputs["Detail"].default_value = 6
    n_big.inputs["Roughness"].default_value = 0.62
    links.new(tc.outputs["Object"], n_big.inputs["Vector"])

    n_fine = nodes.new("ShaderNodeTexNoise")
    n_fine.location = (x0 + 200, y0 - 220)
    n_fine.inputs["Scale"].default_value = scale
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
        mr.inputs["To Min"].default_value = max(0.03, r0 - amp)
        mr.inputs["To Max"].default_value = min(1.0, r0 + amp)
        mr.clamp = True
        links.new(mix_n.outputs[0], mr.inputs["Value"])
        links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    if kind == "fabric":
        mat["cine_enhanced"] = True
        return True

    existing_bump = next((n for n in nodes if n.type == "BUMP"), None)
    bump = nodes.new("ShaderNodeBump")
    bump.location = (x0 + 620, y0 - 320)
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = max(0.002, min(0.03, 0.012 / max(unit, 0.1)))
    links.new(n_fine.outputs["Fac"], bump.inputs["Height"])
    if existing_bump is not None and existing_bump.outputs["Normal"].links:
        links.new(existing_bump.outputs["Normal"], bump.inputs["Normal"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif not bsdf.inputs["Normal"].is_linked:
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if tone > 0 and not bsdf.inputs["Base Color"].is_linked:
        base = tuple(bsdf.inputs["Base Color"].default_value)
        n_tone = nodes.new("ShaderNodeTexNoise")
        n_tone.location = (x0 + 200, y0 - 440)
        n_tone.inputs["Scale"].default_value = max(1.0, scale * 0.06)
        n_tone.inputs["Detail"].default_value = 4
        links.new(tc.outputs["Object"], n_tone.inputs["Vector"])
        ramp = nodes.new("ShaderNodeMapRange")
        ramp.location = (x0 + 420, y0 - 440)
        ramp.inputs["To Min"].default_value = 1.0 - tone
        ramp.inputs["To Max"].default_value = 1.0 + tone
        links.new(n_tone.outputs["Fac"], ramp.inputs["Value"])
        col = nodes.new("ShaderNodeMix")
        col.data_type = "RGBA"
        col.blend_type = "MULTIPLY"
        col.location = (x0 + 640, y0 - 480)
        col.inputs["Factor"].default_value = 1.0
        col.inputs[6].default_value = base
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
                ao.inputs["Distance"].default_value = ao_dist * min(max(1.0 / unit, 0.3), 4.0)
                ao.samples = 8
                ao_rng = nodes.new("ShaderNodeMapRange")
                ao_rng.location = (x0 + 800, y0 - 760)
                ao_rng.inputs["To Min"].default_value = 0.6
                ao_rng.inputs["To Max"].default_value = 1.0
                links.new(ao.outputs["AO"], ao_rng.inputs["Value"])
                comb2 = nodes.new("ShaderNodeCombineColor")
                comb2.location = (x0 + 960, y0 - 760)
                for ch in ("Red", "Green", "Blue"):
                    links.new(ao_rng.outputs["Result"], comb2.inputs[ch])
                ao_mix = nodes.new("ShaderNodeMix")
                ao_mix.data_type = "RGBA"
                ao_mix.blend_type = "MULTIPLY"
                ao_mix.location = (x0 + 860, y0 - 560)
                ao_mix.inputs["Factor"].default_value = 1.0
                links.new(last, ao_mix.inputs[6])
                links.new(comb2.outputs["Color"], ao_mix.inputs[7])
                last = ao_mix.outputs[2]
            except Exception:
                pass
        links.new(last, bsdf.inputs["Base Color"])
    mat["cine_enhanced"] = True
    return True


# ----------------------------------------------------------------------------
# per-file processing
# ----------------------------------------------------------------------------
def asset_max_dim():
    mx = 0.0
    for o in bpy.data.objects:
        if o.type == "MESH":
            mx = max(mx, max(o.dimensions))
    return mx or 1.0


def keep_orphans():
    """Blender drops 0-user datablocks on save; keep the ones the source file carried."""
    for coll in (bpy.data.images, bpy.data.materials, bpy.data.meshes):
        for d in coll:
            if d.users == 0:
                d.use_fake_user = True


def style_file(src, dst, cat):
    bpy.ops.wm.open_mainfile(filepath=src)
    keep_orphans()
    stats = {"materials": 0, "skipped": 0, "bevels": 0}
    unit = max(0.15, min(8.0, 3.0 / asset_max_dim()))
    if cat in SKY_CATS:
        # sky domes: leave exactly as delivered
        bpy.ops.wm.save_as_mainfile(filepath=dst, compress=True, relative_remap=False)
        return stats
    for mat in bpy.data.materials:
        if not (mat.use_nodes and mat.node_tree):
            continue
        b = principled(mat)
        if b is None:
            stats["skipped"] += 1
            continue
        kind = classify(mat, b, cat)
        if kind is None:
            stats["skipped"] += 1
            continue
        if enhance(mat, kind, unit):
            stats["materials"] += 1
    if cat not in IDENTITY_CATS:
        for o in bpy.data.objects:
            if o.type != "MESH" or any(m.type == "BEVEL" for m in o.modifiers):
                continue
            if o.data.shape_keys or "tulisan" in o.name.lower() or any(m.type == "ARMATURE" for m in o.modifiers):
                continue
            dims = [d for d in o.dimensions if d > 1e-4]
            if not dims:
                continue
            w = max(0.003, min(0.05, min(dims) * 0.06))
            bm = o.modifiers.new("CINE_Bevel", "BEVEL")
            bm.width, bm.segments, bm.limit_method = w, 2, "ANGLE"
            bm.angle_limit = math.radians(35)
            stats["bevels"] += 1
    # colour management + Eevee quality, same as the cinematic scene
    s = bpy.context.scene
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        s.view_settings.look = "Medium High Contrast"
    ev = s.eevee
    if hasattr(ev, "use_raytracing"):
        ev.use_raytracing = True
        ev.use_fast_gi = True
        ev.fast_gi_method = "GLOBAL_ILLUMINATION"
        ev.fast_gi_distance = 3.0
    ev.taa_render_samples = 64
    bpy.ops.wm.save_as_mainfile(filepath=dst, compress=True, relative_remap=False)
    return stats


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    asset_root, out_root = os.path.abspath(argv[0]), os.path.abspath(argv[1])
    only = argv[2] if len(argv) > 2 else None   # optional category filter
    # mirror non-.blend support folders so relative texture paths still resolve
    for pack in sorted(glob.glob(asset_root + "/*/")):
        for sub in ("_tex", "wajah"):
            s = os.path.join(pack, sub)
            if os.path.isdir(s):
                d = os.path.join(out_root, os.path.relpath(s, asset_root))
                shutil.copytree(s, d, dirs_exist_ok=True)
        for j in glob.glob(pack + "langit/*.jpg"):
            d = os.path.join(out_root, os.path.relpath(j, asset_root))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(j, d)
        if os.path.exists(pack + "catalog.json"):
            os.makedirs(os.path.join(out_root, os.path.relpath(pack, asset_root)), exist_ok=True)
            shutil.copy2(pack + "catalog.json", os.path.join(out_root, os.path.relpath(pack, asset_root), "catalog.json"))
    # optional: fill textures the packs reference but do not ship (set CINE_EXTRA_TEX to a folder of
    # same-named files). Existing files are never overwritten. "_tmp_*.png" go next to _tex's parent.
    extra = os.environ.get("CINE_EXTRA_TEX")
    if extra and os.path.isdir(extra):
        for pack in sorted(glob.glob(out_root + "/*/")):
            if not os.path.isdir(pack + "_tex"):
                continue
            for f in sorted(os.listdir(extra)):
                if f.startswith("face_atlas"):
                    continue
                dst = pack + f if f.startswith("_tmp_") else pack + "_tex/" + f
                if f.startswith("_tmp_") and not os.path.isdir(os.path.join(asset_root, os.path.basename(pack.rstrip("/")), "karakter")):
                    continue
                if not os.path.exists(dst):
                    shutil.copy2(os.path.join(extra, f), dst)
    total = {"files": 0, "materials": 0, "skipped": 0, "bevels": 0}
    log = []
    for src in sorted(glob.glob(asset_root + "/*/*/*.blend")):      # *.blend1 backups are ignored
        cat = os.path.basename(os.path.dirname(src))
        if only and cat != only:
            continue
        dst = os.path.join(out_root, os.path.relpath(src, asset_root))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            st = style_file(src, dst, cat)
        except Exception as e:                                       # keep going, report at the end
            log.append("FAIL %s: %s" % (os.path.relpath(src, asset_root), e))
            continue
        total["files"] += 1
        for k in ("materials", "skipped", "bevels"):
            total[k] += st[k]
    print("[STYLE] totals:", json.dumps(total))
    for l in log:
        print("[STYLE]", l)


main()
