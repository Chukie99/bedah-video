# Bedah Video — Reverse Engineering Teknis

Skill untuk membedah satu file video secara teknis: bongkar per shot,
hook 0–3 detik, ritme potong, teks/subtitle, suara/narasi, palet warna,
dan deteksi alat produksi (CapCut / Remotion / Python / AI video / TTS)
dari bukti metadata + visual + audio, lengkap dengan tingkat keyakinan.
Hasil akhirnya resep tiru ulang yang bisa dieksekusi, bukan tebakan.

Prinsipnya: **bukti dulu, vonis belakangan.** Setiap dugaan alat wajib
menunjuk buktinya; tanpa bukti ditulis "belum bisa dipastikan".

## Isi

- `SKILL.md` — workflow lengkap untuk agent (shot-by-shot, hook, ritme,
  teks, suara, tabel bukti alat produksi, resep, QC).
- `scripts/bedah.py` — metadata (ffprobe), deteksi cut, deteksi perubahan
  visual, ekstrak frame kunci, contact sheet, palet warna, statistik
  audio, bukti alat dari metadata. Keluaran `report.json` + `report.md`.
- `scripts/asr.py` — transkrip faster-whisper lokal, timestamp per kata.

## Pakai

Butuh `ffmpeg`/`ffprobe` di PATH dan Python 3.

```bash
python3 scripts/bedah.py VIDEO.mp4 --lang id
```

Transkrip suara (opsional, butuh `faster-whisper`):

```bash
pip install faster-whisper
python3 scripts/bedah.py VIDEO.mp4 --asr --lang id
```

Kalau faster-whisper ada di venv lain, arahkan lewat `WHISPER_PYTHON`:

```bash
WHISPER_PYTHON=/path/ke/venv/bin/python python3 scripts/bedah.py VIDEO.mp4 --asr --lang id
```

`--threshold` mengatur sensitivitas deteksi cut (default 0.35; animasi
flat sering butuh 0.2–0.25, video kamera goyang 0.4–0.5).

## Batas jujur

- File unduhan platform (FB/TikTok/YT) metadata-nya sudah dibersihkan:
  dugaan alat jadi lebih lemah, dan skill ini menyatakannya.
- Dissolve lambat bisa lolos deteksi cut; ASR bisa salah dengar istilah.
- Yang ditiru mekanismenya, bukan aset orang.
