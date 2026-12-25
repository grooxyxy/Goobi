# Goobi 0.6.1 · Android native

**Forge 0.6**: baca `bridge/forge/README.md`. Pasang APK 0.6.1 sebagai pembaruan 0.4.0 atau 0.6.0 yang ditandatangani dengan kunci yang sama. Tidak perlu mengubah Worker 0.4.0 untuk Forge. Engine Bob dan Sculta berjalan pada host AI, bukan di telepon. `GOOBI_TEST_FORGE=1` mengaktifkan pengujian stasiun dan pembaruan diferensial di emulator.

### Basis 0.4.0

Buka `bridge/PASANG.md` untuk memperbarui Worker dan memasangkan HP. Editor bisa dibuka tanpa internet, tanpa pemberian akses berkas, dan tanpa MCP. Paket rilis memakai `com.grooxyxy.goobi.studio`. Format proyek mengikuti Whisk3D; aplikasi Goobi lama berbasis web adalah proyek lain. Jangan andalkan kompatibilitas proyek lama. Jika HP sudah terpasang pada 0.2.x atau 0.3.x, simpan proyek sebelum memperbarui tanpa mencopot versi lama. Perbarui Worker dan APK ke 0.4.0 untuk material dan aset. Pertahankan binding, secret, dan pairing lama. Sesudah mengetuk Hubungkan, sesi tetap aktif saat beralih aplikasi. Tombol Tutup hanya menutup panel. Putuskan dari panel atau notifikasi, keluarkan Goobi dari daftar aplikasi terbaru, atau tutup editor untuk mengakhiri sesi. Android dapat menghentikan aplikasi karena memori atau kebijakan daya. Saat jaringan kembali setelah terputus, sesi dimulai sebagai hanya-baca. Tidak ada koneksi otomatis saat membuka aplikasi atau menyalakan HP.

Tombol **Lampu** berwarna mint = Render Preview (lampu dari scene), abu-abu = mode lain. Tekan untuk membandingkan Render Preview dan Material Preview. Untuk mengubah warna, pilih objek Light, buka properti Light → Diffuse. Material Preview dan Solid memakai pencahayaan pratinjau sendiri. Membuka pemilih warna lampu dari dua mode itu beralih ke Render Preview tanpa mengganti warna material. Intensitas harus lebih dari nol dan objek harus menerima cahaya.

**Tahan Lampu** untuk mode Stabil: pencahayaan scene dengan fill dan tanpa peta bayangan real-time di preview, bukan pengganti render file. Tahan lagi untuk memulihkan. Di GLES, kedalaman peta bayangan diproses dengan presisi tinggi jika tersedia, tanpa dithering pada atlas. Lampu lokal memakai bias minimum satu langkah standar. Hasil GPU tertentu bisa berbeda.

`bridge/SKILL.md` dan `goobi_guide` mendokumentasikan satu objek per properti. `main/app/GoobiGeometry.h`: lima bentuk berongga, termasuk mug dengan gagang berbagi vertex dinding. Model dasar dibuat sebagai satu mesh dengan UV kosong; buat UV sendiri sebelum memakai tekstur. `goobi_mesh` mengimpor satu set kecil segitiga terhubung. Bukan mesin boolean, pemeriksa self-intersection atau penggabung objek lama.

## MCP 0.4 · warna dan aset besar

Baca `bridge/ASSET.md`. `goobi_materials` menampilkan slot milik mesh tanpa path. `goobi_material` mengedit satu slot lewat salinan lokal agar warna bawaan atau material bersama tidak berubah di mesh lain. Dapat mengatur warna dasar, emisi, spekular, kekasaran, metalik, dan kilap. Material pada mesh yang berbagi resource perlu dipisahkan dulu oleh pengguna. Mode Solid tidak mewakili hasil akhir. Metalik dan kekasaran adalah properti ray tracer; tingkat kilau pratinjau bisa berbeda.

