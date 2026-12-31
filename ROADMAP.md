# Roadmap — Flashcard Generator

Status: v0.1.0 CLI + **versi web live** di
<https://flashcard-generator-beige.vercel.app>, sudah di-push ke
[`Encruption29/flashcard-generator`](https://github.com/Encruption29/flashcard-generator)
(publik, MIT).

Tujuan akhir: CLI `flashcard` yang mengubah catatan jadi flashcard/kuis dalam
beberapa format, tahan terhadap error API, dan terdokumentasi — lalu versi web
yang bisa dicoba tanpa install.

## Non-goal (untuk versi awal CLI)

- Bukan aplikasi web/HP. *(Versi web menyusul di Fase 6.)*
- Tidak ada akun, database, atau cloud sendiri.
- Tidak menyimpan catatan pengguna di mana pun selain file output yang diminta.

## Fase 0 — Persiapan

- [x] Buat `.venv` dan `requirements.txt` (`google-genai`, `pytest`, `python-dotenv`, `pypdf`).
- [x] `.gitignore` (`.venv/`, `.env`, `__pycache__/`, `out/`).
- [x] `.env.example` berisi `GEMINI_API_KEY=`.
- [x] Kerangka `cli.py` dengan `argparse` + `--help` jalan tanpa API key.

**Selesai kalau:** `flashcard --help` (atau `python -m flashcard --help`)
menampilkan semua opsi.

## Fase 1 — MVP CLI

- [x] Baca input dari `--text` atau file `.txt`/`.md`.
- [x] Prompt Gemini: hasilkan N flashcard, paksa output JSON valid.
- [x] Tampilkan hasil sebagai Markdown di terminal.
- [x] `--count` dan `--format md|json`.

**Selesai kalau:** catatan 1 halaman menghasilkan ≥10 flashcard relevan.
(terverifikasi lewat mock test; verifikasi live menunggu API key).

## Fase 2 — Validasi & ketahanan

- [x] Parser JSON toleran (lepaskan code fence ```json, ambil array).
- [x] Validasi field wajib (`front`, `back`, `tag`).
- [x] Retry backoff untuk 429/5xx; pesan khusus untuk limit harian habis.
- [x] Batas panjang input (default 20.000 karakter) dengan peringatan.
- [x] Pesan error ramah jika `GEMINI_API_KEY` tidak ada.

**Selesai kalau:** input tidak valid/terlalu panjang/limit habis tidak
menghasilkan traceback mentah. (tercakup unit test CLI).

## Fase 3 — Fitur inti kedua (kuis & ekspor)

- [x] `--mode quiz`: pilihan ganda + kunci + penjelasan.
- [x] `--mode both`.
- [x] Renderer `csv` dan `tsv` (format impor Anki).
- [x] `-o FILE` untuk menyimpan output; `--json` untuk output mesin.

**Selesai kalau:** hasil bisa diimpor ke Anki dari TSV dan dibuka di editor CSV.
(format TSV & CSV diuji lewat unit test).

## Fase 4 — Input lanjutan

- [x] Dukung `.pdf` (teks) dengan ekstraksi teks ringan (`pypdf`).
- [x] Dukung foto catatan (input gambar multimodal Gemini).
- [x] `--tag` default dan `--lang` (default `id`).

**Selesai kalau:** PDF contoh dan 1 foto catatan menghasilkan kartu yang benar.
(menunggu verifikasi live dengan API key).

## Fase 5 — Uji & rilis

- [x] Unit test: parser JSON, renderer md/csv/tsv, validasi schema (mock Gemini).
- [x] Satu smoke test manual terdokumentasi (pakai kuota nyata) — lulus
      `RUN_LIVE_TESTS=1 .venv/bin/pytest -q` (171 passed, termasuk live test).
- [x] README final + contoh output.
- [x] Tag `v0.1.0`.

**Selesai kalau:** `pytest` hijau dan README bisa diikuti orang lain dari nol.
Total: 171 passed (170 mock + 1 live).

## Push-ready ke GitHub (wajib sebelum push)

- [x] `.gitignore` mencakup `.env`, `.venv/`, `out/`, `__pycache__/`, `*.log`.
- [x] Hanya `.env.example` yang masuk repo; `.env` tidak pernah di-commit.
- [x] Contoh input/output di README memakai data fiktif/netral.
- [x] Unit test lulus tanpa network; live test di-skip kecuali `RUN_LIVE_TESTS=1`.
- [x] Jalankan checklist di `KEAMANAN-GITHUB.md` (scan API key & riwayat).

## Fase 6 — Versi web (setelah v0.1.0)

- [x] Frontend `web/` (Vite 7 + Tailwind CSS v4 + vanilla JS, font self-hosted
      Fraunces/Inter/JetBrains Mono) — arah visual meja belajar dengan kartu
      indeks.
- [x] Backend web `src/flashcard/web.py`: validasi, sensor rahasia, potong
      catatan, rate limit best-effort (6/menit per IP, 80/hari), ekspor
      md/json/csv/tsv memakai renderer CLI.
- [x] Serverless function `api/generate.py`, server lokal
      `scripts/web_server.py` (port 8788), `vercel.json`, `.vercelignore`.
- [x] UI: form catatan (tempel + impor `.txt`/`.md`), 3 contoh, mode
      flashcard/kuis/keduanya, jumlah 1–20, bahasa, tag, pilihan model; panel
      hasil dengan kartu interaktif (balik, pindah, acak, keyboard), kuis
      4 opsi dengan skor, dan ekspor salin/unduh.
- [x] Aksesibilitas: ARIA tabs, `aria-live`, fokus terkelola, tombol minimal
      44px, `prefers-reduced-motion`, CSP ketat tanpa inline script/style.
- [x] `tests/test_web.py` (48 test) — total 218 mock test lulus + 1 live test.
- [x] Deploy Vercel produksi dengan `GEMINI_API_KEY` di environment server:
      <https://flashcard-generator-beige.vercel.app> (project Vercel
      `flashcard-generator`, terhubung ke repo GitHub).
- [x] Verifikasi live: halaman, API, header keamanan, `.env` 404, `.env.local`
      404, uji browser desktop/mobile tanpa error console.
- [x] Update README, ROADMAP, dan dokumen workspace.

**Selesai kalau:** pengguna bisa menempel catatan di situs publik, mendapat
kartu/kuis, dan mengunduh ekspor tanpa menyentuh terminal. (terverifikasi)
