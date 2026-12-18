#!/usr/bin/env python3
"""build_short.py - turn AI-generated clips into a finished vertical short-drama episode.

    python build_short.py examples/episode.json

What it does, in order:
  1. Scales every clip to 720x1280 at 24 fps and joins them, with optional trims.
  2. Adds an end card (darkened last frame + a question + "next episode" line)
     and a 1-second poster at the very end, which works as the cover frame.
  3. Transcribes the dialogue with faster-whisper and burns in karaoke-style captions,
     plus a big two-line hook for the first 3 seconds and an optional "PREVIOUSLY" recap.
     An optional "script" list replaces the transcribed words with the exact lines.
  4. Synthesises sound effects (boom, hit, whoosh, heartbeat) from scratch with numpy,
     places them at given times, and mixes in a music bed that ducks under speech.
  5. Encodes an H.264/AAC MP4 ready for TikTok, Reels and YouTube Shorts.

See README.md for every config key.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np

SR = 48000
W, H, FPS = 720, 1280, 24
HOOK_END = 3.2
ENC = ["-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
       "-c:a", "pcm_s16le", "-ar", str(SR), "-ac", "2"]
SCALE = f"scale={W}:{H}:flags=lanczos,setsar=1"


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def drawtext_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:").replace(",", "\\,")


def ass_time(t: float) -> str:
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


# ---------------------------------------------------------------- 1. video
def prepare_parts(cfg: dict, font: str) -> list[str]:
    parts = []
    trims = cfg.get("trim") or [None] * len(cfg["clips"])
    for i, clip in enumerate(cfg["clips"]):
        t = trims[i] if i < len(trims) else None
        cut = ["-ss", str(t[0]), "-to", str(t[1])] if t else []
        run(["ffmpeg", "-v", "error", "-y", "-i", clip, *cut, "-vf", SCALE, *ENC, f"part{i}.mkv"])
        parts.append(f"part{i}.mkv")

    # end card from the last frame
    run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.6", "-i", parts[-1], "-vf", SCALE, "-update", "1", "endframe.png"])
    q, nx = drawtext_escape(cfg.get("question", "")), drawtext_escape(cfg.get("next", ""))
    end_len, y = float(cfg.get("end_len", 2.5)), int(cfg.get("end_y", 530))
    vf = (f"eq=brightness=-0.18,"
          f"drawtext=fontfile={font}:text='{q}':fontcolor=white:fontsize=56:borderw=6:x=(w-tw)/2:y={y},"
          f"drawtext=fontfile={font}:text='{nx}':fontcolor=0xFFD600:fontsize=56:borderw=6:x=(w-tw)/2:y={y + 85},"
          f"fps={FPS},format=yuv420p")
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", str(end_len), "-i", "endframe.png",
         "-f", "lavfi", "-t", str(end_len), "-i", f"anullsrc=r={SR}:cl=stereo", "-vf", vf, *ENC, "part_end.mkv"])
    parts.append("part_end.mkv")

    if cfg.get("poster"):
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "1", "-i", cfg["poster"],
             "-f", "lavfi", "-t", "1", "-i", f"anullsrc=r={SR}:cl=stereo", "-vf", f"{SCALE},fps={FPS}", *ENC, "part_poster.mkv"])
        parts.append("part_poster.mkv")
    return parts


# ---------------------------------------------------------------- 2. captions
def transcribe(parts: list[str], offsets: np.ndarray, n_clips: int, model_size: str) -> list[tuple[float, float, str]]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, compute_type="int8")
    words = []
    for k, p in enumerate(parts[:n_clips]):
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        audio = np.frombuffer(pcm, np.int16).astype("float32") / 32768
        segments, _ = model.transcribe(audio, word_timestamps=True, language="en")
        for s in segments:
            for w in s.words:
                words.append((w.start + offsets[k], w.end + offsets[k], w.word.strip()))
    return words


def apply_script(words, script: list[str]):
    exact = " ".join(script).split()
    if not exact:
        return words
    if len(exact) != len(words):
        print(f"WARNING: script has {len(exact)} words but the transcript has {len(words)}; keeping the transcript.")
        return words
    return [(max(a, b - 0.7), b, t) for (a, b, _), t in zip(words, exact)]


def write_captions(cfg: dict, words, story_end: float, path: str = "captions.ass") -> int:
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        text = " ".join(x[2] for x in cur)
        if len(cur) >= 3 or len(text) > 16 or text[-1] in ".!?,":
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Archivo Black,64,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,5,2,2,40,40,330,1
Style: Hook,Anton,80,&H0000D6FF,&H0000D6FF,&H00000000,&H90000000,0,0,0,0,100,100,1,0,1,7,3,2,40,40,200,1
Style: Recap,Anton,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,1,0,1,5,2,8,40,40,120,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hook = cfg.get("hook") or []
    if hook:
        text = hook[0] + ("\\N{\\c&HFFFFFF&}" + hook[1] if len(hook) > 1 else "")
        ass += f"Dialogue: 1,{ass_time(0.15)},{ass_time(HOOK_END)},Hook,,0,0,0,,{{\\fad(100,200)}}{text}\n"
    if cfg.get("recap"):
        ass += f"Dialogue: 1,{ass_time(0.15)},{ass_time(HOOK_END)},Recap,,0,0,0,,{{\\fad(100,200)}}{cfg['recap']}\n"
    for i, c in enumerate(chunks):
        st, en = c[0][0], c[-1][1] + 0.25
        if i + 1 < len(chunks):
            en = min(en, chunks[i + 1][0][0])
        st = max(st, HOOK_END if hook else 0)
        en = min(en, story_end)
        if en <= st:
            continue
        karaoke = "".join(f"{{\\kf{max(1, int((w[1] - w[0]) * 100))}}}{w[2].upper()} " for w in c)
        ass += f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Cap,,0,0,0,,{karaoke.strip()}\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(ass)
    return len(chunks)


# ---------------------------------------------------------------- 3. sound
rng = np.random.default_rng(7)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(SR * seconds)) / SR


def _smooth_noise(n: int, width: int) -> np.ndarray:
    return np.convolve(rng.standard_normal(n), np.ones(width) / width, "same")


def sfx_boom() -> np.ndarray:
    t = _t(1.6)
    return 0.9 * np.sin(2 * np.pi * 38 * t) * np.exp(-t * 3.2) + 0.4 * _smooth_noise(len(t), 80) * np.exp(-t * 14)


def sfx_hit() -> np.ndarray:
    t = _t(0.5)
    return 0.9 * np.sin(2 * np.pi * 70 * t) * np.exp(-t * 12) + 0.6 * _smooth_noise(len(t), 20) * np.exp(-t * 25)


def sfx_whoosh() -> np.ndarray:
    t = _t(1.2)
    return _smooth_noise(len(t), 30) * np.sin(np.pi * t / 1.2) ** 2 * 0.9


def sfx_heart(length: float) -> np.ndarray:
    x = np.zeros(int(SR * length))

    def thump(freq, dur, amp):
        t = _t(dur)
        return amp * np.sin(2 * np.pi * freq * t * (1 - 0.3 * t / dur)) * np.exp(-t * 28)

    for k in range(int(length / 0.75)):
        s = int(k * 0.75 * SR)
        a, b = thump(52, 0.25, 0.95), thump(46, 0.22, 0.7)
        x[s:s + len(a)] += a[:len(x) - s]
        s2 = s + int(0.2 * SR)
        x[s2:s2 + len(b)] += b[:max(0, len(x) - s2)]
    fade = np.linspace(1, 0, int(0.4 * SR))
    x[-len(fade):] *= fade
    return x


def build_bed(cfg: dict, total: float, story_end: float, words) -> np.ndarray:
    n = int(total * SR)
    bed = np.zeros((n, 2), np.float32)

    def place(x, at, gain):
        s = int(at * SR)
        e = min(n, s + len(x))
        if e > s:
            bed[s:e] += (x[:e - s] * gain)[:, None] if x.ndim == 1 else x[:e - s] * gain

    makers = {"boom": sfx_boom, "hit": sfx_hit, "whoosh": sfx_whoosh}
    for e in cfg.get("sfx", []):
        x = sfx_heart(e.get("len", 5)) if e["type"] == "heart" else makers[e["type"]]()
        place(x, e["t"], e.get("gain", 0.7))
    place(sfx_boom(), story_end, 0.6)                       # sting under the end card

    if cfg.get("music") and cfg.get("music_at") is not None:
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", cfg["music"], "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        music = np.frombuffer(pcm, np.float32).reshape(-1, 2)
        start = float(cfg["music_at"])
        seg = music[:n - int(start * SR)].copy()
        t = np.arange(len(seg)) / SR + start
        level = float(cfg.get("music_level", 0.22))
        gain = np.interp(t, [start, start + 2.5, total - 2, total], [0, level, level, 0])
        speech = np.zeros(len(seg), bool)
        for a, b, _ in words:                               # duck the music under dialogue
            speech[int(max(0, a - 0.25 - start) * SR):int(max(0, b + 0.25 - start) * SR)] = True
        k = int(0.15 * SR)
        duck = np.convolve(speech.astype(float), np.ones(k) / k, "same")
        place(seg * (gain * (1 - 0.5 * duck))[:, None], start, 1.0)
    return bed


# ---------------------------------------------------------------- main
def main(config_path: str) -> dict:
    config_path = os.path.abspath(config_path)
    os.chdir(os.path.dirname(config_path))
    with open(config_path, encoding="utf-8") as f:
        cfg = json.load(f)
    font = cfg.get("end_card_font", "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf")

    parts = prepare_parts(cfg, font)
    lengths = [duration(p) for p in parts]
    offsets = np.cumsum([0] + lengths)
    total = float(offsets[-1])
    n_clips = len(cfg["clips"])
    story_end = float(offsets[n_clips])

    with open("list.txt", "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c:v", "copy", "-c:a", "pcm_s16le", "joined.mkv"])

    words = transcribe(parts, offsets, n_clips, cfg.get("whisper_model", "small"))
    words = apply_script(words, cfg.get("script") or [])
    n_caps = write_captions(cfg, words, story_end)

    build_bed(cfg, total, story_end, words).astype(np.float32).tofile("bed.f32")

    out = cfg.get("out", "episode.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", "joined.mkv", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "bed.f32",
         "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a];[0:v]ass=captions.ass[v]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
    report = {"out": out, "duration_s": round(total, 2), "story_end_s": round(story_end, 2),
              "cover_frame_ms": int((total - 0.5) * 1000), "captions": n_caps}
    print(json.dumps(report))
    return report


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python build_short.py config.json")
    main(sys.argv[1])
