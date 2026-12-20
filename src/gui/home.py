from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
)

from gui.library import LibraryPage
from gui.lyrics_editor import LyricsEditorPage
from gui.player import PlayerPage


class KaraokeApp(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Karaoke Engine")
        self.setMinimumSize(1000, 650)

        self.setup_ui()

    def setup_ui(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)

        # Navigation sidebar
        sidebar = QVBoxLayout()

        self.library_button = QPushButton("Library")
        self.lyrics_button = QPushButton("Lyrics Editor")
        self.player_button = QPushButton("Karaoke Player")

        sidebar.addWidget(self.library_button)
        sidebar.addWidget(self.lyrics_button)
        sidebar.addWidget(self.player_button)
        sidebar.addStretch()

        # Page container
        self.pages = QStackedWidget()

        self.library_page = LibraryPage()
        self.lyrics_page = LyricsEditorPage()
        self.player_page = PlayerPage()

        self.pages.addWidget(self.library_page)
        self.pages.addWidget(self.lyrics_page)
        self.pages.addWidget(self.player_page)

        # Navigation connections
        self.library_button.clicked.connect(
            lambda: self.pages.setCurrentWidget(self.library_page)
        )

        self.lyrics_button.clicked.connect(
            lambda: self.pages.setCurrentWidget(self.lyrics_page)
        )

        self.player_button.clicked.connect(
            lambda: self.pages.setCurrentWidget(self.player_page)
        )

        main_layout.addLayout(sidebar, 1)
        main_layout.addWidget(self.pages, 4)