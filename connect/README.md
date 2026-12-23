# Raut 3D — MCP lokal

Anda perlu APK, kabel USB data, komputer tepercaya dengan [Platform Tools (adb)](https://developer.android.com/tools/releases/platform-tools) dan Python 3.9+ di PATH. `bridge.py` hanya menggunakan pustaka standar Python. Tidak perlu API key di APK. Pratinjau HTML tidak membuka port.

1. Aktifkan *USB debugging* di **Opsi developer** Android. Hubungkan komputer milik Anda dan setujui koneksinya di HP. Jalankan `adb devices` dan periksa satu HP berstatus `device`. Jangan izinkan komputer publik.
2. Buka **Raut 3D → MCP → Aktifkan**. Awalnya hanya baca. Untuk menyunting, centang **Izinkan klien mengubah dan menghapus objek**. Izin ini berlaku untuk semua klien yang memiliki token sesi tersebut. Simpan cadangan `.raut` sebelum memberi izin.
3. Di komputer, dari folder yang memuat `bridge.py`, jalankan:

   ```sh
   adb forward tcp:8765 tcp:8765
   python3 bridge.py --pair
   ```

   Di Windows ganti `python3` dengan `python` jika perlu. Ketik token sesi **hanya pada prompt tersembunyi di terminal lokal**. Bukan token GitHub atau kunci penyedia AI. Jangan kirim di chat. Token disimpan di `~/.raut3d/session` untuk digunakan proses lokal dengan akun yang sama. Tutup panel MCP di HP dengan **Selesai**, tetapi tetap tampilkan editor.
4. Pilih klien:

   - **[Claude Desktop](https://modelcontextprotocol.io/docs/2025-11-25/develop/connect-local-servers)**: Settings → Developer → Edit Config. Gabungkan entri `raut` dari `claude_desktop_config.example.json` ke dalam `mcpServers`, jangan hapus entri lain. Ganti `command` dan path skrip dengan path absolut di komputer. Contoh Windows: `"command": "python", "args": ["C:\\Goobi\\connect\\bridge.py"]`. Tutup sepenuhnya dan buka kembali Claude Desktop.
   - **[OpenAI Codex](https://developers.openai.com/codex/mcp/)**: jalankan `codex mcp add raut -- python3 /path/absolut/connect/bridge.py`, lalu `codex mcp list`. Atau gabungkan `codex.example.toml` ke `~/.codex/config.toml` setelah menyesuaikan path, bukan keduanya. Buka sesi baru.
   - **Klien MCP di HP** yang menerima Streamable HTTP: `http://127.0.0.1:8765/mcp`, bearer token dari panel. Pastikan editor tetap terlihat, misalnya layar terbagi. Server ini memakai POST JSON stateless; tidak menyediakan SSE GET. **ChatGPT web tidak dapat terhubung langsung ke localhost HP.** [Dokumentasi OpenAI](https://help.openai.com/en/articles/12584461-developer-mode-and-custom-mcp-connectors-for-chatgpt) menjelaskan persyaratan konektor jarak jauh atau Secure MCP Tunnel. Paket ini tidak membuka terowongan ke internet. Codex bukan aplikasi ChatGPT Android.
5. Coba: *“Gunakan `scene_info` dari Raut. Berapa objek yang ada?”* Lalu mulai proyek kosong, beri izin edit dan coba: *“Buat balok biru ukuran [3,1,2] di [0,0.5,0] dan lubangi tengahnya dengan tabung ukuran [0.7,2,0.7] di posisi yang sama. Gunakan `boolean_mesh` subtract dengan ID balok sebagai objek pertama.”*
6. Selesai: pilih **Matikan MCP**. Hapus token di komputer dengan `python3 bridge.py --forget`, jalankan `adb forward --remove tcp:8765`, cabut USB dan matikan USB debugging bila tidak digunakan.

**Privasi.** Server hanya terikat pada loopback, mati saat aktivitas Android dihentikan (`onStop`), dan token diganti saat diaktifkan kembali. Klien desktop dapat mengirim data proyek ke penyedia AI. Jika panel file Android membuat aplikasi tak terlihat atau token berubah, aktifkan lagi dan ulangi `--pair`. Bila aplikasi menolak perubahan, tutup dialog dan akhiri drag. Jika permintaan terputus, baca `scene_info` sebelum mengulangi agar objek tidak terduplikasi.

**Perintah.** `scene_info` membaca ringkasan tanpa daftar vertex, `create_object` membuat satu solid, `edit_object` mengatur transformasi absolut/nama/warna/visibilitas, `duplicate_object` menyalin, `delete_object` menghapus, `boolean_mesh` melebur dua solid menjadi satu objek, `history` membatalkan atau mengulangi perubahan. Ekspor berkas tetap manual dari HP. Tidak ada perintah shell atau operasi berkas lewat MCP.
