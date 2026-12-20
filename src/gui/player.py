from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class PlayerPage(QWidget):

    def __init__(self):
        super().__init__()

        self.current_song = None

        layout = QVBoxLayout(self)

        self.title = QLabel("Karaoke Player")
        layout.addWidget(self.title)

    def load_song(self, song):

        self.current_song = song

        self.title.setText(
            f"Karaoke Player - {song['name']}"
        )