---
name: bedah-video
description: >-
  Bedah/reverse-engineer satu file video secara teknis: bongkar per shot
  (deteksi cut, frame kunci, ritme potong), hook 0-3 detik, teks/subtitle
  layar, suara/narasi (ASR bertimestamp), palet warna, dan deteksi alat
  produksi (CapCut/Remotion/Python/AI video/TTS) dari bukti metadata +
  visual + audio dengan tingkat keyakinan, lalu susun resep tiru ulang dan
  QC. Pakai saat user mengirim file video dan bilang "bedah", "bongkar",
  "reverse engineer video ini", "ini bikinnya pakai apa", "tiru gaya
  video ini", atau minta analisis shot-by-shot. Untuk alasan viral/
  mekanisme konten pakai viral-reverse-engineering; skill ini bedah teknis
  file-nya. Tidak install repo eksternal; alatnya ffmpeg + faster-whisper
  lokal.
metadata:
  version: 1.0.0
---

# Bedah Video — Reverse Engineering Teknis

Tujuan: dari satu file video, hasilkan (1) peta shot per shot, (2) bedah
hook/ritme/teks/suara, (3) dugaan alat produksi **berbukti + tingkat
keyakinan**, (4) resep tiru ulang yang bisa dieksekusi di pipeline kita,
(5) catatan QC. Mekanisme dan teknik yang ditiru, bukan aset orang.

Prinsip keras:
- **Bukti dulu, vonis belakangan.** Setiap klaim alat/teknik wajib
  menunjuk bukti (metadata, frame, waveform, timestamp). Tanpa bukti =
  tulis "belum bisa dipastikan", jangan mengarang.
- **Keyakinan dinyatakan.** Tinggi = bukti langsung (tag encoder, watermark,
  suara TTS khas). Sedang = beberapa petunjuk searah. Rendah = satu
  petunjuk lemah (resolusi/fps pas).
- File hasil unduh platform (FB/TikTok/YT) metadata-nya sudah dibersihkan
  dan di-re-encode: turunkan keyakinan satu tingkat dan katakan itu.

## Langkah 1 — Jalankan skrip bedah

```bash
python3 ~/workspace/custom-skills/bedah-video/scripts/bedah.py VIDEO.mp4 --asr --lang id
```

- `--threshold` sensitivitas deteksi cut (default 0.35). Animasi flat
  dengan perubahan gambar halus (Bangla, slide) sering butuh 0.2-0.25;
  video kamera goyang butuh 0.4-0.5. Kalau jumlah shot terasa salah
  (cek contact sheet), ulangi dengan threshold lain dan catat yang dipakai.
- `--asr` transkrip faster-whisper medium (venv-whisper lokal, offline).
  Bahasa sesuaikan (`id`/`en`). Tanpa audio/narasi, lewati.
- Selain cut, skrip menghitung **perubahan visual** (diff frame 2fps):
  animasi flat latar sama sering ganti elemen tanpa hard cut, scene-detect
  saja mengecilkan ritmenya. Pakai dua angka itu bersama.
- Keluaran: `bedah-<nama>/report.json`, `report.md` (kerangka),
  `frames/` (frame0 + awal/tengah tiap shot), `contact-sheet.jpg`,
  `contact-sheet-2s.jpg` (sampling tiap 2 dtk), `audio.wav`,
  `transcript.json`.

Video dari link: unduh dulu file-nya (yt-dlp bila tersedia) — skill ini
bekerja pada file, bukan menebak dari halaman. Kalau tidak bisa diunduh,
minta file/screenshot ke user, jangan pura-pura sudah menonton.

## Langkah 2 — Baca visualnya sendiri

Skrip memberi angka; mata agent memberi makna. Wajib baca:
1. `contact-sheet.jpg` — peta keseluruhan: gaya visual, konsistensi
   karakter, zona teks, urutan adegan.
2. `frames/frame0.jpg` — thumbnail/hook visual: objek hero, teks,
   ekspresi, terbaca di lebar kecil?
3. Frame awal vs tengah shot kunci — gerakan apa yang terjadi di dalam
   shot (objek bergerak, kamera bergerak, atau gambar diam + zoom).
   **Uji animasi:** bandingkan frame start/mid shot yang sama; kalau hanya
   skala/posisi seluruh gambar berubah = pan/zoom gambar diam, bukan
   animasi bagian. Bagian bergerak independen = rig/animasi asli.
4. Frame di sekitar cut yang mencurigakan (transisi, bleed, flash).

Isi tabel shot di `report.md`: isi visual, teks layar persis, gerakan.

## Langkah 3 — Bedah hook, ritme, teks, suara

- **Hook 0-3 dtk:** frame 0 + kalimat pertama transkrip + jumlah cut di
  3 dtk pertama (dari report.json). Janji apa yang dibuka, jawaban ditahan
  atau langsung diberi, taruhan/konfliknya apa.
