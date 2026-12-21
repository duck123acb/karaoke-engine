from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout
from PySide6.QtCore import Signal, Qt


class LyricsEditorPage(QWidget):

    back_requested = Signal()

    def __init__(self):
        super().__init__()

        self.current_song = None

        layout = QVBoxLayout(self)

        header = QHBoxLayout()

        back_button = QPushButton("← Back")
        back_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        back_button.clicked.connect(self.back_requested.emit)
        header.addWidget(back_button)
        header.addStretch()

        layout.addLayout(header)

        self.title = QLabel("Lyrics Editor")
        layout.addWidget(self.title)

    def load_song(self, song):

        self.current_song = song

        self.title.setText(
            f"Lyrics Editor - {song['name']}"
        )
