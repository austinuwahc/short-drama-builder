# short-drama-builder

Python tools that turn AI-generated video clips into a finished vertical short-drama episode, ready to post on TikTok, Instagram Reels and YouTube Shorts.

I use them every day to produce a daily drama series. One JSON settings file in, one finished MP4 out: the same look, captions, sound and end card on every episode, without opening a video editor.

<img src="https://cdn.omnisocials.com/file/library-omnisocials/d45a5192-36c3-46be-a4ac-29b835dae568/library/1797436189942-zu830y_a7bf6436-691d-45ce-b1c8-58e512f2fa02.jpeg" width="270" alt="Example poster: four character close-ups in slanted panels with the title MY STEPMOTHER'S LIE and an EPISODE ONE badge">

## What it does

**build_short.py**, the episode builder:

1. Scales every clip to 720 x 1280 at 24 fps, trims them if asked, and joins them.
2. Adds an **end card** (the last frame, darkened, with a question for the comments and a "next episode" line) and a **1-second poster** at the very end, which works as the cover frame.
3. **Transcribes the dialogue** with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and burns in **karaoke-style captions**, plus a large two-line **hook** for the first 3 seconds and an optional "PREVIOUSLY" recap. An optional `script` list swaps the transcribed words for the exact lines, so names and punctuation are always right.
4. **Makes the sound effects in code**, with no sample files: boom, hit, whoosh and heartbeat, built with numpy from sine waves and filtered noise, and placed at given times. Mixes in a music bed that fades in and **ducks automatically under speech**.
5. Encodes H.264 / AAC with `+faststart`, and prints the cover-frame time to use as the TikTok thumbnail.

**make_poster.py**, the poster / cover maker: a 1080 x 1920 movie-style poster from 2 to 5 character close-ups in slanted panels, with the title, a teaser line and an episode badge on a dark band that never covers a face.

## Quick start

Needs Python 3.9+, [ffmpeg](https://ffmpeg.org/) with libass, and the free Google Fonts **Anton** and **Archivo Black** installed on the system.

```bash
pip install -r requirements.txt

# 1. the poster
python make_poster.py "vanessa.png@0.5:0.36+marcus.png+jayden.png+rose.png" poster.jpg \
    "EPISODE ONE" "SHE RIPPED HER OWN DRESS" "MY STEPMOTHER'S|LIE"

# 2. the episode (paths in the JSON are relative to the JSON file)
python build_short.py examples/episode.json
# -> {"out": "My-Drama-Episode-1.mp4", "duration_s": 33.65, "story_end_s": 30.15, "cover_frame_ms": 33146, "captions": 20}
```

## Settings (episode.json)

| Key | Meaning |
|---|---|
| `clips` | video clips in story order |
| `trim` | optional, per clip: `[start, end]` in seconds, or `null` for the whole clip |
| `hook` | two short lines shown big for the first 3.2 s (about 24 characters each) |
| `recap` | optional small "PREVIOUSLY: ..." line at the top for episode two onwards |
| `script` | optional exact spoken lines; used only if the word count matches the transcript |
| `sfx` | list of `{"type": "boom" / "hit" / "whoosh" / "heart", "t": seconds, "gain": 0-1}`; `heart` also takes `len` |
| `music`, `music_at`, `music_level` | optional music file, start time in seconds and level (default 0.22) |
| `question`, `next` | the two end-card lines |
| `end_len`, `end_y` | end-card length (default 2.5 s) and text height (530; use about 880 when the last frame is a face) |
| `poster` | image shown for the last second |
| `whisper_model` | faster-whisper model size (default `small`) |
| `out` | output file name |

## How the audio works

Each effect is a short numpy signal: the boom is a 38 Hz sine with an exponential decay plus low-passed noise, the heartbeat is two pitched-down thumps every 0.75 s, and the whoosh is filtered noise under a sine-squared envelope. They are added onto a "bed" track at their times. The music is faded in and out, and its level drops by half wherever a word is spoken (a smoothed mask built from the Whisper word timings). The bed is then mixed with the clips' own dialogue through a limiter, so nothing clips.

## About

Written by Augustine Uwah, with help from an AI coding assistant, for the drama series I publish as The Slow Reveal. The clips come from AI video models; these scripts do everything after that.

Licence: MIT
