# Goobi Forge 0.6.0

**Untuk pemilik HP:** simpan pekerjaan di Goobi sebelum memperbarui. Pasang APK 0.6.0 di atas APK Goobi lama dengan penanda tangan yang sama, tanpa uninstall. Jangan ekstrak `.w3d`. Buka proyek Senja dari Goobi. Putar HP mendatar agar peron dan kereta sama-sama terlihat. Ini tidak butuh MCP. Untuk sesi langsung, pilih **MCP → Hubungkan → Izinkan edit sesi ini** hanya saat diperlukan. Setelah selesai, **Save**, lalu **Putuskan**. Pemasangan lama tidak perlu diulang. Jangan bagikan kode login di obrolan.

## Sisi AI

Forge menjalankan dua program terpisah di host AI **Linux x86-64 (AVX2)** dengan Python 3.14, `prlimit` dari util-linux, dan font DejaVu Sans. SDK MCP 2, Pillow dan NumPy ada di `requirements.txt`. Android tidak menjalankan skrip AI. Hanya data mesh statis, material, atlas dan lampu titik opsional yang boleh dikirim ke editor. Goobi 0.6 tidak mengganti Whisk3D dengan kernel CAD. Forge memakai CLI Sculta, bukan seluruh plugin `sculta-cad`.

Di direktori berisi `goobi_asset.py` dan `forge/` gunakan lingkungan Python terpisah. Jangan timpa lingkungan Python milik aplikasi klien.

```sh
python -m venv .venv
.venv/bin/python -m pip install -r forge/requirements.txt
.venv/bin/python forge/setup_engines.py
.venv/bin/python forge/server.py
```

