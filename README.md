# Flashcard Generator

Ubah catatan, rangkuman, PDF teks, atau foto catatan menjadi **flashcard** dan
**kuis pilihan ganda** otomatis memakai Gemini API. Tujuannya: belajar lebih
aktif dengan tanya-jawab, bukan cuma membaca ulang.

Status: **v0.1.0** — 171 test lulus (170 unit test mock + 1 smoke test live).
Repo: <https://github.com/Encruption29/flashcard-generator>.

## Fitur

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
# Unit test (mock, tanpa network)
.venv/bin/pytest

# Smoke test live (memakai kuota; butuh GEMINI_API_KEY di .env)
RUN_LIVE_TESTS=1 .venv/bin/pytest -q
```

Tanpa `RUN_LIVE_TESTS=1`, test live otomatis di-skip dan seluruh test lain tidak
memanggil network.

## Lisensi

Dirilis di bawah [MIT License](LICENSE) © 2026 Raihan Andriyas Prama.

Lihat [`ROADMAP.md`](ROADMAP.md) untuk rencana dan status fase.