- **Ritme:** shot/menit, median durasi shot, pola (metronom rata vs
  akselerasi menjelang payoff), titik payoff di persen durasi berapa,
  apakah akhir loop balik ke awal. Bandingkan cut dengan batas kalimat
  ASR: cut mengikuti narasi atau melawan?
- **Teks/subtitle:** posisi zona, font (sans tebal outline?), kapital,
  chunk per berapa kata, sinkron dengan ucapan (cek timestamp kata),
  teks thumbnail vs subtitle beda gaya?
- **Suara:** narasi manusia vs TTS (intonasi datar, napas tidak ada,
  pengucapan kata asing), musik/SFX, level audio (mean/max dB), jeda
  hening dan fungsinya. Kecepatan bicara: hitung kata transkrip / durasi
  bicara = kata per menit.

## Langkah 4 — Deteksi alat produksi

Gabungkan `alat_produksi.bukti` dari skrip dengan bukti visual/audio:

| Dugaan | Bukti kuat | Bukti pendukung |
|---|---|---|
| CapCut | tag/watermark CapCut, template teks khas | subtitle auto-caption gaya CapCut, transisi preset |
| Remotion / render kode (React) | tag encoder Lavf + fps/resolusi pas | teks vektor tajam, easing matematis, elemen UI |
| Python (PIL/moviepy/manim) | Lavf + bentuk vektor bersih | font sistem (DejaVu/Arial), gerakan linear/easing sederhana, tanpa tekstur |
| AI video (Veo/Kling/Runway/dll) | watermark, metadata generator | morphing, jari/teks kacau, tekstur mimpi, gerakan kamera tidak fisik |
| Gambar AI + animasi sendiri | — | ilustrasi AI (tangan/teks aneh) tapi gerakan bagian-bagian terkontrol, cut bersih |
| Editor manual (Premiere/Resolve) | tag Adobe/Blackmagic | footage kamera asli, color grade, keyframe halus |
| TTS | suara khas (Charon/Edge/ElevenLabs) | tanpa napas, tempo rata, salah baca singkatan |

Video kode (Python/Remotion) paling gampang ditiru persis: semua gerakan
aturan angka — ukur posisi/skala elemen dari frame berurutan, tebak
easing-nya (linear/ease-out/spring), tulis ulang.

Laporan alat: daftar dugaan terurut keyakinan, masing-masing dengan
buktinya. Satu video bisa campuran (gambar AI + Remotion + TTS) — sebut
per lapisan: visual, gerak, suara, edit akhir.

## Langkah 5 — Resep tiru ulang

Tulis resep yang bisa langsung dieksekusi pipeline kita, bukan esai:
- Spesifikasi: resolusi, fps, durasi, jumlah shot, median shot.
- Formula hook + struktur narasi (detik per bagian, titik payoff).
- Gaya visual: palet (dari report), font/teks, zona aman, jenis gerakan.
- Suara: jenis narasi, kecepatan kata/menit, musik/SFX, level target.
- Alat kita yang setara: mis. Remotion Bangla / Python PIL / HyperFrames,
  Charon/Edge TTS, subtitle gaya B — dan yang **tidak** bisa kita tiru
  (mis. AI video region-block) sebut terus terang + penggantinya.
- Yang diubah agar bukan jiplakan: topik, karakter, kalimat, aset sendiri.

## Langkah 6 — QC

Cek dan catat cacat video sumber (buat pelajaran, bukan buat ditiru):
teks overflow/kepotong tepi, subtitle tumpuk, bleed antar-cut, frame
hitam, audio clipping (max dB mendekati 0), silence kepanjangan,
ekspresi/karakter berubah tidak konsisten, payoff telat.

## Format laporan ke user

Ringkas, urutan: (1) ini video apa + angka kunci (durasi, shot, ritme),
(2) hook & struktur, (3) bikinnya pakai apa + keyakinan + bukti terkuat,
(4) resep tiru versi kita, (5) cacat/QC. Tampilkan contact sheet.
Detail shot per shot ada di report.md — jangan tempel semua ke chat.

## Batas jujur

- Deteksi cut scene-based bisa melewatkan dissolve/crossfade lambat dan
  mengira flash/gerakan cepat sebagai cut. Verifikasi shot kunci visual.
- ASR bisa salah dengar nama/istilah; tandai kata yang ragu.
- Dugaan alat dari file unduhan platform selalu lebih lemah daripada file
  asli. Katakan sumber file-nya.
- Satu video = satu contoh. Pola gaya kreator butuh bedah beberapa video.

## Target: tiru semuanya
Bedah wajib sampai resep yang bisa dieksekusi ulang: gaya gambar, palet,
komposisi, gerakan kamera/elemen, transisi, ritme cut, teks/subtitle,
suara/narasi/musik/SFX, dan alat produksi per lapis. Pakai
`sidik_jari_kode` di report.json (frame statis, gerakan kecil halus,
dissolve bertahap, lompatan besar) untuk skor dugaan
Python/Pillow-ffmpeg vs Remotion vs editor manual, selalu dengan alasan
dan catatan bahwa metadata platform sudah dibuang.
