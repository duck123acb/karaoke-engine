from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
)

from PySide6.QtCore import Signal, Qt

from core.song_manager import SongManager


class SongEntry(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(self, song):
        super().__init__()

        self.song = song

        layout = QHBoxLayout(self)

        info_layout = QVBoxLayout()

        title = QLabel(song["name"])
        title.setStyleSheet("font-weight: bold;")

        status = QLabel(self._status_text(song))
        status.setStyleSheet("color: gray;")

        info_layout.addWidget(title)
        info_layout.addWidget(status)

        edit_button = QPushButton("Edit Lyrics")
        play_button = QPushButton("Open Player")
        delete_button = QPushButton("Remove")

        for button in (edit_button, play_button, delete_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        edit_button.clicked.connect(
            lambda: self.edit_requested.emit(self.song)
        )

        play_button.clicked.connect(
            lambda: self.play_requested.emit(self.song)
        )

        delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self.song)
        )

        layout.addLayout(info_layout)
        layout.addStretch()
        layout.addWidget(edit_button)
        layout.addWidget(play_button)
        layout.addWidget(delete_button)

    @staticmethod
    def _status_text(song):
        parts = []
        parts.append("Lyrics ready" if song.get("has_lyrics") else "No lyrics")
        if song.get("instrumental_audio"):
            parts.append("Instrumental ready")
        else:
            parts.append("Instrumental missing")
        return "  •  ".join(parts)


class LibraryPage(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.song_manager = SongManager()
        self.songs = []

        self.setup_ui()
        self.refresh()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel("Karaoke Engine")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        import_button = QPushButton("Import Song")
        import_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        import_button.clicked.connect(self.import_song)

        layout.addWidget(import_button)

        self.song_layout = QVBoxLayout()
        layout.addLayout(self.song_layout)

        layout.addStretch()

    def refresh(self):
        """Reload the song list from disk."""
        self.songs = self.song_manager.load_all()

        while self.song_layout.count():
            item = self.song_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for song in self.songs:
            entry = SongEntry(song)

            entry.edit_requested.connect(self.edit_requested.emit)
            entry.play_requested.connect(self.play_requested.emit)
            entry.delete_requested.connect(self.delete_song)

            self.song_layout.addWidget(entry)

    def import_song(self):

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Import Song",
            "",
            "Audio Files (*.mp3 *.wav)"
        )

        if not filepath:
            return

        try:
            self.song_manager.import_song(filepath)
        except (ValueError, FileNotFoundError, OSError) as e:
            QMessageBox.warning(self, "Import Failed", str(e))
            return

        self.refresh()

    def delete_song(self, song):

        reply = QMessageBox.question(
            self,
            "Remove Song",
            f"Remove '{song['name']}' and all its data?\n\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.song_manager.delete_song(song["id"])
        except OSError as e:
            QMessageBox.warning(self, "Remove Failed", str(e))
            return

        self.refresh()
