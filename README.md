# Karaoke Desktop Application

## Project Overview

A desktop karaoke app: import songs (from disk or YouTube), get an
instrumental track, auto-generate word-synced lyrics with Whisper,
edit them, and perform with real-time lyric highlighting.

Five main systems:

1. **Song Library** – Import, organize, and manage songs.
2. **Instrumental** – YouTube karaoke-version search or quick ffmpeg
   vocal reduction (ML separation like Demucs is planned but blocked
   on older hardware).
3. **Lyrics Editor** – Edit lyric lines and per-word timestamps.
4. **Lyric Synchronization** – Auto-generated via Whisper
   transcription, with manual timestamp editing.
5. **Karaoke Player** – Play instrumental audio while displaying
   synchronized lyrics.

The application operates entirely through a graphical interface.

---

## Technologies

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PySide6 | Desktop graphical interface |
| miniaudio | Audio playback and decoding (replaced pygame — proper seeking) |
| faster-whisper | Speech-to-text with word-level timestamps (lyrics generation) |
| yt-dlp | YouTube audio download and search |
| FFmpeg | Audio conversion, vocal reduction, YouTube audio transcoding |
| JSON | Song metadata (`song.json`) and synchronized lyrics (`lyrics.json`) |

Run with: `source venv/bin/activate && python src/main.py`

---

## Project Structure

```text
karaoke-engine/
│
├── src/
│   ├── main.py                  # entry point
│   │
│   ├── gui/
│   │   ├── app.py               # main window + page navigation
│   │   ├── library.py           # song list, import, instrumental menu
│   │   ├── lyrics_editor.py     # line/word/timestamp editor
│   │   ├── player.py            # karaoke playback + lyric highlight
│   │   ├── transcription_worker.py   # Whisper in background thread
│   │   ├── youtube_worker.py    # YouTube import/search/download workers
│   │   └── vocal_worker.py      # ffmpeg vocal reduction worker
│   │
│   └── core/
│       ├── song_manager.py      # song folders + song.json metadata
│       ├── audio_player.py      # miniaudio playback (play/pause/seek/volume)
│       ├── lyrics_manager.py    # lyrics.json load/save/align/transcribe-build
│       ├── transcriber.py       # faster-whisper word timestamps
│       ├── youtube_importer.py  # yt-dlp search + download + ffmpeg convert
│       └── vocal_remover.py     # ffmpeg mid/side vocal reduction
│
├── data/
│   └── songs/
│       └── [song-name]/
│           ├── song.json            # metadata
│           ├── original.mp3         # source audio
│           ├── instrumental.mp3     # karaoke backing (optional)
│           └── lyrics.json          # synced lyrics (optional)
│
├── requirements.txt
├── README.md
├── TODO.txt
└── .gitignore
```

---

## How the Application Works

### Step 1: Import a song

- **Import from Disk** – pick an MP3/WAV; it's copied into
  `data/songs/<name>/` with a `song.json`.
- **Import from YouTube** – paste a URL; yt-dlp downloads the best
  audio, ffmpeg converts it to MP3, and Whisper automatically
  generates synced lyrics. Songs arrive ready to play.

### Step 2: Get an instrumental

Each song has an **Instrumental** menu:

- **Find Instrumental on YouTube (Recommended)** – searches for a
  karaoke/instrumental upload, shows a picker, downloads it as
  `instrumental.mp3`.
- **Quick Vocal Reduction** – instant ffmpeg mid/side processing.
  Low quality on modern mixes, but free and offline.

The original audio is always preserved.

### Step 3: Edit lyrics

The lyrics editor shows every line; select a line to edit each word's
text and timestamp individually. Play/pause controls let you audition
timing while editing. "Auto Sync" generates lyrics from audio
(Whisper) or aligns timestamps onto existing lyrics.

### Step 4: Play karaoke

The player loads the instrumental (or original if none), displays the
current lyric line with word-level highlighting, and supports play,
pause, stop, seek, volume, and a lyric-timing offset for instrumental
drift.

### Lyric timing offset

The player's **Offset** control shifts lyric timing per song:
**negative = lyrics come sooner, positive = lyrics are pushed back**.
The value is saved to the song's `song.json` (`lyric_offset`) as soon
as it's adjusted, so each song keeps its own setting across sessions.
Note: the offset is written on every spinner change, so dragging it
rewrites `song.json` repeatedly — harmless since the file is tiny.

### Pause countdown

When the next lyric line is ≥2s away, the player shows a large 3-2-1
countdown during the final 3 seconds so you know when to start
singing.

---

## Known Limitations (Hardware-Constrained)

This app was built and tuned on older hardware (macOS 12, aging CPU),
which drives several current fallbacks:

- **No ML vocal separation** — Demucs and audio-separator can't be
  installed/run on this machine (torch/llvmlite/onnx-weekly won't
  build). Instrumentals come from YouTube karaoke uploads (timing may
  drift — use the player's Offset control) or the low-quality ffmpeg
  mid/side "Quick Vocal Reduction".
- **Whisper `base` model only** — larger models (small/medium) would
  improve accuracy on non-English and heavily-instrumented vocals but
  are too slow on this CPU. Expect occasional misheard words, stray
  symbols, or inconsistent scripts; fix them in the lyrics editor.
- **Whole-file audio decoding** — miniaudio decodes each song to PCM
  in memory (~34MB for a 3-min MP3). Fine for songs; very long mixes
  would need chunked streaming.
