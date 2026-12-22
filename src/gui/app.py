from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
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

        self.pages.setCurrentWidget(self.library_page)

    def setup_ui(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        self.pages = QStackedWidget()

        self.library_page = LibraryPage()
        self.lyrics_page = LyricsEditorPage()
        self.player_page = PlayerPage()

        self.pages.addWidget(self.library_page)
        self.pages.addWidget(self.lyrics_page)
        self.pages.addWidget(self.player_page)

        layout.addWidget(self.pages)

        # Connect library actions
        self.library_page.edit_requested.connect(self.open_editor)
        self.library_page.play_requested.connect(self.open_player)

        # Connect back + cross-navigation actions
        self.lyrics_page.back_requested.connect(self.open_library)
        self.player_page.back_requested.connect(self.open_library)
        self.lyrics_page.open_player_requested.connect(self.open_player)
        self.player_page.open_editor_requested.connect(self.open_editor)

    def open_library(self):

        self.library_page.refresh()
        self.pages.setCurrentWidget(self.library_page)

    def open_editor(self, song):

        self.lyrics_page.load_song(song)

        self.pages.setCurrentWidget(self.lyrics_page)

    def open_player(self, song):

        self.player_page.load_song(song)

        self.pages.setCurrentWidget(self.player_page)
