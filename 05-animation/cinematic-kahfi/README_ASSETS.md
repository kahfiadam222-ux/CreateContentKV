# Gaya sinematik untuk 369 aset (4 paket)

Gaya yang sama dengan scene Kahfi diterapkan ke Kendaraan-Properti-Tumbuhan, Peta-Bangunan-Interior, Merchandise, dan Karakter-Rambut-Wajah.

## Cara pakai
```
python style_assets.py -- <folder_aset> <folder_output> [kategori]
CINE_EXTRA_TEX=<folder_tekstur_pengganti> python style_assets.py -- ...   # opsional, isi tekstur yang hilang
blender -b styled.blend --python bake_to_glb.py -- styled.blend out.glb 512  # opsional, bake ke GLB
```
Memakai Blender 5.3 (file paket disimpan di 5.3.31). Aset asli tidak diubah, hasil ditulis ke folder baru dengan struktur yang sama.

## Hasil
- 369 file, 1497 material diperkaya, 141 dilewati, 1748 bevel ditambahkan.
- Per material: variasi roughness (noise), bump berlapis, variasi tone halus, node AO.
- Dilewati dengan sengaja: kubah langit, lensa/kaca, material emisi, material transparan, mata dan wajah.
- Karakter dan rambut hanya mendapat variasi roughness, supaya identitas, warna, dan proporsi tetap.
- Verifikasi otomatis (`verify_assets`): nama objek, hierarki, transform, jumlah vertex, slot material, warna dasar, tekstur, alpha, dan emisi tidak berbeda dari aslinya.

## Preview
`previews/asset_*_before/after.png`, `assets_sheet_1..3.png`, `assets_closeup.png`. Dari jarak jauh efeknya halus. Di close-up (lihat `assets_closeup.png`) tekstur permukaan terlihat jelas.

## Cacat di paket sumber (bukan akibat skrip)
- Tekstur `n_rambut`, `rambut_ffffff`, `n_rajut`, `rajut_ffffff` tidak ikut dikirim. Saya ambil file bernama sama dari GLB paket Kahfi (256 px). Kulit, tenun, dan denim di GLB itu identik dengan yang ada di paket.
- Motif ibu_ibu dipulihkan dari sumber yang sama.
- Masih hilang (38 referensi di 35 file): motif dosen, guru, lansia (2), penjual_warkop (motif2), dan papan nama apotek, bengkel, gerbang, halte, kantin, kantorpos, kios. Di Blender tampil sebagai tekstur pink. Perlu file aslinya dari pembuat paket.

## GLB
GLB per aset tidak dibuat massal karena detail prosedural tidak ikut terekspor. `bake_to_glb.py` mem-bake warna, roughness, dan normal, dan sudah diuji pada 3 aset (`previews/glb_bake_check.png`).

## Batasan
Tidak ada GPU di container ini, jadi preview berupa frame berkualitas rendah (16 sampel).
