from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog
)

import os

from PySide6.QtCore import Signal


class SongEntry(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)

    def __init__(self, song):
        super().__init__()

        self.song = song

        layout = QHBoxLayout(self)

        title = QLabel(song["name"])

        edit_button = QPushButton("Edit Lyrics")
        play_button = QPushButton("Open Player")

        edit_button.clicked.connect(
            lambda: self.edit_requested.emit(self.song)
        )

        play_button.clicked.connect(
            lambda: self.play_requested.emit(self.song)
        )

        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(edit_button)
        layout.addWidget(play_button)

class LibraryPage(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.songs = []

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        import_button = QPushButton("Import Song")
        import_button.clicked.connect(self.import_song)

        layout.addWidget(import_button)

        self.song_layout = QVBoxLayout()
        layout.addLayout(self.song_layout)

    def import_song(self):

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Import Song",
            "",
            "Audio Files (*.mp3 *.wav)"
        )

        if not filepath:
            return

        song = {
            "name": os.path.basename(filepath),
            "path": filepath
        }

        self.songs.append(song)

        entry = SongEntry(song)

        entry.edit_requested.connect(self.edit_requested.emit)
        entry.play_requested.connect(self.play_requested.emit)

        self.song_layout.addWidget(entry)