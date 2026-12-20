import os

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QFileDialog,
)

from PySide6.QtCore import Qt


class LibraryPage(QWidget):

    def __init__(self):
        super().__init__()

        self.songs = []

        self.setup_ui()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        # Title
        title_label = QLabel("My Songs")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            padding: 15px;
        """)

        layout.addWidget(title_label)

        # Import button
        import_button = QPushButton("Import Song")
        import_button.clicked.connect(self.import_song)

        layout.addWidget(import_button)

        # Song list
        self.song_list = QListWidget()
        layout.addWidget(self.song_list)

    def import_song(self):

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Import Song",
            "",
            "Audio Files (*.mp3 *.wav)"
        )

        if not filepath:
            return

        self.songs.append(filepath)

        filename = os.path.basename(filepath)

        self.song_list.addItem(filename)