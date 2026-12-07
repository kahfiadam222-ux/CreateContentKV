"""
Overlay 2D (subtitle, kartu data, watermark, outro) untuk video VO "Kahfi Kerja Surabaya".
Hasil: video RGBA 1080x1920 @30fps berisi alpha (ProRes 4444 / qtrle), siap ditumpuk di atas render Blender.

Pakai:  python render_overlay.py timing.json overlay.mov [frame_mulai frame_akhir]
Semua angka diambil dari naskah VO (BPS Agustus 2025 dan UMK), tidak ada data tambahan.
"""
import sys, json, math, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
VO_END = 70.191
OUTRO = 3.0
TOTAL = int(round((VO_END + OUTRO) * FPS))
FD = "/usr/share/fonts/opentype/inter/"
def F(name, size): return ImageFont.truetype(FD + name, size)
BOLD, XB, BLK, MED = "Inter-Bold.otf", "Inter-ExtraBold.otf", "Inter-Black.otf", "Inter-Medium.otf"

AMBER = (255, 184, 107)
BLUE = (122, 176, 255)
WHITE = (255, 255, 255)
INK = (9, 14, 24)

timing = json.load(open(sys.argv[1]))
CUES = timing["cues"]

# ---------------------------------------------------------------- data (dari naskah)
TPT = [("Sidoarjo", 5.75, 28.94), ("Gresik", 5.47, 31.09), ("Bangkalan", 5.31, 31.99),
       ("Surabaya", 4.84, 16.38), ("Lamongan", 4.29, 33.55), ("Kab. Mojokerto", 3.49, 35.65)]
# UMK (juta rupiah): label persis seperti diucapkan
UMK = [("Surabaya", 5.29, "≈ 5,29 jt", 47.73), ("Gresik", 5.19, "> 5,19 jt", 49.96),
       ("Sidoarjo", 5.19, "> 5,19 jt", 49.96), ("Lamongan", 3.2, "≈ 3,2 jt", 52.65),
       ("Bangkalan", 2.55, "2,55 jt", 54.36)]

def fmt(x, d=2): return ("%.*f" % (d, x)).replace(".", ",")
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(t): t = clamp(t); return 1 - (1 - t) ** 3
def appear(t, t0, dur=0.35): return ease((t - t0) / dur)
def fade_window(t, a, b, d=0.3): return clamp(min((t - a) / d, (b - t) / d))

def shadow_text(img, xy, text, font, fill, anchor="mm", stroke=0, alpha=1.0, shadow=True):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        sl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sl).text((xy[0], xy[1] + 4), text, font=font, fill=(0, 0, 0, int(150 * alpha)), anchor=anchor,
                                stroke_width=stroke)
        sl = sl.filter(ImageFilter.GaussianBlur(6))
        img.alpha_composite(sl)
    d.text(xy, text, font=font, fill=fill + (int(255 * alpha),), anchor=anchor, stroke_width=stroke,
           stroke_fill=(0, 0, 0, int(230 * alpha)))
    img.alpha_composite(layer)

def panel(img, box, alpha=0.62, radius=44, a_mul=1.0):
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, fill=INK + (int(255 * alpha * a_mul),),
                                            outline=(255, 255, 255, int(46 * a_mul)), width=2)
    img.alpha_composite(layer)

