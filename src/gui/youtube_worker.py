from PySide6.QtCore import QThread, Signal


class YoutubeImportWorker(QThread):
    """Downloads and converts YouTube audio off the GUI thread."""

    song_ready = Signal(object)   # song dict
    failed = Signal(str)

    def __init__(self, url, song_manager, parent=None):
        super().__init__(parent)
        self.url = url
        self.song_manager = song_manager

    def run(self):
        try:
            song = self.song_manager.import_youtube(self.url)
            self.song_ready.emit(song)
        except Exception as e:
            self.failed.emit(str(e))
