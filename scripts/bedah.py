#!/usr/bin/env python3
"""Bedah video: metadata, deteksi shot, ekstrak frame, statistik audio,
palet warna, dan bukti alat produksi. Tanpa dependensi eksternal selain
ffmpeg/ffprobe dan Pillow (opsional, untuk contact sheet + palet).

Pakai:
  python3 bedah.py VIDEO [--out DIR] [--threshold 0.35] [--asr] [--lang id]

Keluaran di DIR (default: ./bedah-<nama>/):
  report.json       semua data terstruktur
  report.md         kerangka laporan siap diisi analisis
  frames/           frame awal+tengah tiap shot + frame 0
  contact-sheet.jpg grid semua frame tengah shot (bila Pillow ada)
  audio.wav         audio mono 16kHz (bila ada stream audio)
  transcript.json   hasil ASR (bila --asr)
"""
import argparse, json, math, os, re, subprocess, sys
from pathlib import Path

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

def ffprobe(path):
    r = run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
             "-of", "json", str(path)])
    if r.returncode != 0:
        sys.exit(f"ffprobe gagal: {r.stderr.strip()}")
    return json.loads(r.stdout)

def scene_cuts(path, threshold):
    """Deteksi hard cut via filter scene ffmpeg. Balik list detik cut."""
    r = run(["ffmpeg", "-i", str(path),
             "-filter:v", f"select='gt(scene,{threshold})',showinfo",
             "-f", "null", "-"])
    cuts = []
    for m in re.finditer(r"pts_time:([0-9.]+)", r.stderr):
        t = float(m.group(1))
        if t > 0.05:
            cuts.append(round(t, 3))
    # gabung cut yang terlalu rapat (<0.2 dtk = satu transisi)
    merged = []
    for t in cuts:
        if not merged or t - merged[-1] >= 0.2:
            merged.append(t)
    return merged

def extract_frame(path, t, out, width=540):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path),
         "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(out)])
    return out.exists()

def audio_stats(path):
    stats = {}
    r = run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"])
    for key, pat in [("mean_db", r"mean_volume:\s*(-?[0-9.]+) dB"),
                     ("max_db", r"max_volume:\s*(-?[0-9.]+) dB")]:
        m = re.search(pat, r.stderr)
        if m:
            stats[key] = float(m.group(1))
    r = run(["ffmpeg", "-i", str(path), "-af",
             "silencedetect=noise=-40dB:d=0.4", "-f", "null", "-"])
    silences, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m:
            start = float(m.group(1))
        m = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line)
        if m and start is not None:
            silences.append({"start": round(start, 2),
                             "end": round(float(m.group(1)), 2),
                             "dur": round(float(m.group(2)), 2)})
            start = None
    stats["silences"] = silences
    return stats

def visual_changes(path, out_dir, fps=2, diff_threshold=12.0):
    """Perubahan visual nyata (elemen ganti walau latar sama) via diff
    frame berurutan. Penting untuk animasi flat: scene-detect ffmpeg
    menganggap ganti elemen di latar sama bukan cut."""
    try:
        from PIL import Image
    except ImportError:
        return [], []
    sdir = out_dir / "samples"
    sdir.mkdir(exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(path),
         "-vf", f"fps={fps},scale=144:-2", "-q:v", "5",
         str(sdir / "s%04d.jpg")])
    files = sorted(sdir.glob("s*.jpg"))
    changes, prev = [], None
    for i, f in enumerate(files):
        im = Image.open(f).convert("L")
        px = list(im.getdata())
        if prev is not None and len(px) == len(prev):
            diff = sum(abs(a - b) for a, b in zip(px, prev)) / len(px)
            if diff >= diff_threshold:
                changes.append({"t": round(i / fps, 2),
                                "diff": round(diff, 1)})
        prev = px
    # gabung perubahan rapat (<1 dtk) ambil yang terbesar
    merged = []
    for c in changes:
        if merged and c["t"] - merged[-1]["t"] < 1.0:
            if c["diff"] > merged[-1]["diff"]:
                merged[-1] = c
        else:
            merged.append(c)
    return merged, files


