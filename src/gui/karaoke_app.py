
import os

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QFileDialog,
)

from PySide6.QtCore import Qt

class KaraokeApp(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Karaoke")
        self.setMinimumSize(1000, 650)

        self.songs = []

        self.setup_ui()

    def setup_ui(self):

        # Main window
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)

        # Title
        self.title_label = QLabel("My Songs")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            padding: 15px;
        """)

        main_layout.addWidget(self.title_label)

        # Import button
        self.import_button = QPushButton("Import Song")
        self.import_button.clicked.connect(self.import_song)

        main_layout.addWidget(self.import_button)

        # Song list
        self.song_list = QListWidget()
        main_layout.addWidget(self.song_list)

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