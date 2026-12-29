# Keamanan Sebelum Push ke GitHub

Rencana ini disusun supaya keempat proyek aman dijadikan repo publik (atau
privat) di GitHub. Aturannya berlaku untuk semua proyek di folder ini.

## Aturan wajib

1. **Jangan pernah commit API key.**
   - API key hanya dibaca dari environment variable `GEMINI_API_KEY` (via `.env`
     lokal yang di-gitignore, atau `export` di shell).
   - `.env.example` hanya berisi nama variabel tanpa nilai:
     ```
     GEMINI_API_KEY=
     ```
   - Key tidak boleh muncul di kode, argumen CLI, log, pesan error, screenshot,
     README, issue, atau commit message.
   - Jangan pernah mencetak isi environment atau header request saat error.

2. **`.gitignore` dibuat sebelum `git add` pertama.** Minimal:
   ```gitignore
   .venv/
   __pycache__/
   *.py[cod]
   .pytest_cache/
   .env
   .env.*
   !.env.example
   out/
   *.log
   history.json
   .DS_Store
   ```

3. **Data contoh harus fiktif/netral.**
   - Catatan flashcard: pakai materi umum (biologi dasar, sejarah, dsb.).
   - Log error: buat error sintetis; jangan pakai log asli yang ada path
     pengguna, token, email, atau data pelanggan.
   - Produk: nama & deskripsi karangan; jangan data pembeli asli.
   - Resep: bahan umum; jangan data kesehatan pribadi.
   - Output demo di README harus sudah diperiksa bebas data pribadi.

4. **Test tidak memanggil API sungguhan secara default.**
   - Unit test memakai respons Gemini tiruan (mock).
   - Smoke test live hanya jalan jika `RUN_LIVE_TESTS=1` dan key tersedia.
   - CI (kalau nanti ditambahkan) tidak pernah menyimpan API key dan tidak
     menjalankan live test.

5. **Jangan simpan data pengguna di repo.**
   - Output default ke stdout; file output (`-o`) masuk folder yang di-ignore
     atau dipilih pengguna di luar repo.
   - Fitur riwayat/history (kalau ada) disimpan di luar repo atau di-ignore.

6. **Lisensi & identitas.**
   - Proyek ini memakai MIT License (© 2026 Raihan Andriyas Prama); lihat
     `LICENSE`.
   - Jangan mencantumkan alamat/email pribadi di README kalau tidak perlu.

## Checklist sebelum `git push` (lakukan tiap proyek / tiap rilis)

- [ ] `git status` bersih; tidak ada file `.env` atau output lokal yang ikut.
- [ ] `git ls-files | grep -iE '(^|/)\.env($|\.)'` → hanya `.env.example`.
- [ ] `git grep -nE 'AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}'`
      → kosong.
- [ ] `git grep -nE 'GEMINI_API_KEY\s*=\s*[^ ]'` → tidak ada nilai key.
- [ ] Cek riwayat: `git log -p | grep -nE 'AIza[0-9A-Za-z_-]{20,}'` → kosong.
- [ ] Opsional: jalankan `gitleaks detect` / `detect-secrets scan` sebelum push.
- [ ] `pytest` lulus tanpa network (mock).
- [ ] README tidak memuat data pribadi; contoh output sudah diperiksa.
- [ ] `.env.example` ada, `.env` tidak ada di repo.

## Kalau API key tidak sengaja ter-push

1. **Cabut/rotate key segera** di Google AI Studio (buat key baru, hapus yang lama).
2. Baru bersihkan riwayat git (git filter-repo / BFG) — tapi key lama tetap
   anggap bocor karena sudah pernah ada di GitHub.
3. Periksa penggunaan tak wajar di dashboard AI Studio/Google Cloud.

## Catatan privasi free tier

Free tier Gemini memakai input/output untuk meningkatkan produk Google dan
reviewer manusia bisa membacanya. Karena itu alat-alat ini:

- memberi peringatan singkat saat pertama dijalankan,
- tidak menganjurkan pemakaian untuk data pribadi/rahasia,
- `error-translator` menyensor token/password sebelum mengirim log ke API.
- `flashcard-generator` mengirim catatan/gambar ke Gemini; jangan pakai bahan
  berisi data pribadi atau rahasia.
