from PySide6.QtCore import QThread, Signal

from core.transcriber import transcribe_segments


class TranscriptionWorker(QThread):
    """Runs Whisper transcription off the GUI thread."""

    transcript_ready = Signal(object)   # list of segments
    failed = Signal(str)

    def __init__(self, audio_path, parent=None):
        super().__init__(parent)
        self.audio_path = audio_path

    def run(self):
        try:
            segments = transcribe_segments(self.audio_path)
            self.transcript_ready.emit(segments)
        except Exception as e:
            self.failed.emit(str(e))