`GoobiAsset.h` dan `GoobiTransfer.java` memproses format GBA1. Model tiba sebagai satu koleksi baru, bukan pengganti scene aktif. Posisi koleksi dalam urutan MCP; isi geometri lokal memakai koordinat internal native. Warna ditautkan ke slot per segitiga, normal dan UV per sudut. Satu PNG dibatasi 2048×2048 dan 8 MiB, dinormalisasi lewat Bitmap di Android. File sementara tekstur disimpan di cache privat aplikasi agar proses simpan proyek dapat memasukkannya ke .w3d. Simpan dari aplikasi sebelum menghapus cache atau keluar. Gambar diunggah ke GPU setelah viewport aktif. Transfer selesai dalam 5 menit, paling banyak 12 MiB, 60.000 titik dan 100.000 segitiga, 24 mesh, 32 material, 4 lampu opsional. Scene hasil harus muat <=64 objek. Hindari mengganti proyek selama transfer. Tidak ada izin baca file HP, eksekusi skrip, hapus objek, pengambilan layar atau simpan jarak jauh.

## Isi sumber

Sumber Android diambil dari pohon berikut, termasuk isi modul yang diperlukan sehingga tidak perlu `git submodule update`. Repositori ini berfokus ke target Android. [README asli Whisk3D](README-Whisk3D.md) dipertahankan sebagai referensi, bukan panduan build untuk distribusi ini. Dokumen besar, contoh dan target non-Android editor tidak disertakan. Baca lisensi asli serta `platform/android/app/src/main/assets/licenses/Goobi.txt`.

- Whisk3D-Editor `af4c0dfe8d1b23806c414067064e1c018acbd21a` (MIT, dimodifikasi)
- Whisk3D-Core `eead14cc520ff930259bc0a6ba20259e35557cde` (MIT, perubahan pada GLSL GLES, SceneRender dan RealTimeShadows)
- Whisk3D-UI `1f87f2cbe0fb28f1dbbeba261789a43034c820bf` (MIT)
- SDL2 `b8b3f5ef2001cbe7c11f62d41a9bf47d4a2d8b07` (zlib, modifikasi `SDL_androidevents.c`: antrean perintah sesi di thread editor saat EGL dan audio dijeda)
- `main/app/GoobiAndroid.cpp`, `GoobiQueue.h`: perintah bertipe, batas waktu dan pembatalan, eksekusi di antara frame SDL, undo bawaan untuk perubahan transformasi. Tidak mengekspos `--script` atau server desktop.
- `platform/android/app/src/main/java/com/whisk3d/Goobi*.java`: UI Android, ID publik, koneksi keluar, validasi dan izin per sesi. GoobiService adalah foreground service specialUse untuk sesi interaktif yang dimulai pengguna. Bila mengajukan ke Play, deklarasikan kegunaannya sesuai persyaratan Play. Panel dalam bahasa Indonesia; alat bawaan tetap mengikuti bahasa Whisk3D.
- `bridge/worker.js`: MCP lewat Streamable HTTP dan WebSocket dengan satu Durable Object SQLite untuk satu HP. Satu permintaan aktif per sesi. Menyimpan satu sidik jari HP, pengenal OAuth, kode otorisasi sementara dengan PKCE, serta hash grant berbatas waktu; tidak menyimpan antrean perintah atau mengeksekusi ulang sesi lama. URL perangkat ditentukan saat kompilasi, bukan dari clipboard. Ubah `GOOBI_WS` di `platform/android/app/build.gradle` sebelum build bila menggunakan Worker lain milik sendiri. Jangan memasukkan token ke sumber.

## Build

Linux x86-64, JDK 17, Android SDK Platform 36, Build Tools 34.0.0 (35.0.0 untuk verifikasi dengan `zipalign -P`), Android NDK r27d / 27.3.13750724, Gradle 8.9. Tentukan `ANDROID_HOME`, `ANDROID_NDK` dan `JAVA_HOME` sesuai mesin. Ekstrak sumber ke path tanpa spasi. Gradle mengunduh plugin dan dependensi pada build awal. Wrapper JAR resmi sudah ada di ZIP. Jika perlu, beri izin eksekusi ulang.