def code_fingerprint(sample_files, fps=2):
    """Sidik jari render kode dari deret diff antar-sample:
    frame statis persis, dissolve bertahap, gerakan halus konstan.
    Skor dugaan Python/Pillow-ffmpeg vs Remotion vs editor manual."""
    try:
        from PIL import Image
    except ImportError:
        return {}
    diffs=[]; prev=None
    for f in sample_files:
        px=list(Image.open(f).convert("L").resize((96,54)).getdata())
        if prev is not None:
            diffs.append(sum(abs(a-b) for a,b in zip(px,prev))/len(px))
        prev=px
    if not diffs: return {}
    n=len(diffs)
    statis=sum(1 for d in diffs if d<0.5)/n
    kecil=sum(1 for d in diffs if 0.5<=d<6)/n
    sedang=sum(1 for d in diffs if 6<=d<20)/n
    besar=sum(1 for d in diffs if d>=20)/n
    # dissolve: rentetan diff sedang berurutan >=3 sample
    rentet=maks=0
    for d in diffs:
        rentet=rentet+1 if 2<=d<25 else 0
        maks=max(maks,rentet)
    skor={"python_pillow_ffmpeg":0,"remotion":0,"editor_manual":0}
    alasan=[]
    if statis>0.25:
        skor["python_pillow_ffmpeg"]+=2; alasan.append(f"{statis:.0%} sample nyaris statis persis (gambar diam digerakkan kode)")
    if maks>=3:
        skor["python_pillow_ffmpeg"]+=2; skor["remotion"]+=1
        alasan.append(f"dissolve bertahap {maks/fps:.1f} dtk (crossfade programatik)")
    if kecil>0.35:
        skor["python_pillow_ffmpeg"]+=1; skor["remotion"]+=2
        alasan.append(f"{kecil:.0%} gerakan kecil halus konstan (pan/zoom/easing kode)")
    if besar>0.08:
        skor["editor_manual"]+=2; alasan.append(f"{besar:.0%} lompatan visual besar (hard cut editor)")
    if statis<0.05 and kecil<0.2:
        skor["editor_manual"]+=1; alasan.append("hampir tidak ada frame statis")
    urut=sorted(skor.items(),key=lambda x:-x[1])
    return {"sample_statis":round(statis,3),"gerakan_kecil":round(kecil,3),
      "perubahan_sedang":round(sedang,3),"lompatan_besar":round(besar,3),
      "dissolve_terpanjang_dtk":round(maks/fps,1),
      "skor_dugaan":skor,"dugaan_terkuat":urut[0][0],"alasan":alasan,
      "catatan":"skor sidik jari visual, bukan vonis; metadata platform sudah dibuang"}

def palette(frame_paths, n=6):
    try:
        from PIL import Image
    except ImportError:
        return []
    colors = {}
    for p in frame_paths:
        try:
            im = Image.open(p).convert("RGB").resize((80, 80))
            q = im.quantize(colors=16)
            pal = q.getpalette()
            for count, idx in sorted(q.getcolors(), reverse=True)[:4]:
                r, g, b = pal[idx*3:idx*3+3]
                # bulatkan ke kelipatan 16 biar warna mirip menyatu
                key = "#%02x%02x%02x" % (r & 0xF0, g & 0xF0, b & 0xF0)
                colors[key] = colors.get(key, 0) + count
        except Exception:
            pass
    return [c for c, _ in sorted(colors.items(), key=lambda x: -x[1])[:n]]