def wrap(text, font, maxw, draw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

_probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
SUBF = F(XB, 64)

def subtitle(img, t):
    cue = next((c for c in CUES if c["start"] <= t < c["end"]), None)
    if not cue or t >= VO_END: return
    a = clamp((t - cue["start"]) / 0.12) * clamp((cue["end"] - t) / 0.08 + 0.2)
    lines = wrap(cue["text"], SUBF, 900, _probe)
    lh = 80
    y0 = 1440 - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        y = y0 + i * lh
        # kata berangka diwarnai amber
        words = ln.split(" ")
        total = _probe.textlength(ln, font=SUBF)
        x = W / 2 - total / 2
        for k, wd in enumerate(words):
            piece = wd + (" " if k < len(words) - 1 else "")
            col = AMBER if any(ch.isdigit() for ch in wd) else WHITE
            shadow_text(img, (x, y), piece, SUBF, col, anchor="lm", stroke=7, alpha=a)
            x += _probe.textlength(piece, font=SUBF)

def watermark(img, t):
    if t >= VO_END: return
    shadow_text(img, (W / 2, 1712), "kv1media", F(BOLD, 36), WHITE, stroke=0, alpha=0.78)

# ---------------------------------------------------------------- panel data
PX0, PX1 = 60, 1020

def name_tag(img, t):
    a = fade_window(t, 1.55, 10.19)
    if a <= 0: return
    box = (60, 200, 1020, 330)
    panel(img, box, a_mul=a)
    shadow_text(img, (100, 247), "KAHFI", F(BLK, 44), AMBER, anchor="lm", alpha=a, shadow=False)
    shadow_text(img, (100, 297), "Fresh graduate dari Sidoarjo", F(MED, 34), WHITE, anchor="lm", alpha=a, shadow=False)

def panel_single(img, t):
    a = fade_window(t, 12.82, 24.23)
    if a <= 0: return
    box = (60, 170, 1020, 900)
    panel(img, box, a_mul=a)
    shadow_text(img, (100, 225), "TINGKAT PENGANGGURAN TERBUKA", F(BOLD, 34), BLUE, anchor="lm", alpha=a, shadow=False)
    shadow_text(img, (100, 272), "Agustus 2025 · Sumber: BPS", F(MED, 30), (200, 210, 225), anchor="lm", alpha=a, shadow=False)
    shadow_text(img, (100, 400), "Surabaya", F(XB, 60), WHITE, anchor="lm", alpha=a * appear(t, 14.16), shadow=False)
    v = 4.84 * clamp((t - 16.38) / 1.2)
    ease_v = 4.84 * ease((t - 16.38) / 1.4)
    if t >= 16.38:
        shadow_text(img, (100, 540), fmt(ease_v) + "%", F(BLK, 190), AMBER, anchor="lm", alpha=a, shadow=False)
    # 100 titik: 5 terisi (sekitar 5 dari 100)
    t0 = 19.65
    if t >= t0:
        n_on = 5
        gx0, gy0, step = 100, 650, 42
        for i in range(100):
            r, c = divmod(i, 20)
            on = i < n_on
            appear_i = clamp((t - t0 - i * 0.012) / 0.2)
            if appear_i <= 0: continue
            col = AMBER if (on and t > 21.62) else (95, 110, 135)
            lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            cx, cy = gx0 + c * step + 14, gy0 + r * 0 + 0
            cy = gy0 + (i // 20) * 0
            # 20 kolom x 5 baris, setiap baris 36px
            cy = gy0 + (i // 20) * 36
            ImageDraw.Draw(lay).ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=col + (int(255 * a * appear_i),))
            img.alpha_composite(lay)
        if t > 21.62:
            shadow_text(img, (100, 782 - 10), "≈ 5 dari 100 angkatan kerja belum dapat kerja", F(MED, 30), WHITE,
                        anchor="lm", alpha=a * appear(t, 21.62), shadow=False)

def bars(img, a, title, sub, rows, vmax, y0, color_fn, value_fn, show_fn, row_h=104, box_h=None):
    box = (60, 170, 1020, 170 + (box_h or (200 + row_h * len(rows))))
    panel(img, box, a_mul=a)
    shadow_text(img, (100, 225), title, F(BOLD, 34), BLUE, anchor="lm", alpha=a, shadow=False)
    shadow_text(img, (100, 272), sub, F(MED, 30), (200, 210, 225), anchor="lm", alpha=a, shadow=False)
    for i, r in enumerate(rows):
        y = y0 + i * row_h
        k = show_fn(r)
        if k <= 0: continue
        name = r[0]
        val = r[1]
        col = color_fn(r)
        shadow_text(img, (100, y), name, F(XB, 36), WHITE, anchor="lm", alpha=a * k, shadow=False)
        bx0, bx1, bh = 100, 760, 36
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((bx0, y + 26, bx1, y + 26 + bh), radius=18, fill=(255, 255, 255, int(28 * a * k)))
        wbar = max(30, (bx1 - bx0) * val / vmax * k)
        d.rounded_rectangle((bx0, y + 26, bx0 + wbar, y + 26 + bh), radius=18, fill=col + (int(255 * a * k),))
        img.alpha_composite(lay)
        shadow_text(img, (1000, y + 44), value_fn(r), F(BLK, 44), col, anchor="rm", alpha=a * k, shadow=False)

def panel_tpt(img, t):
    a = fade_window(t, 24.23, 42.65)
    if a <= 0: return
    def show(r): return appear(t, r[2], 0.5) if not (r[0] == "Surabaya") else appear(t, 24.4, 0.5)
    bars(img, a, "TINGKAT PENGANGGURAN TERBUKA", "Agustus 2025 · Sumber: BPS", TPT, 6.5, 330,
         lambda r: AMBER if r[0] == "Surabaya" else BLUE, lambda r: fmt(r[1]) + "%", show, row_h=104,
         box_h=200 + 104 * 6 + 20)
    if t >= 40.93:   # "ada di tengah"
        k = appear(t, 40.93, 0.4)
        y = 330 + 3 * 104
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle((90, y - 36, 990, y + 84), radius=26, outline=AMBER + (int(255 * a * k),), width=5)
        img.alpha_composite(lay)
        tag = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(tag).rounded_rectangle((290, y - 24, 580, y + 24), radius=24, fill=AMBER + (int(255 * a * k),))
        img.alpha_composite(tag)
        shadow_text(img, (435, y), "Surabaya: di tengah", F(XB, 28), INK, alpha=a * k, shadow=False)

def panel_umk(img, t):
    a = fade_window(t, 44.97, 62.08)
    if a <= 0: return
    rows = [(n, v, lab, ts) for n, v, lab, ts in UMK]
    def val(r): return r[2]
    def show(r): return appear(t, r[3], 0.5) if r[0] != "Surabaya" else appear(t, 46.57, 0.5)
    bars(img, a, "UMK", "Upah minimum kabupaten/kota", rows, 6.0, 330,
         lambda r: AMBER if r[0] == "Surabaya" else BLUE, val, show, row_h=104, box_h=200 + 104 * 5 + 20)

def panel_closing(img, t):
    a = fade_window(t, 62.08, 70.19, 0.35)
    if a <= 0: return
    box = (60, 170, 1020, 560)
    panel(img, box, a_mul=a)
    shadow_text(img, (100, 232), "ANGKA ≠ UKURAN GAMPANG ATAU SUSAH", F(BOLD, 34), BLUE, anchor="lm", alpha=a, shadow=False)
    chips = [("Bidang", 62.5), ("Skill", 64.93), ("Pengalaman", 65.4)]
    y = 340
    x = 100
    for label, t0 in chips:
        k = appear(t, t0, 0.4)
        f = F(BLK, 52)
        tw = _probe.textlength(label, font=f)
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle((x, y - 44, x + tw + 56, y + 44), radius=44, fill=AMBER + (int(255 * a * k),))
        img.alpha_composite(lay)
        shadow_text(img, (x + 28, y), label, f, INK, anchor="lm", alpha=a * k, shadow=False)
        x += tw + 56 + 22
    shadow_text(img, (100, 470), "Semuanya tetap tergantung kamu", F(MED, 34), WHITE, anchor="lm", alpha=a * appear(t, 66.0), shadow=False)

def outro(img, t):
    if t < VO_END: return
    k = clamp((t - VO_END) / 0.5)
    lay = Image.new("RGBA", img.size, (6, 10, 18, int(215 * ease(k))))
    img.alpha_composite(lay)
    s = ease((t - VO_END - 0.25) / 0.6)
    shadow_text(img, (W / 2, 800), "Follow Instagram", F(BOLD, 52), (220, 228, 240), alpha=s, shadow=False)
    shadow_text(img, (W / 2, 930), "@kv1media", F(BLK, 124), AMBER, alpha=s, shadow=False)
    ln = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ln).rounded_rectangle((W / 2 - 90, 1030, W / 2 + 90, 1038), radius=4, fill=AMBER + (int(255 * s),))
    img.alpha_composite(ln)
    s2 = ease((t - VO_END - 0.7) / 0.6)
    shadow_text(img, (W / 2, 1120), "Ikuti data, apa adanya.", F(MED, 44), WHITE, alpha=s2, shadow=False)

def frame(i):
    t = i / FPS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    name_tag(img, t)
    panel_single(img, t)
    panel_tpt(img, t)
    panel_umk(img, t)
    panel_closing(img, t)
    subtitle(img, t)
    watermark(img, t)
    outro(img, t)
    return img

if __name__ == "__main__":
    out = sys.argv[2]
    f0 = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    f1 = int(sys.argv[4]) if len(sys.argv) > 4 else TOTAL - 1
    if out.endswith(".png"):   # satu frame untuk cek: out dengan {i}
        for i in range(f0, f1 + 1):
            frame(i).save(out.replace("{i}", "%05d" % i))
    else:
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, H),
                              "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", out], stdin=subprocess.PIPE)
        for i in range(f0, f1 + 1):
            p.stdin.write(frame(i).tobytes())
        p.stdin.close(); p.wait()
