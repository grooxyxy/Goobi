# Goobi · Raut 3D

Editor solid 3D untuk Android dengan kontrol sentuh, operasi boolean, ekspor lokal dan server MCP opsional. Versi awal 0.1.0. Nama di peluncur Android: **Raut 3D** (`id.goobi.raut`).

![Tampilan editor](docs/editor.png)

## Coba

- **Android 8+**: [unduh APK](downloads/Raut3D-0.1.0.apk?raw=true). Perlu dukungan WebGL 2, WebAssembly dan Android System WebView terkini. Build pengujian bertanda tangan lokal, bukan rilis Play Store.
- **Tanpa instalasi**: `npm ci && npm run build`, lalu buka `dist/Raut3D.html` di Chromium. Semua aset, termasuk Manifold WASM, dibundel di HTML. Mode browser tidak mengaktifkan server MCP.
- **[Claude Desktop / OpenAI Codex lewat USB](connect/README.md)**. Tanpa layanan cloud untuk editor, tanpa API key di aplikasi. Klien AI terpisah bisa menggunakan internet.

## Modeling

Kamera contoh terdiri dari bagian terpisah yang bisa disunting. Ketuk judul → Proyek baru → Kanvas kosong. Seret untuk mengorbit, cubit untuk zoom, geser dua jari untuk pan. Ketuk objek atau pilih dari **Objek**. Tarik gizmo atau masuk ke **Ubah** untuk posisi, sudut dalam derajat dan dimensi X/Y/Z. Sumbu atas Y. Gunakan **Tambah → Sketsa** untuk membuat profil dari titik-titik berurutan, lalu beri tinggi ekstrusi.

Pilih solid A → **Boolean** → pilih solid B → gabung, potong A−B, atau ambil irisan. Hasil menggantikan A dan menghapus B; Undo memulihkan keduanya. Simpan proyek `.raut` untuk dibuka lagi. GLB membawa warna, OBJ hanya geometri, STL biner memakai sumbu atas Z. Untuk pencetakan, periksa skala dan satukan bagian yang perlu menjadi satu volume. Autosave hanya satu proyek, bukan cadangan.

## Arsitektur dan batasan

- `src/core.mjs` — [Manifold](https://manifoldcad.org/docs/jsapi/) via WebAssembly untuk operasi solid tertutup. Kode editor menangani bentuk, validasi, transformasi, riwayat dan serialisasi. Bukan port Blender dan belum ada edit vertex/edge/face atau sculpt.
- `src/stage.mjs` — [Three.js](https://threejs.org/docs/pages/WebGLRenderer.html) / WebGL 2 untuk viewport. Render saat berubah, rasio piksel dibatasi. Belum ada benchmark HP fisik. Operasi berat berjalan di thread UI browser.
- `android/` — WebView untuk aset kemasan, pemilih dokumen Android dan HTTP lokal. `src/rpc.mjs` — JSON-RPC MCP. Izin INTERNET untuk socket loopback. Server mati secara default. Lihat [konektor](connect/README.md).
- Batas editor: 120 objek, 80.000 segitiga per adegan, 32.000 per hasil boolean, 64 titik sketsa, 25 langkah undo, impor/ekspor proyek maksimum 4,5 MB, ekspor model maksimum 16 MB. Profil sketsa harus sederhana, tanpa persilangan. Gunakan berkas `.raut` tepercaya.

## Build dan uji

Linux dengan Node.js 22+, npm, JDK 17, Python 3, Android SDK platform `android-35` serta build-tools `35.0.0`. Set `ANDROID_HOME` ke direktori SDK atau set `BUILD_TOOLS` dan `ANDROID_JAR` ke direktori build-tools dan file `android.jar`.

```bash
npm ci
npm test
npm run build
npx playwright install chromium   # atau set CHROME ke executable Chromium
npm run test:browser
node tests/recovery.mjs  # simulasi kehilangan dan pemulihan konteks WebGL
bash android/build.sh
```

Build menulis APK baru ke `dist/`, menjalankan pemeriksaan manifest, DEX, aset, alignment, dan tanda tangan. Kunci dibuat sekali di `$HOME/.raut-sign/` (override `RAUT_KEYDIR`). Jaga direktori ini privat, jangan masukkan ke Git. APK yang dibangun sendiri memiliki tanda tangan berbeda dari APK contoh. Ekspor proyek sebelum uninstall atau berganti kunci.

Uji MCP tambahan dalam virtualenv Python dengan `mcp==2.3.0`, JDK dan Chromium. Pastikan port lokal 8765 kosong:

```bash
python -m pip install mcp==2.3.0
mkdir -p dist/jvm
javac -d dist/jvm android/Loop.java android/PendingExport.java tests/*.java
java -ea -cp dist/jvm id.goobi.raut.PendingExportTest
java -ea -cp dist/jvm id.goobi.raut.LoopTest
node tests/integration.mjs dist/jvm
```

Pengujian ini memakai SDK MCP Python → konektor stdio → socket Java asli → editor Chromium. Harness menggantikan callback WebView dan USB, bukan mesin mesh. Belum diuji pada HP fisik maupun akun Claude/Codex. Lisensi pustaka disertakan di menu proyek → Panduan & lisensi.
