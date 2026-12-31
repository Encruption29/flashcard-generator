# Flashcard Generator

Ubah catatan, rangkuman, PDF teks, atau foto catatan menjadi **flashcard** dan
**kuis pilihan ganda** otomatis memakai Gemini API. Tujuannya: belajar lebih
aktif dengan tanya-jawab, bukan cuma membaca ulang.

Dua cara pakai:

- **Web (coba online):** <https://flashcard-generator-beige.vercel.app> —
  tempel catatan atau impor `.txt`/`.md`, balik kartu, kerjakan kuis, lalu
  salin/unduh ekspor. Gratis, tanpa install.
- **CLI** — `flashcard` di terminal, dengan API key Gemini milikmu sendiri;
  mendukung PDF berteks dan foto catatan.

Status: **v0.1.0 CLI + versi web live** (Vite + Tailwind CSS v4 + fungsi
serverless Vercel). 218 unit test mock lulus + 1 smoke test live (di-skip
kecuali `RUN_LIVE_TESTS=1`). Detail web ada di bagian [Versi web](#versi-web).
Repo: <https://github.com/Encruption29/flashcard-generator>.

## Versi web

Demo produksi: **<https://flashcard-generator-beige.vercel.app>**

Kode web ada di `web/` (frontend), `api/generate.py` (serverless function
Vercel), dan `src/flashcard/web.py` (validasi, sensor rahasia, rate limit,
ekspor). Browser memanggil `POST /api/generate`; `GEMINI_API_KEY` hanya dibaca
di server — tidak pernah dikirim ke browser.

Fitur web:

- Input tempel teks atau impor `.txt`/`.md` (dibaca di browser, tidak
  diunggah), maksimal 20.000 karakter; 3 contoh siap pakai (Biologi,
  Informatika, Astronomi).
- Mode Flashcard, Kuis, atau Keduanya; jumlah 1–20; bahasa `id`/`en`; tag
  opsional (maks 50 karakter); pilihan model Cepat (Flash Lite) / Lebih teliti
  (Flash).
- Hasil langsung bisa dipakai: kartu bisa dibalik, pindah kartu, dan diacak
  (tombol panah keyboard); kuis 4 opsi dengan umpan balik, penjelasan, skor,
  dan tombol ulangi.
- Ekspor Markdown, JSON, CSV, TSV siap Anki; mode Keduanya hanya Markdown dan
  JSON. Salin atau unduh per format.
- Pembersihan yang sama dengan CLI: sensor rahasia dan pemotongan catatan ke
  20.000 karakter. Jika Gemini mengembalikan item lebih sedikit dari yang
  diminta, halaman memberi catatan.
- Batas permintaan best-effort per IP (6/menit) dan harian (80/hari) yang
  disimpan di memori instance serverless. Tidak ada database atau riwayat.
- PDF dan gambar belum didukung di web — pakai CLI.
- CSP ketat, font self-hosted (Fraunces, Inter, JetBrains Mono), tanpa CDN,
  tanpa inline script/style.

### Jalankan lokal

Prasyarat: Python 3.11+ (di mesin ini 3.14), Node.js 20+ (di mesin ini v26,
ada di `~/node/bin`), dan `.env` berisi `GEMINI_API_KEY` seperti pada bagian
instalasi CLI.

```bash
# Build frontend sekali (atau setiap kali kode web berubah)
export PATH="$HOME/node/bin:$PATH"
npm --prefix web ci
npm --prefix web run build

# Jalankan server lokal: static web/dist + API /api/generate
.venv/bin/python scripts/web_server.py --port 8788
# buka http://127.0.0.1:8788
```

Untuk pengembangan UI dengan HMR Vite (proxy `/api` ke 8788):

```bash
# Terminal 1 — backend/API di port 8788
.venv/bin/python scripts/web_server.py --port 8788

# Terminal 2 — Vite dev server
export PATH="$HOME/node/bin:$PATH"
npm --prefix web run dev
```

### Deploy ke Vercel

Repo sudah menyertakan `vercel.json` (build frontend ke `web/dist`, fungsi
`api/generate.py`, header keamanan) dan `.vercelignore` (`.env` tidak ikut
terunggah).

1. Import repo GitHub ini di Vercel, atau jalankan `npx vercel --prod` dari root
   repo.
2. Tambahkan environment variable `GEMINI_API_KEY` di Project Settings →
   Environment Variables (Production; tambahkan Preview bila perlu). Jangan
   pernah menaruh key di file yang di-commit.
3. Deploy. Vercel membangun frontend lewat `npm --prefix web ci && npm --prefix
   web run build` dan memasang dependensi Python dari `requirements.txt` untuk
   fungsi `api/generate.py`. Setelah mengubah environment variable di Vercel,
   deploy ulang agar nilai baru dipakai fungsi.

Catatan: `vercel link` membuat `.env.local` (berisi token OIDC Vercel) di mesin
lokal; file itu sudah di-gitignore dan di-`.vercelignore`.

Endpoint fungsi: `POST /api/generate` dengan body JSON
`{"notes": "...", "mode": "flashcard|quiz|both", "count": 8, "lang": "id", "tag": "Biologi", "model": "gemini-3.5-flash-lite"}`.
Batasan: catatan dipotong ke 20.000 karakter (input mentah maks 50.000),
body maks 128 KB, `count` 1–20, `tag` maks 50 karakter.

## Fitur CLI

- **Input**: `--text`, stdin (pipa), file `.txt`/`.md`/`.markdown`, PDF berteks,
  atau gambar catatan `.png`/`.jpg`/`.jpeg`/`.webp`.
- **Mode**: `flashcard` (default), `quiz` pilihan ganda 4 opsi + kunci +
  penjelasan, atau `both`.
- **Format output**: Markdown (`md`), JSON (`json`), CSV (`csv`), dan TSV siap
  impor Anki (`tsv`).
- `--count` 1–50, `--lang id|en`, `--tag` default, `--max-chars`, `-o FILE`.
- Retry otomatis untuk 429/5xx dengan pesan khusus jika kuota harian habis.
- Tanpa API key: `--help`/`--version` tetap jalan; perintah lain gagal dengan
  pesan ramah (tanpa traceback).

## Instalasi

```bash
cd ~/Projects/gemini-mini-tools/flashcard-generator
python3 -m venv .venv
.venv/bin/pip install -e .
```

Siapkan API key (gratis dari <https://aistudio.google.com/apikey>):

```bash
cp .env.example .env
chmod 600 .env
# edit .env lalu isi GEMINI_API_KEY=...
```

Atau lewat environment: `export GEMINI_API_KEY=...` (environment menang atas
`.env`). `.env` sudah di-gitignore dan tidak boleh di-commit.

## Cara pakai

```bash
# Dari teks yang ditempel
flashcard --text "Fotosintesis adalah proses tumbuhan mengubah cahaya matahari, air, dan karbon dioksida menjadi glukosa dan oksigen." --count 5 --format md

# Dari file catatan ke file Markdown
flashcard notes.md --count 10 -o out/flashcards.md

# Impor Anki: TSV tanpa header (front<TAB>back<TAB>tag)
flashcard notes.md --count 20 --format tsv -o out/anki.tsv

# Kuis pilihan ganda dalam JSON
flashcard notes.md --mode quiz --count 5 --format json

# Flashcard + kuis sekaligus
flashcard notes.md --mode both --count 5 --json

# PDF berteks atau foto catatan
flashcard materi.pdf --count 10
flashcard foto-catatan.jpg --count 10 --format md

# Dari stdin
cat notes.md | flashcard --count 10 --format json
```

Kalau `-o` tidak diberikan, hasil dicetak ke stdout. Pesan informasi, peringatan,
dan error dicetak ke stderr. Pakai `-q` untuk membisukan info dan `-v` untuk
detail tambahan.

### Opsi

| Opsi | Keterangan |
|---|---|
| `FILE` | file `.txt`/`.md`/`.markdown`, `.pdf`, atau gambar; `-` = stdin (boleh juga tanpa argumen jika ada pipa) |
| `--text TEXT` | catatan langsung sebagai teks (tidak bisa digabung dengan `FILE`) |
| `--count N` | jumlah flashcard/soal per jenis, 1–50 (default 10) |
| `--mode flashcard\|quiz\|both` | jenis keluaran (default `flashcard`) |
| `--format md\|json\|csv\|tsv` | format keluaran (default `md`) |
| `--json` | alias `--format json` |
| `--lang id\|en` | bahasa isi flashcard/kuis (default `id`) |
| `--tag TAG` | tag default untuk semua flashcard (maks 50 karakter) |
| `--model MODEL` | model Gemini (default `gemini-3.5-flash-lite`) |
| `--max-chars N` | batas karakter catatan yang dikirim (default 20000) |
| `-o, --output FILE` | simpan output ke file; folder dibuat otomatis; `-` = stdout |
| `-q, --quiet` | sembunyikan pesan informasi |
| `-v, --verbose` | tampilkan info tambahan (token tetap disensor) |

`--mode both` hanya mendukung `--format md` atau `json`. Format `csv`/`tsv`
hanya untuk satu jenis keluaran.

## Contoh output

Data contoh bersifat umum/fiktif (biologi dasar).

Flashcard Markdown:

```markdown
# Flashcards

## 1. Apa fungsi mitokondria?

**Jawaban:** Menghasilkan energi (ATP) untuk sel.

**Tag:** biologi
```

Kuis JSON:

```json
[
  {
    "question": "Organel mana yang menghasilkan ATP?",
    "options": ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
    "answer": "Mitokondria",
    "explanation": "Mitokondria adalah tempat respirasi sel yang menghasilkan ATP."
  }
]
```

CSV flashcard memakai header `front,back,tag`; CSV kuis memakai header
`question,option_a,option_b,option_c,option_d,answer,explanation`. TSV
flashcard ditulis **tanpa header** agar langsung bisa diimpor ke Anki
(`front<TAB>back<TAB>tag`); baris baru di dalam teks diubah menjadi `<br>` dan
spasi pada tag menjadi `_`.

## Model & kuota

- Default `gemini-3.5-flash-lite` — free tier, sekitar 15 request/menit dan
  500/hari.
- Opsi kualitas `gemini-3.8-flash` — free tier, sekitar 5 request/menit dan
  20/hari; pakai `--model gemini-3.8-flash`.
- Satu permintaan menghasilkan banyak kartu sekaligus, jadi kuota harian jarang
  terpakai untuk pemakaian pribadi. Kuota harian reset sekitar pukul 15:00 WIB.

## Batasan

- PDF hanya diekstrak teksnya; PDF hasil scan harus dikirim sebagai gambar.
- PDF/teks maksimal 20 MB, gambar maksimal 10 MB, satu gambar per perintah.
- Teks catatan dipotong ke `--max-chars` (default 20.000 karakter) dengan
  peringatan di stderr.
- PDF berpassword tidak didukung; hapus password dulu.
- `-o FILE` menimpa file yang sudah ada.
- Jika Gemini mengembalikan item lebih sedikit dari `--count`, CLI memberi
  peringatan dan memakai jumlah yang tersedia.

## Catatan keamanan & privasi

- **Free tier Gemini**: Google dapat memakai input/output untuk meningkatkan
  produk dan reviewer manusia bisa membacanya. Jangan kirim catatan berisi data
  pribadi, rahasia, atau nilai ujian asli.
- API key hanya dibaca dari `GEMINI_API_KEY` (environment atau `.env` lokal
  mode 600 yang di-gitignore). Key tidak pernah dicetak; detail error internal
  disensor sebelum ditampilkan.
- Catatan tidak disimpan oleh alat ini; hanya dikirim ke Gemini saat perintah
  dijalankan. Output hanya ditulis ke stdout atau file yang kamu pilih.
- Checklist lengkap sebelum push ada di [`KEAMANAN-GITHUB.md`](KEAMANAN-GITHUB.md).

## Development & test

```bash
# Unit test (mock, tanpa network) — termasuk test backend web
.venv/bin/pytest

# Build frontend
export PATH="$HOME/node/bin:$PATH"
npm --prefix web run build

# Smoke test live (memakai kuota; butuh GEMINI_API_KEY di .env)
RUN_LIVE_TESTS=1 .venv/bin/pytest -q
```

Tanpa `RUN_LIVE_TESTS=1`, test live otomatis di-skip dan seluruh test lain tidak
memanggil network. Total: 218 mock test lulus + 1 test live.

## Lisensi

Dirilis di bawah [MIT License](LICENSE) © 2026 Raihan Andriyas Prama.

Lihat [`ROADMAP.md`](ROADMAP.md) untuk rencana dan status fase.
