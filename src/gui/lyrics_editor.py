from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class LyricsEditorPage(QWidget):

    def __init__(self):
        super().__init__()

        self.current_song = None

        layout = QVBoxLayout(self)

        self.title = QLabel("Lyrics Editor")
        layout.addWidget(self.title)

    def load_song(self, song):

        self.current_song = song

        self.title.setText(
            f"Lyrics Editor - {song['name']}"
        )