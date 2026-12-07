# Video VO "Kahfi Kerja Surabaya" (9:16, 73,2 dtk)

| File | Isi |
|---|---|
| `vo_kahfi_kerja_surabaya.mp3`, `naskah.txt` | VO (70,19 dtk) dan naskahnya |
| `make_timing.py`, `timing.json` | timing subtitle dari jeda audio |
| `make_plan.py`, `plan.json` | rencana 11 shot (potongan di batas kalimat VO) |
| `Kahfi_VO_Scene.blend` | scene Blender 2196 frame, dibuat oleh `../05-animation/cinematic-kahfi/build_cinematic_scene.py` dengan `CINE_PLAN=plan.json` |
| `render_overlay.py` | subtitle, kartu data, watermark `kv1media`, outro 3 dtk follow @kv1media |
| `finish.sh` | render penuh + gabung jadi MP4 |
| `preview_storyboard.mp4` | pratinjau tata letak, bukan hasil akhir |

## Yang perlu diketahui
- `preview_storyboard.mp4` memakai 11 gambar diam dari scene (kualitas rendah, 12 sampel) dengan zoom pelan. Gerak kamera dan animasi karakter asli baru ada setelah `finish.sh` dijalankan.
- Render 3D penuh tidak bisa selesai di container tanpa GPU. Jalankan `finish.sh` di komputer dengan GPU.
- Timing subtitle adalah perkiraan: jeda audio dideteksi otomatis, lalu teks dibagi sebanding jumlah huruf. Tidak ada pengenalan suara. Cek `preview_storyboard.mp4`, dan kalau ada subtitle yang meleset ubah `start`/`end` di `timing.json`.
- Semua angka berasal dari naskah (TPT BPS Agustus 2025 dan UMK). Label UMK memakai tanda seperti yang diucapkan (≈ dan >). Naskah tidak menyebut sumber UMK, jadi panel UMK tanpa sumber.
- Scene 3D sudah punya 6 kartu TPT. Panel 2D menampilkan angka yang sama agar terbaca di HP.
- Audit area aman: 0 objek di luar bingkai pada 33 titik cek (awal, tengah, akhir tiap shot).
