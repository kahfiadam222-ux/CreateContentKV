# Kahfi Kerja Surabaya: scene uji sinematik 9:16 (18 detik)

Dokumen ini berisi laporan inspeksi paket dan hasil scene uji. Semua angka diukur langsung dari file (Blender 5.1.2 lewat `bpy`), bukan dari README paket.

## 1. Struktur paket (hasil inspeksi)

| File | Ukuran | Isi |
|---|---|---|
| `Aset_Sampel_Cinematic_Kahfi.blend` | 24 MB | Disimpan di Blender 4.3. Scene `Kahfi_Kerja_Surabaya_Cinematic`. |
| `Aset_Sampel_Cinematic_Kahfi.glb` | 9 MB | glTF 2.0 (exporter Blender 4.3.47). 715 node, 552 mesh, 108 material, 6 skin, 16 animasi, 5 kamera. |
| `Preview_Cinematic_Kahfi.png` | 540x960 | Preview kamera hero. |
| `ASSET_MANIFEST.json` | 1 KB | Daftar aset dan setelan render. |
| `README_PAKET.md` | 5 KB | Prompt AI, urutan shot, setelan yang disarankan. |

Isi scene Blender:

- **Objek:** 613 (552 mesh, 6 armature, 6 teks, 5 kamera, 11 lampu, 33 empty).
- **Karakter (6):** hrd, mahasiswa_hoodie, rektor, ibu_ibu, mahasiswi_hijab, mahasiswa_kemeja.
  - Tiap karakter punya 1 armature `*_SmoothRig` dengan 18 tulang. Total 6 rig, semuanya identik secara nama tulang.
  - Tiap karakter punya 10 action yang sudah tersusun sebagai 10 track NLA (semua dalam keadaan mute): Idle_Smooth, Talk_Natural, Present_Gesture, Wave_Interaction, Celebrate_Emotion, Comedy_Surprise, Walk_Loop, Run_Loop, Sit_Transition, Work_Study.
  - Action yang aktif saat file dibuka: `Celebrate_Emotion`.
- **Podium:** 6 podium dan 6 `TOP_*`: Surabaya (tengah, biru, hrd), Gresik, Sidoarjo, Lamongan, Mojokerto, Bangkalan.
- **Kartu statistik:** 6 `CARD_*` dan 6 `TEXT_*` (objek FONT, ukuran 0,32).
  - Surabaya 4,84%, Gresik 5,47%, Sidoarjo 5,75%, Lamongan 4,29%, Kab. Mojokerto 3,49%, Bangkalan 5,31%.
- **Lingkungan:** kampus dan warkop (modul bangunan, pintu dan jendela beranimasi), plaza, jalan, 2 petak rumput, 6 pohon (batang + 3 gumpalan daun).
- **Material:** 108, termasuk 14 material prosedural (`PBR_*`, `Satin_*`, `Card_Paper`, `Warm_White`, `Dark_Outline`). Sisanya material flat milik bangunan dan material karakter bertekstur gambar (15 gambar, atlas wajah 2048 px).
- **Modifier:** hanya BEVEL (podium, kartu, plaza, jalan, rumput, marka jalan).
- **Kamera (5):** 30, 38, 34, 34, 32 mm, sensor fit AUTO, DOF aktif ke `CAMERA_FOCUS`, f/3.6. Hanya `CAM_02_HERO_LOW` beranimasi (90 frame).
- **Lampu:** `KEY_SUN_WARM` (sun 3,2), `FILL_COOL` (area 1100 W), `RIM_LIGHT` (area 1600 W), 8 lampu titik interior.
- **Render awal:** frame 1-90, 1080x1920, 30 fps, Eevee 64 sampel, AgX Medium High Contrast. World berupa warna navy datar dengan strength 0,32.

### Temuan yang perlu diketahui

