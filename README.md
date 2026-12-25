# Goobi 0.6.1 · Forge

Goobi adalah editor 3D Android berbasis Whisk3D. Kamu bisa membuat dan menyimpan proyek `.w3d` secara offline. Integrasi AI melalui Model Context Protocol (MCP) bersifat opsional. Editor meminta izin di HP sebelum menerima perubahan dari klien.

## Mulai di sini

- [Build dan pengujian Android](GOOBI.md#build) — aplikasi native untuk `arm64-v8a` dan `x86_64`. Kode Whisk3D Core, WhiskUI, dan SDL2 sudah disertakan. Tidak perlu menarik submodule.
- [Pengaturan MCP](bridge/PASANG.md) — cara memasangkan HP, memberi akses, dan menjalankan Worker milik sendiri. Untuk instalasi mandiri, ganti alamat `GOOBI_WS` di [konfigurasi Android](platform/android/app/build.gradle) sebelum build.
- [Goobi Forge](bridge/forge/README.md) — buat model parametrik, lihat pratinjau, dan simpan revisi. Bob dan Sculta berjalan di komputer yang menjalankan Forge, bukan di HP. Unduh kedua engine melalui skrip pemasang terpisah.
- [Format aset](bridge/ASSET.md) — batas geometri, material, tekstur, dan lampu untuk transfer ke editor.

**Perubahan 0.6.1:** Forge kini mencatat kondisi mesh setelah editor menautkan resource. Pembaruan rel dan gerbong pada koleksi dengan empat lampu serta pemulihan revisi diuji di emulator Android. Edit manual pada target tetap memicu `FORGE_CONFLICT`; periksa scene dan jurnal, jangan langsung mengirim ulang. Simpan proyek dari aplikasi Android.

## Build singkat

Gunakan Linux x86-64, JDK 17, Android SDK Platform 36, Build Tools 34.0.0, dan NDK 27.3.13750724. Atur `JAVA_HOME`, `ANDROID_HOME`, dan `ANDROID_NDK`, lalu jalankan dari akar repositori:

```sh
./build-goobi.sh
```

Hasil build ada di `platform/android/app/distribution/android/app/outputs/apk/release/`. Secara default APK belum ditandatangani. Simpan kunci penandatanganan dan kredensial Worker di luar repositori.

## Sumber dan lisensi

[Daftar revisi upstream](GOOBI.md#isi-sumber) · [README asli Whisk3D](README-Whisk3D.md) · [Lisensi Whisk3D](LICENSE.md) · [Lisensi komponen pihak ketiga](platform/android/app/src/main/assets/licenses/Goobi.txt)
