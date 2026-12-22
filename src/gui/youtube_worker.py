from PySide6.QtCore import QThread, Signal


class YoutubeImportWorker(QThread):
    """Downloads YouTube audio, converts it, transcribes it, and
    generates lyrics — all off the GUI thread."""

    progress = Signal(str)
    song_ready = Signal(object)   # song dict
    failed = Signal(str)

    def __init__(self, url, song_manager, parent=None):
        super().__init__(parent)
        self.url = url
        self.song_manager = song_manager

    def run(self):
        try:
            self.progress.emit("Downloading audio…")
            song = self.song_manager.import_youtube(self.url)

            self.progress.emit("Downloaded — transcribing for lyrics…")
            self._generate_lyrics(song)

            self.song_ready.emit(song)
        except Exception as e:
            self.failed.emit(str(e))

    def _generate_lyrics(self, song):
        from core.lyrics_manager import LyricsManager
        from core.transcriber import transcribe_segments

        segments = transcribe_segments(song["path"])
        if not segments:
            return

        lyrics = LyricsManager.from_transcript(segments)
        LyricsManager.save(song, lyrics)

        fresh = self.song_manager.get_song(song["id"])
        if fresh:
            fresh["has_lyrics"] = True
            self.song_manager.save_song(fresh)
            song["has_lyrics"] = True
