# Karaoke Desktop Application

## Project Overview

The application will consist of five main systems:

1. **Song Library** – Import, organize, and manage songs.
2. **Vocal Removal** – Separate vocals from instrumentals using Demucs.
3. **Lyrics Editor** – Manually enter and edit song lyrics.
4. **Lyric Synchronization** – Assign timestamps to individual words.
5. **Karaoke Player** – Play instrumental audio while displaying synchronized lyrics.

The application should operate entirely through a graphical interface, without requiring the user to interact with the terminal during normal use.

---

## Technologies

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PySide6 | Desktop graphical interface |
| miniaudio | Audio playback and decoding |
| Demucs | Vocal and instrumental separation |
| FFmpeg | Audio conversion and processing |
| JSON | Store song metadata and synchronized lyrics |

---

## Project Structure

The project will eventually follow this structure:

```text
karaoke-project/
│
├── main.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── gui/
│   ├── __init__.py
│   ├── home.py
│   ├── library.py
│   ├── lyrics_editor.py
│   └── player.py
│
├── core/
│   ├── __init__.py
│   ├── song_manager.py
│   ├── audio_player.py
│   ├── lyrics_manager.py
│   └── vocal_remover.py
│
├── data/
│   └── songs/
│       └── [individual song folders]
│
└── assets/
    └── [images, icons, and other resources]
```

## How the Finished Application Should Work

The intended user workflow is:

### Step 1: Import a song

The user opens the song library and selects an audio file from their computer.

Supported formats will initially include:
- MP3
- WAV

The application copies the selected audio into a dedicated song folder and creates its metadata file.

### Step 2: Remove vocals

The user selects the imported song and chooses the vocal removal option.

The application:
1. Sends the original audio to Demucs.
2. Separates the audio into individual stems.
3. Combines the instrumental stems.
4. Saves the instrumental version.
5. Updates the song's metadata.

The original audio should remain untouched.

### Step 3: Create lyrics

The user opens the lyrics editor for the selected song.

They manually enter the lyrics, separating them into individual words.

The application should allow users to:
- Add and remove words.
- Edit existing lyrics.
- Organize words into lines.
- Save their progress.

### Step 4: Synchronize lyrics

The user plays the original audio and assigns timestamps to individual words.

For example:

| Word | Timestamp |
|---|---:|
| Hello | 1.25 s |
| there | 1.80 s |
| world | 2.40 s |

The timestamps determine when each word should be highlighted during karaoke playback.

The user should be able to adjust timestamps if they are inaccurate.

Once finished, the synchronized lyrics are saved to `lyrics.json`.

### Step 5: Play karaoke

The user opens the song in the karaoke player.

The application:
1. Loads the instrumental audio.
2. Loads the synchronized lyrics.
3. Starts audio playback.
4. Tracks the current playback position.
5. Determines which word should currently be highlighted.
6. Updates the displayed lyrics as the song progresses.

The player should also support:
- Play and pause.
- Restart.
- Seeking.
- Adjustable volume.
- Clear lyric highlighting.
- Smooth lyric transitions.