```bash
chmod +x build-goobi.sh platform/android/gradlew
./build-goobi.sh
```

Output di `platform/android/app/distribution/android/app/outputs/apk/release/`. Rilis belum ditandatangani kecuali kredensial upload milik pembangun sudah dikonfigurasi. Tanda tangani hasil build sendiri dengan `apksigner` dan kunci pribadi di luar folder ini. Jangan memasukkan password ke command line. Kunci aplikasi terlampir tidak dibagikan. Android memerlukan penanda tangan yang sama untuk update. Versi arm64-v8a dan x86_64 disertakan, bukan ARM 32-bit. APK tidak memuat binari FFmpeg eksternal. Dukungan fitur bawaan lain tidak diuji menyeluruh.

## Verifikasi

```bash
# Di direktori Goobi; build-tools 35 atau lebih baru pada PATH
python bridge/check_apk.py /path/Goobi-signed.apk bundle
g++ -std=c++17 -O2 bridge/vessel_test.cpp -o "$TMPDIR/goobi-geo" && "$TMPDIR/goobi-geo"
g++ -std=c++17 -pthread bridge/queue_test.cpp -o "$TMPDIR/goobi-test" && "$TMPDIR/goobi-test"
# JSON_JAR: org.json untuk JVM, bukan android.jar
javac -cp "$JSON_JAR" -d "$TMPDIR/goobi-java" bridge/{CommandTest,TransferTest}.java platform/android/app/src/main/java/com/whisk3d/Goobi{Command,Transfer}.java
java -ea -cp "$TMPDIR/goobi-java:$JSON_JAR" com.whisk3d.CommandTest
java -ea -cp "$TMPDIR/goobi-java:$JSON_JAR" com.whisk3d.TransferTest
g++ -std=c++17 -O2 bridge/asset_test.cpp -o "$TMPDIR/goobi-asset" && "$TMPDIR/goobi-asset"
cd bridge
npm ci
npm test
npx wrangler@4.177.0 deploy --dry-run --config wrangler.toml
```

Untuk uji Android terisolasi: build `GOOBI_QA=1 ./build-goobi.sh` dan pasang varian `.qa` di emulator kosong. Instal `mcp==2.3.0` serta `httpx2==2.18.1` di lingkungan Python uji. Atur `ANDROID_SERIAL=emulator-5580` (sesuaikan port), `adb` di PATH dan `TMPDIR` ke direktori sementara. Gunakan tampilan portrait, layar terbuka, tutup dialog pertama Android. Gunakan emulator uji 480×960 (200 dpi, API 28), aktifkan layar dan pastikan port 8765 kosong. Dari `bridge`, jalankan `bash probe.sh` untuk memasang instrumentation lokal yang ditandatangani dengan debug key yang sama dengan QA; lalu `node emulator.mjs` (opsional: set `GOOBI_TEST_ASSET` ke path absolut GBA1 Arsa dengan tiga lampu untuk tes impor lengkap) untuk uji Home, edit saat di latar, kembali ke aplikasi, cabut izin dan keluar. Perlu Pillow. Jalankan `python banding.py after` untuk menguji satu bidang dan bayangan lampu titik, lalu `python test_lights.py after` (Pillow, NumPy) untuk membandingkan warna lampu dan mengetuk tombol Lampu pada fixture yang sama. Hapus helper dengan `adb -s "$ANDROID_SERIAL" uninstall org.goobi.uitest` setelah selesai. Pengujian menghentikan proses QA lalu menambah dan mengubah mesh di scene uji yang tidak disimpan. Hanya varian QA memakai `ws://127.0.0.1:8765/device` lewat `adb reverse` ke workerd lokal; rilis tidak memakai ADB atau koneksi tanpa TLS. Jangan distribusikan varian QA.