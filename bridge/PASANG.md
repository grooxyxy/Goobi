# Goobi 0.6.0 · hubungkan AI dari HP

Jika Worker sudah mempunyai alat transfer aset versi 0.4.0, jangan deploy ulang untuk Forge. Perbarui APK ke **0.6.0** dan ikuti `forge/README.md` untuk klien AI. Pertahankan pemasangan yang sudah ada.

## Referensi setup Worker versi 0.4.0

**Simpan proyek sebelum memperbarui APK.** Pasang di atas Goobi 0.3.0 tanpa uninstall dan tanpa menghapus data. Buka kembali proyek yang hendak dikerjakan. Update tidak menggabungkan objek lama. Pakai Worker dan APK versi 0.4.0 untuk alat baru. Pertahankan ID HP dan URL yang sudah dipasangkan.

1. Buka **Goobi → MCP → Hubungkan**. Pastikan terhubung. Biarkan hanya-baca dahulu. Jika sudah terhubung ke Hermes gunakan koneksi lama; jangan membuat duplikat.
2. Tekan **Salin URL MCP**, lalu tambahkan ke klien pilihan di bawah. Alamat yang benar: `https://goobimcp.grooxyxy.workers.dev/mcp`. Pilih **OAuth → pendaftaran otomatis (DCR)**, bukan API key. Kosongkan client ID dan secret. Jangan menaruh token di URL, aplikasi atau chat.
3. Saat halaman izin Goobi muncul, cek domain `goobimcp.grooxyxy.workers.dev` dan tujuan. Untuk CLI, tujuan berupa localhost atau 127.0.0.1. Kembali ke Goobi, tekan **Salin kode AI**, tempel di halaman izin dan pilih **Izinkan koneksi**. Kode sekali pakai berlaku 3 menit, bukan ID HP. Mulai satu koneksi tiap kali. Jangan berikan kode kepada orang lain atau model AI. Bila kode kedaluwarsa, buat kode baru dan ulangi dari klien.
4. Tes: *“Baca goobi_guide dan goobi_bridge_status. Kalau tersambung, sebutkan isi goobi_scene tanpa mengedit.”*
5. Untuk membuat objek, di Goobi pilih **Object Mode**, hentikan animasi, aktifkan **Izinkan edit sesi ini** dan tutup panel. Contoh: *“Buat satu mug berongga dengan goobi_vessel di tempat kosong, gagang menyatu. Cek satu objek baru di goobi_scene. Jangan tambah alas atau lampu.”* Simpan manual setelah melihat hasil. Kalau tool baru tidak terdaftar, refresh daftar alat atau buka percakapan baru. Cek `features` di `goobi_scene`, bukan hanya daftar server.

## Pilih klien

