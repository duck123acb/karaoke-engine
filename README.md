karaoke-project/
│
├── main.py
│
├── gui/
│   ├── home.py
│   ├── library.py
│   ├── lyrics_editor.py
│   └── player.py
│
├── core/
│   ├── song_manager.py
│   ├── audio_player.py
│   ├── vocal_remover.py
│   └── lyrics_manager.py
│
├── data/
│   └── songs/
│
├── assets/
│   └── icons/
│
└── requirements.txt


### What each component does
main.py	Starts the application
home.py	Main dashboard
library.py	Displays imported songs
lyrics_editor.py	Lyrics input and synchronization
player.py	Karaoke playback interface
song_manager.py	Imports and organizes songs
audio_player.py	Handles Pygame playback
vocal_remover.py	Interfaces with Demucs
lyrics_manager.py	Saves and retrieves lyrics