1. **File sumber disimpan di Blender 4.3.** Di mesin ini saya hanya bisa memakai Blender 5.1.2. Hasil `.blend` yang disimpan dari 5.1 **tidak bisa dibuka di Blender 4.3**. Solusinya: jalankan `build_cinematic_scene.py` di Blender milik Anda terhadap file asli (lihat bagian 4).
2. **Langit di referensi hanya warna navy datar.** Ini penyebab utama preview terasa datar dan gelap.
3. **Karakter kecil di preview** karena kamera berjarak 19 m. Skala karakter (sekitar 2,9 m) tidak saya ubah.
4. **Koleksi `glTF_not_exported`** berisi 6 `Icosphere` di titik asal. Posisinya tertutup podium Surabaya, jadi tidak terlihat. Tidak saya sentuh.
5. **Gambar sisa `_tmp_ibu_ibu_motif` dan `_tmp_ibu_ibu_motif2`** ada di file. Masih dipakai motif ibu_ibu, jadi dibiarkan.
6. **Pesan error Freestyle** (`'NoneType' object has no attribute 'use_chaining'`) muncul saat render headless. Tidak menghentikan render dan tidak memengaruhi hasil.

## 2. Apa yang dibangun (`build_cinematic_scene.py`)

Satu skrip, tanpa mengubah mesh, rig, nama objek, atau parent.

**Material prosedural PBR**
- 32 material lingkungan dan properti: variasi roughness (noise besar + halus), bump berlapis di atas bump lama, variasi nada ringan (maksimal sekitar 5-10% nilai, hue tetap), dan node Ambient Occlusion untuk gelap di celah.
- 67 material karakter hanya mendapat variasi roughness kecil. Warna dasar, tekstur gambar, normal map, atlas wajah, dan lensa kacamata tidak disentuh.

**Bevel:** 231 mesh lingkungan mendapat bevel 2 segmen. Mesh karakter tidak mendapat modifier apa pun.

**Cahaya**
- Key: matahari hangat dari kiri (hampir sejajar sisi kamera), elevasi sekitar 24 derajat, ukuran bayangan 1,6 derajat (tegas tapi tidak keras).
- Fill: area dingin dari kanan-depan.
- Rim: area hangat dari belakang.
- Rasio key terhadap ambient sengaja dibuat tinggi supaya bayangan terbaca.

**Langit dan kedalaman**
- Langit prosedural (Multiple Scattering) dan lapisan awan yang bergeser pelan.
- Tanah jauh, 3 lapis bukit dengan perspektif atmosfer (makin jauh makin terang dan kebiruan), jalan paving sebagai garis penuntun, dan semak pembingkai di depan.
- Semua objek baru berawalan `BG_*`, `LEAF_*`, `AIM_*`.

**Gerak lingkungan:** daun pohon bergoyang (18 gumpalan, fase berbeda), 28 daun melayang, awan bergeser.

**Karakter:** semua action asli dipakai lewat track NLA yang sudah ada. Idle_Smooth berulang sepanjang klip dengan fase berbeda per karakter, lalu Talk, Present, Wave, dan Celebrate di waktu masing-masing. Action asli tidak diubah.

**Kamera dan render**
- 1080x1920, 30 fps, frame 1-540 (18 detik), Eevee, AgX Medium High Contrast, motion blur 0,3, 64 sampel.
- Kamera memakai Track-To ke empty `AIM_*` sehingga horizon tetap rata, dan empty yang sama menjadi target fokus DOF.
- Gerakan kamera memakai keyframe Bezier. Pergantian kamera lewat marker timeline.

| Shot | Frame | Detik | Kamera | Lensa | f/ | Gerak |
|---|---|---|---|---|---|---|
| 1 | 1-105 | 0-3,5 | `CAM_01_ESTABLISHING` | 30 mm | 4,5 | dolly maju pelan, semua 6 podium |
| 2 | 106-240 | 3,5-8 | `CAM_02_HERO_LOW` | 38 mm | 3,2 | dolly maju, sudut rendah ke hrd + kartu Surabaya |
| 3 | 241-345 | 8-11,5 | `CAM_03_ORBIT_LEFT` | 34 mm | 3,6 | orbit kiri sekitar Gresik |
| 4 | 346-450 | 11,5-15 | `CAM_04_ORBIT_RIGHT` | 34 mm | 3,6 | orbit kanan sekitar Sidoarjo |
| 5 | 451-540 | 15-18 | `CAM_05_GROUP_HIGH` | 32 mm | 4,2 | crane pelan, semua peserta |

**Audit area aman (otomatis, di dalam skrip):** untuk 3 frame per shot, semua kartu dan karakter target dicek tetap di dalam margin kiri-kanan 7%, dan karakter di atas 19% tinggi frame dari bawah (zona subtitle 18%). Hasil: 0 pelanggaran.

