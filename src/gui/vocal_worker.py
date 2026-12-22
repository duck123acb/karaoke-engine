from PySide6.QtCore import QThread, Signal

from core.vocal_remover import VocalRemover


class VocalRemovalWorker(QThread):
    """Runs quick vocal reduction off the GUI thread."""

    song_ready = Signal(object)   # updated song dict
    failed = Signal(str)

    def __init__(self, song, song_manager, parent=None):
        super().__init__(parent)
        self.song = song
        self.song_manager = song_manager

    def run(self):
        try:
            remover = VocalRemover(self.song_manager)
            updated = remover.reduce_vocals(self.song)
            self.song_ready.emit(updated)
        except Exception as e:
            self.failed.emit(str(e))
