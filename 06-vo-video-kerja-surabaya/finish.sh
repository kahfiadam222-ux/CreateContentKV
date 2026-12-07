#!/bin/bash
# Render penuh di komputer yang punya GPU. Hasil: kahfi_kerja_surabaya_9x16.mp4
# Butuh: Blender 4.3+/5.x, python3 + Pillow, ffmpeg. Jalankan dari folder ini.
set -e
mkdir -p render
# 1) Render 3D (2196 frame, Eevee, 1080x1920, 30 fps) ke PNG
blender -b Kahfi_VO_Scene.blend -o //render/f_#### -F PNG -a
# 2) Overlay 2D (subtitle, kartu data, watermark, outro) dari timing.json
python3 render_overlay.py timing.json overlay.mov
# 3) Gabung 3D + overlay + VO (VO 70,19 dtk, outro 3 dtk tanpa suara)
ffmpeg -y -framerate 30 -i render/f_%04d.png -i overlay.mov -i vo_kahfi_kerja_surabaya.mp3 \
  -filter_complex "[0:v][1:v]overlay=format=auto[v];[2:a]apad=whole_dur=73.191[a]" \
  -map "[v]" -map "[a]" -t 73.191 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k \
  -movflags +faststart kahfi_kerja_surabaya_9x16.mp4