## 3. Verifikasi

Diperiksa dengan membandingkan file asli dan file hasil:

- Objek asli yang hilang: 0. Objek baru: 68 (hanya `BG_*`, `LEAF_*`, `AIM_*`).
- Perubahan parent, skala, posisi lokal, atau data mesh pada objek asli: 0 (di luar kamera, lampu, dan daun yang memang dianimasikan).
- Nama tulang identik di 6 armature. Modifier Armature pada mesh karakter masih ada. Mesh karakter yang punya Bevel: 0.
- Semua action asli masih ada, termasuk `CAM_02_HERO_LOWAction` (disimpan dengan fake user).
- Warna dasar 76 material karakter yang diperiksa: 0 berubah.

## 4. Cara memakai

```bash
blender -b Aset_Sampel_Cinematic_Kahfi.blend --python build_cinematic_scene.py -- --out Kahfi_Cinematic_TestScene.blend
```

Skrip memilih `BLENDER_EEVEE_NEXT` atau `BLENDER_EEVEE` sesuai versi. Saya hanya menguji di **Blender 5.1.2**. Di 4.3 ada beberapa hal yang belum saya uji: tipe langit (di 4.x bernama Nishita, skrip sudah punya cadangan), API action, dan beberapa properti Eevee. Skrip dibungkus agar properti yang tidak ada dilewati, tetapi tolong cek log `[CINE]` saat pertama dijalankan.

## 5. Batasan yang jujur

- **Render penuh belum dibuat.** Mesin ini tidak punya GPU. Satu frame setengah resolusi butuh sekitar 30-55 detik di CPU, jadi 540 frame 1080x1920 butuh puluhan jam di sini. Yang tersedia: 10 frame contoh beresolusi rendah (sekitar 400x710, 16 sampel). Render final sebaiknya dilakukan di komputer dengan GPU.
- **Hasil frame contoh bukan kualitas akhir.** Sampel dan resolusi sengaja rendah.
- **Bayangan kontak membaik tapi belum sekuat target.** Setelah matahari digeser ke samping, sisi podium punya gradasi terang-gelap yang jelas dan bayangan semak, podium, serta teks kartu terlihat di lantai dan kertas. Bayangan kaki karakter di atas podium masih kecil karena tepi podium menutupi dari sudut kamera. Lantai plaza yang sangat terang membuat bayangan tampak lembut. Perlu dicek lagi pada render sampel penuh.
- **Kartu sekunder terpotong** di tepi frame pada shot orbit (misalnya Lamongan di frame 265 dan 330). Audit area aman hanya memeriksa kartu target tiap shot, bukan kartu latar.
- **Shot 1 dan 5** harus jauh (sekitar 40 m) supaya keenam kartu muat di layar vertikal. Karakter di dua shot itu kecil. Itu konsekuensi 6 podium berjajar pada rasio 9:16 dengan lensa 30-32 mm.
- **Fisika dan simulasi** (rumput, kain) tidak ada. Gerak lingkungan hanya keyframe.
- **Belum diterapkan ke semua aset.** Sesuai permintaan, ini baru scene uji.

## 6. Versi GLB (`Kahfi_Cinematic_TestScene.glb`)

Diekspor dari scene hasil, untuk pipeline AI/3D lain.

- Isi: 783 node, 615 mesh, 6 skin (18 tulang masing-masing), 5 kamera, lampu, dan 15 animasi (10 animasi karakter dengan nama dan jumlah channel sama seperti GLB asli, plus 5 animasi pintu/jendela/lift).
- **Tidak ikut:** gerak kamera, goyang pohon, dan daun melayang (hanya ada di `.blend`), karena eksportnya memakai track NLA seperti paket asli. Pergantian kamera lewat marker juga tidak bisa dibawa ke glTF.
- **Tidak ikut:** variasi roughness, bump prosedural, dan AO. glTF tidak membawa node prosedural, jadi yang terbawa hanya warna dasar dan tekstur gambar. Versi yang benar-benar bertekstur butuh bake per objek di Cycles dan belum saya kerjakan.
- Pelajaran dari ekspor: tata letak NLA karakter saya kembalikan ke bentuk asli sebelum ekspor, supaya 10 action tetap utuh.