def contact_sheet(frame_paths, labels, out, cols=5, thumb_w=216):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    thumbs = []
    for p, lab in zip(frame_paths, labels):
        im = Image.open(p).convert("RGB")
        h = int(im.height * thumb_w / im.width)
        im = im.resize((thumb_w, h))
        canvas = Image.new("RGB", (thumb_w, h + 18), (20, 20, 20))
        canvas.paste(im, (0, 18))
        ImageDraw.Draw(canvas).text((4, 3), lab, fill=(255, 255, 120))
        thumbs.append(canvas)
    if not thumbs:
        return False
    rows = math.ceil(len(thumbs) / cols)
    cell_h = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (cols * thumb_w, rows * cell_h), (10, 10, 10))
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % cols) * thumb_w, (i // cols) * cell_h))
    sheet.save(out, quality=85)
    return True

def tool_evidence(probe, vstream):
    """Bukti alat produksi dari metadata + karakteristik teknis.
    Tiap entri: dugaan, bukti, keyakinan (tinggi/sedang/rendah)."""
    fmt = probe.get("format", {})
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    for s in probe.get("streams", []):
        for k, v in (s.get("tags") or {}).items():
            tags.setdefault(k.lower(), v)
    ev = []
    blob = " ".join(f"{k}={v}" for k, v in tags.items()).lower()
    rules = [
        ("CapCut", ["capcut"], "tinggi"),
        ("Remotion/ffmpeg pipeline", ["remotion"], "tinggi"),
        ("ffmpeg (render programatik: Remotion/Python/script)",
         ["lavf", "libx264", "libx265"], "sedang"),
        ("Adobe Premiere/After Effects", ["adobe", "premiere"], "tinggi"),
        ("DaVinci Resolve", ["davinci", "blackmagic"], "tinggi"),
        ("iMovie/QuickTime Apple", ["com.apple", "quicktime"], "sedang"),
        ("HandBrake (re-encode)", ["handbrake"], "tinggi"),
    ]
    for name, keys, conf in rules:
        hit = [k for k in keys if k in blob]
        if hit:
            ev.append({"dugaan": name, "bukti": f"metadata mengandung {hit}",
                       "keyakinan": conf})
    if vstream:
        w, h = vstream.get("width"), vstream.get("height")
        fps_raw = vstream.get("r_frame_rate", "0/1")
        try:
            num, den = fps_raw.split("/")
            fps = round(int(num) / int(den), 3) if int(den) else 0
        except Exception:
            fps = 0
        if fps in (24, 25, 30, 60) and w and h:
            ev.append({"dugaan": "render terkontrol (bukan rekaman kamera mentah)",
                       "bukti": f"{w}x{h} @ {fps}fps pas",
                       "keyakinan": "rendah"})
        if vstream.get("codec_name") == "h264" and \
           vstream.get("profile") in ("High", "Main"):
            ev.append({"dugaan": "ekspor platform/editor umum",
                       "bukti": f"h264 {vstream.get('profile')}",
                       "keyakinan": "rendah"})
    if not tags:
        ev.append({"dugaan": "metadata dibersihkan / hasil unduh platform",
                   "bukti": "tidak ada tag encoder/creation_time",
                   "keyakinan": "sedang"})
    return {"tags": tags, "bukti": ev}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out")
    ap.add_argument("--threshold", type=float, default=0.35,
                    help="sensitivitas scene detect 0-1 (kecil=peka)")
    ap.add_argument("--asr", action="store_true", help="transkrip via faster-whisper venv")
    ap.add_argument("--lang", default="id")
    args = ap.parse_args()

    src = Path(args.video).expanduser()
    if not src.exists():
        sys.exit(f"file tidak ada: {src}")
    out = Path(args.out) if args.out else Path.cwd() / f"bedah-{src.stem}"
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    probe = ffprobe(src)
    fmt = probe.get("format", {})
    duration = float(fmt.get("duration", 0))
    vstream = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    astream = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)

    cuts = scene_cuts(src, args.threshold)
    bounds = [0.0] + cuts + [round(duration, 3)]
    shots = []
    for i in range(len(bounds) - 1):
        start, end = bounds[i], bounds[i + 1]
        shots.append({"no": i + 1, "start": start, "end": end,
                      "dur": round(end - start, 3)})

    mid_frames, labels = [], []
    for s in shots:
        mid = s["start"] + min(s["dur"] / 2, max(s["dur"] - 0.05, 0.01))
        f_mid = frames_dir / f"shot{s['no']:02d}-mid-{mid:.1f}s.jpg"
        f_start = frames_dir / f"shot{s['no']:02d}-start-{s['start']:.1f}s.jpg"
        if extract_frame(src, mid, f_mid):
            s["frame_mid"] = str(f_mid)
            mid_frames.append(f_mid)
            labels.append(f"#{s['no']} {s['start']:.1f}-{s['end']:.1f}s")
        if extract_frame(src, s["start"] + 0.03, f_start):
            s["frame_start"] = str(f_start)
    extract_frame(src, 0.0, frames_dir / "frame0.jpg", width=720)

    changes, sample_files = visual_changes(src, out)
    sheet_ok = contact_sheet(mid_frames, labels, out / "contact-sheet.jpg")
    # contact sheet sampling tiap 2 dtk: peta visual utuh walau shot sedikit
    step = 4  # samples 2fps -> tiap 2 detik
    sampled = sample_files[::step]
    contact_sheet(sampled,
                  [f"{i*2}s" for i in range(len(sampled))],
                  out / "contact-sheet-2s.jpg", cols=6)
    pal = palette(mid_frames)

    audio = {}
    if astream:
        wav = out / "audio.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn",
             "-ac", "1", "-ar", "16000", str(wav)])
        audio = audio_stats(src)

    durs = [s["dur"] for s in shots]
    ritme = {
        "jumlah_shot": len(shots),
        "shot_per_menit": round(len(shots) / duration * 60, 1) if duration else 0,
        "durasi_shot_rata2": round(sum(durs) / len(durs), 2) if durs else 0,
        "durasi_shot_median": sorted(durs)[len(durs)//2] if durs else 0,
        "shot_terpanjang": max(durs) if durs else 0,
        "shot_terpendek": min(durs) if durs else 0,
        "cut_di_3dtk_pertama": sum(1 for c in cuts if c <= 3.0),
        "cut_di_10dtk_pertama": sum(1 for c in cuts if c <= 10.0),
    }

    report = {
        "file": str(src), "durasi": round(duration, 2),
        "ukuran_mb": round(int(fmt.get("size", 0)) / 1e6, 2),
        "video": {k: vstream.get(k) for k in
                  ("codec_name", "width", "height", "r_frame_rate", "profile")}
                 if vstream else None,
        "audio_stream": {k: astream.get(k) for k in
                         ("codec_name", "sample_rate", "channels")}
                        if astream else None,
        "alat_produksi": tool_evidence(probe, vstream),
        "ritme": ritme, "cuts": cuts, "shots": shots,
        "perubahan_visual": changes,
        "perubahan_visual_per_menit":
            round(len(changes) / duration * 60, 1) if duration else 0,
        "palet_warna": pal, "audio": audio,
        "sidik_jari_kode": code_fingerprint(sample_files),
        "contact_sheet": str(out / "contact-sheet.jpg") if sheet_ok else None,
    }

    if args.asr and astream:
        asr_script = Path(__file__).parent / "asr.py"
        candidates = [Path.home() / "workspace/tmp-render/venv-whisper/bin/python",
                      Path.home() / "workspace/tools/venv-vs/bin/python"]
        py = next((str(c) for c in candidates if c.exists()), sys.executable)
        env = {k: v for k, v in os.environ.items()
               if "proxy" not in k.lower()}
        env["HF_HUB_OFFLINE"] = "1"
        r = subprocess.run([py, str(asr_script), str(out / "audio.wav"),
                            "--lang", args.lang,
                            "--out", str(out / "transcript.json")],
                           capture_output=True, text=True, env=env)
        report["asr"] = {"ok": r.returncode == 0,
                         "stderr_tail": r.stderr.strip()[-500:]}
        if r.returncode == 0:
            report["transcript"] = json.loads(
                (out / "transcript.json").read_text())

    (out / "report.json").write_text(json.dumps(report, indent=1,
                                                ensure_ascii=False))

    lines = [f"# Bedah: {src.name}", "",
             f"- Durasi {report['durasi']} dtk, {report['ukuran_mb']} MB, "
             f"{report['video']}",
             f"- Ritme: {ritme['jumlah_shot']} shot, "
             f"{ritme['shot_per_menit']} shot/menit, median "
             f"{ritme['durasi_shot_median']} dtk/shot, "
             f"{ritme['cut_di_3dtk_pertama']} cut di 3 dtk pertama",
             f"- Palet: {', '.join(pal)}",
             f"- Audio: mean {audio.get('mean_db')} dB, max "
             f"{audio.get('max_db')} dB, {len(audio.get('silences', []))} jeda hening",
             "", "## Bukti alat produksi"]
    for e in report["alat_produksi"]["bukti"]:
        lines.append(f"- {e['dugaan']} — {e['bukti']} (keyakinan {e['keyakinan']})")
    lines += ["", "## Shot per shot", "",
              "| # | mulai | selesai | dur | isi visual | teks layar | gerakan |",
              "|---|-------|---------|-----|------------|------------|---------|"]
    for s in shots:
        lines.append(f"| {s['no']} | {s['start']:.1f} | {s['end']:.1f} | "
                     f"{s['dur']:.1f} |  |  |  |")
    if report.get("transcript"):
        lines += ["", "## Transkrip (ASR)"]
        for seg in report["transcript"].get("segments", []):
            lines.append(f"- [{seg['start']:.1f}-{seg['end']:.1f}] {seg['text']}")
    lines += ["", "## Hook (0-3 dtk)", "", "## Ritme & retensi", "",
              "## Teks & subtitle", "", "## Suara", "",
              "## Resep tiru ulang", "", "## QC / cacat", ""]
    (out / "report.md").write_text("\n".join(lines))

    print(json.dumps({"out": str(out), "durasi": report["durasi"],
                      "ritme": ritme,
                      "perubahan_visual": len(changes),
                      "perubahan_visual_per_menit":
                          report["perubahan_visual_per_menit"],
                      "palet": pal,
                      "alat": report["alat_produksi"]["bukti"],
                      "sidik_jari_kode": report["sidik_jari_kode"],
                      "asr_ok": report.get("asr", {}).get("ok")},
                     indent=1, ensure_ascii=False))

if __name__ == "__main__":
    main()
