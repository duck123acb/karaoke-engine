from PySide6.QtCore import QThread, Signal

from core.transcriber import transcribe_words


class TranscriptionWorker(QThread):
    """Runs Whisper transcription off the GUI thread."""

    words_ready = Signal(object)   # list of {"text", "start"}
    failed = Signal(str)

    def __init__(self, audio_path, parent=None):
        super().__init__(parent)
        self.audio_path = audio_path

    def run(self):
        try:
            words = transcribe_words(self.audio_path)
            self.words_ready.emit(words)
        except Exception as e:
            self.failed.emit(str(e))
