#!/usr/bin/env python3
"""ASR faster-whisper (model medium ter-cache) — jalankan dengan
python dengan faster-whisper terpasang (set WHISPER_PYTHON bila beda venv).
bedah.py --asr sudah mengurus itu."""
import argparse, json

ap = argparse.ArgumentParser()
ap.add_argument("wav")
ap.add_argument("--lang", default="id")
ap.add_argument("--out", default="transcript.json")
ap.add_argument("--model", default="medium")
args = ap.parse_args()

import wave
import numpy as np
from faster_whisper import WhisperModel

# Baca WAV sendiri: decode_audio faster-whisper rusak di venv ini
# (PyAV tidak kenal metadata_errors). Input wajib mono 16kHz 16-bit,
# persis keluaran bedah.py.
with wave.open(args.wav) as w:
    assert w.getframerate() == 16000 and w.getnchannels() == 1, \
        "WAV harus mono 16kHz"
    audio = np.frombuffer(w.readframes(w.getnframes()),
                          dtype=np.int16).astype(np.float32) / 32768.0

model = WhisperModel(args.model, device="cpu", compute_type="int8")
segments, info = model.transcribe(audio, language=args.lang,
                                  word_timestamps=True, vad_filter=True)
segs = []
for s in segments:
    segs.append({
        "start": round(s.start, 2), "end": round(s.end, 2),
        "text": s.text.strip(),
        "words": [{"w": w.word.strip(), "start": round(w.start, 2),
                   "end": round(w.end, 2)} for w in (s.words or [])],
    })
out = {"language": info.language, "duration": round(info.duration, 2),
       "segments": segs,
       "full_text": " ".join(s["text"] for s in segs)}
with open(args.out, "w") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print(f"{len(segs)} segmen, bahasa {info.language}")