- **Claude web / Desktop**: [Connectors → Add → Custom → Web](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) (atau *Add custom connector*), masukkan URL, pilih OAuth → Automatic registration (DCR) → Connect. Di organisasi mungkin perlu admin. Jika fitur upload skill tersedia, unggah `goobi-mcp.zip` sebagai skill terpisah.
- **ChatGPT web**: [Plugins → + → Add custom MCP server](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt), atau menu lama Workspace settings → Apps → Create. Pilih OAuth dan DCR, selesaikan izin, periksa hasil pemindaian tool dan aktifkan plugin di chat. Dukungan penuh tertera untuk Business, Enterprise, dan Edu; perlu izin workspace untuk write. Jika menunya tidak ada, akses ini tidak bisa diaktifkan dari Goobi. ChatGPT tidak perlu menginstal file SKILL.md untuk memanggil `goobi_guide`. Ini bukan GPT Actions atau API key OpenAI.
- **[Claude Code](https://code.claude.com/docs/en/mcp)**: jalankan `claude mcp add --transport http goobi https://goobimcp.grooxyxy.workers.dev/mcp` lalu `claude mcp login goobi`. Alternatif: gabungkan contoh `claude.mcp.json` ke `.mcp.json` di proyek yang dipercaya dan setujui; jangan daftarkan dua kali. Taruh folder `goobi-mcp` di `.claude/skills/`.
- **[OpenCode](https://opencode.ai/docs/mcp-servers/)**: `opencode mcp add goobi --url https://goobimcp.grooxyxy.workers.dev/mcp` lalu `opencode mcp auth goobi`. Atau gabungkan contoh ke konfigurasi: `opencode-v1.json` untuk 1.x (`mcp.goobi`), `opencode-v2.json` untuk 2.x (`mcp.servers.goobi`). Cek dengan `opencode mcp list`. Folder skill di `.opencode/skills/goobi-mcp/`.
- **[Codex CLI](https://developers.openai.com/codex/mcp/)**: `codex mcp add goobi --url https://goobimcp.grooxyxy.workers.dev/mcp` lalu bila diminta `codex mcp login goobi`. Alternatif: gabungkan `codex.toml` ke konfigurasi Codex. Folder skill di `.agents/skills/goobi-mcp/`.

**Jangan timpa konfigurasi lain.** File contoh bukan kredensial dan bukan installer. Untuk klien yang tidak membaca skill, minta AI memanggil `goobi_guide` pada awal tugas. Koneksi OAuth menampilkan 15 tool; dua alat pairing khusus koneksi pemilik tidak dibagikan. Server ini untuk satu pemilik dan satu HP.

## Mewarnai dan mengirim model

- Contoh: “Warnai badan mug hijau #179A89, sisakan material lain, lalu periksa hasilnya.” AI harus membaca `goobi_scene` dan `goobi_materials` dahulu. `goobi_material` mengubah slot yang dipilih, bukan material global. Warna pada slot bertekstur menjadi pengali warna gambar.
- Untuk model besar dengan tekstur, pakai `goobi_asset.py` dan `ASSET.md` dari paket skill di klien yang bisa menjalankan Python dan MCP. File asli dibaca di sisi pengirim. Hanya geometri dan material yang didukung yang masuk, bukan seluruh proyek atau skrip. Model ditambahkan sebagai satu koleksi. Lampu hanya bila dipilih. Jangan mengunggah ke layanan publik untuk mengatasi batas ukuran klien.
- Material dan transfer memerlukan versi baru di **kedua sisi**. Jika tool muncul di server tapi tidak di `goobi_scene.features`, cek APK dan hubungkan ulang. Jangan pairing ulang. Jika AI hanya bisa chat tanpa akses file/biner, gunakan alat warna langsung atau buka `.w3d` manual. Gunakan **Save** di HP setelah meninjau hasil. Pastikan AI diberi izin untuk mengirim data model dan gambar melalui Cloudflare.

## Lampu dan privasi

- **Ketuk Lampu** untuk membandingkan Material Preview dan Render Preview. **Tahan Lampu** untuk mode **Stabil** jika pratinjau gelap atau bergaris; warna dan arah cahaya tetap dari scene, ditambah sedikit cahaya pengisi tanpa bayangan real-time. Tahan lagi untuk kembali. Mode Stabil tidak mengubah material dan bukan setelan render file. Bayangan lampu titik kini punya batas bias minimum untuk mencegah pola belang.
- Izin edit berlaku pada semua klien terotorisasi selama sesi. Hindari dua AI mengedit bersamaan. Nonaktifkan izin setelah selesai atau tekan **Putuskan**. Sambung ulang kembali hanya-baca. Untuk mencabut semua grant OAuth (maksimum 30 hari), saat tersambung pilih **Cabut akses semua AI selain Hermes**. Token utama dan pasangan HP tidak dihapus. Data model yang dikirim, nama, warna dan transformasi scene dapat diproses oleh Cloudflare dan penyedia AI. Akses OAuth tidak memberi hak membaca file HP.

## Pengelola server saja

## A. Perbarui Worker `goobimcp`

Paket ini untuk Worker yang sudah ada di `https://goobimcp.grooxyxy.workers.dev`. Jangan ubah alamat `/mcp` di Hermes. Simpan `GOOBI_TOKEN` yang sudah ada sebagai **Secret** di Cloudflare. Jangan masukkan token ke APK, kode, chat, atau GitHub. ID HP tidak sama dengan token.

`worker.js` **dan** `wrangler.toml` harus dipasang bersama. Versi ini perlu Durable Object SQLite `GoobiRoom` (binding `GOOBI_ROOM`); menempel JavaScript saja ke editor dashboard  tidak cukup. Lihat juga [migrasi Durable Objects](https://developers.cloudflare.com/durable-objects/reference/durable-objects-migrations/).

- **Jika memakai Hermes dari HP:** izinkan konektor akun Cloudflare untuk mengelola Worker ini saja bila ingin dibantu. Koneksi MCP Goobi yang sudah ada hanya dapat memanggil alat, bukan mengubah kode Worker. Minta konfirmasi nama target dan pertahankan secret. Tidak perlu mengirim token.
- **Atau secara manual** dari terminal yang ada Node.js dan akses akun Cloudflare: ekstrak ZIP, masuk folder berisi `wrangler.toml`. Gunakan Wrangler resmi di bawah. `login` membuka otorisasi di browser. Pastikan akun sudah benar, catat versi aktif untuk pemulihan, lalu tinjau hasil dry run. `deploy` mengganti kode aktif. Jangan jalankan untuk Worker lain atau bila ada perubahan yang ingin disimpan. Jangan menghapus binding atau migrasi setelah pemakaian.

```bash
npx wrangler@4.177.0 login
npx wrangler@4.177.0 whoami
npx wrangler@4.177.0 deployments list --name goobimcp
npx wrangler@4.177.0 deploy --dry-run --config wrangler.toml
# hanya jika nama dan akun cocok serta siap mengganti demo
npx wrangler@4.177.0 deploy --config wrangler.toml --keep-vars
```

Periksa alamat dasar lewat browser: cari `name: goobi-native` dan `ready: true`. Status itu baru berarti Worker siap. Dari Hermes refresh daftar alat Goobi bila belum melihat `goobi_guide`. Uji `goobi_bridge_status` di endpoint lama. Jika `ready` salah, cek binding dan Secret di Cloudflare. Jangan menempelkan kredensial di URL.


## Pasangan baru saja

Jika tidak ada pasangan, buka Goobi → MCP → Salin ID HP. Berikan hanya ID publik itu ke pemilik koneksi Hermes yang terotorisasi untuk `goobi_pair_device`. Jangan kirim token, kode atau kunci. Setelah dipasangkan pilih Hubungkan. Jangan mendaftarkan perangkat uji di server produksi.