Langkah terakhir untuk MCP stdio, bukan server HTTP. Daftarkan interpreter absolut dan argumen absolut ke `forge/server.py` di klien. Set `GOOBI_WORK` untuk direktori proyek dan `GOOBI_ENGINES` untuk direktori executable bila perlu. Default `~/Goobi-Projects` dan `forge/engines`. Jangan gunakan direktori yang dapat ditulis orang lain. Skrip pemasang memeriksa SHA-256 arsip dan kedua executable. Distribusi ini tidak mengemas kedua engine. Unduhan resmi: [Bob 1.3, MIT](https://github.com/Bndrwe/bob/releases/tag/v1.3) dan [Sculta 0.5.0, GPL-3.0-or-later](https://github.com/wrong-nebula/sculta/releases/tag/v0.5.0). Gunakan syarat lisensi masing-masing untuk redistribusi engine.

## Contoh penggunaan

1. `forge_catalog` mengembalikan kit dan parameter `[default, minimum, maksimum]`. Satuan meter, sumbu Z ke atas, `at` adalah `[x, y, z]` lokal di resep, `yaw` dalam derajat. Batas di laporan `bbox` adalah koordinat internal Goobi Y-up. `volume` adalah jumlah volume solid sebelum skala penempatan, bukan volume union seluruh rakitan.
2. `forge_build` dengan `{"project":"Senja","preset":"senja"}` membuat stasiun contoh. Atau gunakan contoh rakitan berikut. Satu batch menjadi satu revisi. Hanya komponen baru atau berubah yang dievaluasi jika belum ada dalam cache. Parameter posisi, yaw, skala, dan warna saja tidak memanggil ulang engine. Arsip W3D lokal tetap dirakit lengkap. Kesalahan sebelum publikasi tidak mengganti revisi aktif.

```json
{"project":"Depot","changes":[{"id":"Rel","kit":"track","params":{"count":36}},{"id":"Gerbong","kit":"wagon","params":{"cars":1},"at":[0,-5,0]},{"id":"Kabin","kit":"cabin","at":[0,-5,0]},{"id":"Panel","kit":"panel","engine":"sculta","at":[7,0,2],"step":true}]}
```

3. `forge_preview` dengan `{"project":"Senja","revision":1,"quality":"draft"}` mengembalikan PNG Bob dari mesh dan peta UV yang disimpan, bukan tangkapan layar HP. Lihat juga `quality: review` dan `final` serta `view: platform`, `rail`, `side`. Untuk model biasa gunakan `iso`, `front`, `top`, `left`, `right`. Render final di CPU bisa lebih lama dari batas waktu klien; bila perlu panggil fungsi `project.preview` langsung di lingkungan lokal.
4. `forge_inspect` dengan `{"project":"Senja","component":"Gerbong"}` menampilkan parameter, nama bagian dan batas. Ubah hanya gerbong lewat `forge_build` dengan `{"project":"Senja","base":1,"changes":[{"id":"Gerbong","params":{"door_width":1.23},"paint":{"doors":"#BC2146"}}]}`. Kembalikan sebagai revisi baru dengan `{"project":"Senja","base":2,"restore":1}`. `base` harus nomor terbaru. Untuk membuang bagian dari file lokal gunakan `remove:["id"]`. Perbarui jumlah elemen berulang seperti `cars` atau `count` di dalam satu komponen. Pindahkan bogie dan sesuaikan panjang rel secara terpisah jika menambah panjang kereta. Tidak ada solver tata letak antarkomponen.
5. Pipe kustom: `{"project":"Uji","changes":[{"id":"Flensa","engine":"sculta","params":{"r":0.08},"pipe":"part=cyl(0.4,0.15) | cut(cyl(r,0.3)) | color(0.1,0.6,0.7)"}]}`. Hanya geometri yang diizinkan, tanpa `load`, referensi file, impor, kamera atau skrip sistem. Parameter berupa angka. STEP Sculta per komponen disimpan dalam koordinat lokal sebelum penempatan; cocokkan unit dan toleransi sebelum produksi. GLB antara juga lokal. Warna `paint`, posisi, atlas dan cahaya proyek ada di `.w3d`. Simpan juga `recipe.json` untuk revisi parametrik. Hasil mesh saja tidak memuat riwayat parametrik.

## Pengiriman langsung dan batas

Mode standalone sengaja tidak mengirim. `--hermes` hanya untuk interpreter yang menyediakan klien MCP bawaan Hermes dengan koneksi **Goobi** milik pengguna. `forge_send` memakai klien itu, bukan key dari prompt. Klien lain dapat menggunakan callback `link.send` dengan klien MCP yang sudah diotorisasi, atau mengirim file `.w3d` secara manual. Jangan bagikan token, isi paket, atau kode OAuth. Parameter `fingerprint` adalah ID publik dari status koneksi, bukan kode login.

Sebelum mengirim, pastikan pengguna meminta edit, baca panduan, status, dan scene. Periksa tujuan dan ruang kosong. `forge_send` menerima `project`, `revision`, `action` (`create` atau `update`), `session`, `scene_id`, `fingerprint`, `confirm:true`. `create` saja boleh menyertakan `position` dalam urutan MCP dan `lights:true` jika diminta. Jangan kirim ulang `create` pada proyek yang telah dibuka di HP. Proyek yang dibuka dari file tidak tertaut untuk pembaruan langsung.

- APK 0.4 mendukung pembuatan statis GBA1. Pada APK 0.6, `forgeVersion:1` menandakan GBF1 (buat dan tautkan) dan GBP1 (pembaruan). Memakai transfer lama, bukan shell atau jalur upload sebarang. Worker kompatibel 0.4 tidak perlu diganti. Batas 12 MiB, 24 mesh, 60.000 titik, 100.000 segitiga, 32 material, satu atlas PNG 2048², sampai 4 lampu titik. Total scene terbaca sampai 64 objek. Gunakan batch lebih kecil untuk adegan berat.
- `update` mempertahankan ID dan hanya mengganti geometri/material komponen yang berubah. Jika butuh atlas, atlas ikut dikirim. Lampu tetap. Hanya koleksi Forge terakhir pada izin dan sesi yang sama, tanpa menambah/menghapus ID. Pembaruan bisa ditolak bila pengguna menyunting mesh sendiri, mengganti izin, mengubah hierarki atau memakai modifier. Jangan paksa, buat revisi lokal. Setelah memulai sesi baru, tautkan proyek baru di scene yang sesuai, jangan menggandakan objek lama.
- `uncertain` di folder kerja berarti hasil commit belum bisa dikonfirmasi. Jangan kirim ulang. Periksa scene dan file jurnal sebelum membuat keputusan. Data lokal tidak otomatis disimpan ke HP. Gunakan satu klien penulis aktif saja dan simpan dari Goobi.

## Pengujian

Dari `forge/`, jalankan `python -m unittest discover` dan `python test_mcp.py` dengan `GOOBI_ENGINES` diatur. Paket sumber Android juga memuat `bridge/android_e2e.py`: pasang varian QA hanya di emulator kosong, jalankan `bash probe.sh`, kemudian `GOOBI_TEST_FORGE=1 node emulator.mjs` dari `bridge/`. Tes ini memakai Worker lokal dan ADB reverse 8765, bukan pemasangan HP asli. Hapus instrumentasi QA sesudahnya. Detail build Android ada di `GOOBI.md` paket sumber.
