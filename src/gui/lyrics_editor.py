import copy
import json
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QPlainTextEdit,
    QMessageBox,
    QStackedWidget,
    QSlider,
)
from PySide6.QtCore import Signal, Qt, QTimer

from core.audio_player import AudioPlayer
from core.lyrics_manager import LyricsManager
from core.song_manager import SongManager
from gui.transcription_worker import TranscriptionWorker


def format_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class LyricsEditorPage(QWidget):

    back_requested = Signal()

    def __init__(self):
        super().__init__()

        self.current_song = None
        self.current_lyrics = None
        self.song_manager = SongManager()

        self.player = AudioPlayer()
        self._sync_words = []   # flat list of word dicts, in order
        self._sync_index = 0
        self._was_playing = False
        self._worker = None

        self.setup_ui()

        self.sync_timer = QTimer(self)
        self.sync_timer.setInterval(50)
        self.sync_timer.timeout.connect(self.update_sync_position)

    def setup_ui(self):

        layout = QVBoxLayout(self)

        header = QHBoxLayout()

        back_button = QPushButton("← Back")
        back_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        back_button.clicked.connect(self.go_back)
        header.addWidget(back_button)
        header.addStretch()

        layout.addLayout(header)

        self.views = QStackedWidget()
        layout.addWidget(self.views)

        self.views.addWidget(self._build_edit_view())
        self.views.addWidget(self._build_sync_view())

    # -- edit view --------------------------------------------------

    def _build_edit_view(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.title = QLabel("Lyrics Editor")
        layout.addWidget(self.title)

        hint = QLabel(
            "Enter one lyric line per row. Words are split automatically."
        )
        hint.setStyleSheet("color: gray;")
        layout.addWidget(hint)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "Type or paste your lyrics here..."
        )
        layout.addWidget(self.text_edit)

        controls = QHBoxLayout()

        self.save_button = QPushButton("Save Lyrics")
        self.save_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.save_button.clicked.connect(self.save_lyrics)

        self.sync_button = QPushButton("Sync Mode")
        self.sync_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sync_button.clicked.connect(self.enter_sync_mode)
        self.sync_button.setEnabled(False)

        self.auto_sync_button = QPushButton("Auto Sync")
        self.auto_sync_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.auto_sync_button.clicked.connect(self.start_auto_sync)
        self.auto_sync_button.setEnabled(False)
        self.auto_sync_button.setToolTip(
            "Generate lyrics from audio, or auto-assign timestamps "
            "to existing lyrics"
        )

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: gray;")

        controls.addWidget(self.save_button)
        controls.addWidget(self.sync_button)
        controls.addWidget(self.auto_sync_button)
        controls.addStretch()
        controls.addWidget(self.status_label)

        layout.addLayout(controls)
        return page

    # -- sync view --------------------------------------------------

    def _build_sync_view(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        transport = QHBoxLayout()

        self.sync_play_button = QPushButton("Play")
        self.sync_play_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sync_play_button.clicked.connect(self.toggle_sync_playback)

        self.sync_stop_button = QPushButton("Stop")
        self.sync_stop_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sync_stop_button.clicked.connect(self.player.stop)

        self.sync_position_label = QLabel("0:00")

        transport.addWidget(self.sync_play_button)
        transport.addWidget(self.sync_stop_button)
        transport.addStretch()
        transport.addWidget(self.sync_position_label)

        layout.addLayout(transport)

        seek_row = QHBoxLayout()

        self.sync_time_label = QLabel("0:00")
        self.sync_duration_label = QLabel("0:00")

        self.sync_seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.sync_seek_slider.setRange(0, 0)
        self.sync_seek_slider.sliderReleased.connect(self.on_sync_seek)

        seek_row.addWidget(self.sync_time_label)
        seek_row.addWidget(self.sync_seek_slider)
        seek_row.addWidget(self.sync_duration_label)

        layout.addLayout(seek_row)

        # Current lyric line with per-word highlighting
        self.sync_line_container = QHBoxLayout()
        self.sync_line_container.setSpacing(8)
        layout.addLayout(self.sync_line_container)

        layout.addStretch()

        word_controls = QHBoxLayout()

        self.prev_button = QPushButton("← Prev Word")
        self.prev_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.prev_button.clicked.connect(lambda: self.move_word(-1))

        self.mark_button = QPushButton("Mark Time  [Space]")
        self.mark_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mark_button.setShortcut(Qt.Key.Key_Space)
        self.mark_button.clicked.connect(self.mark_word)

        self.next_button = QPushButton("Next Word →")
        self.next_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.next_button.clicked.connect(lambda: self.move_word(1))

        self.done_button = QPushButton("Done & Save")
        self.done_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.done_button.clicked.connect(self.exit_sync_mode)

        word_controls.addWidget(self.prev_button)
        word_controls.addWidget(self.mark_button)
        word_controls.addWidget(self.next_button)
        word_controls.addStretch()
        word_controls.addWidget(self.done_button)

        layout.addLayout(word_controls)

        self.sync_progress_label = QLabel("")
        self.sync_progress_label.setStyleSheet("color: gray;")
        layout.addWidget(self.sync_progress_label)

        return page

    # -- song loading -----------------------------------------------

    def load_song(self, song):

        self.current_song = song
        self.current_lyrics = None

        self.title.setText(f"Lyrics Editor - {song['name']}")
        self.status_label.setText("")
        self.text_edit.clear()
        self.save_button.setEnabled(True)
        self.sync_button.setEnabled(False)
        self.auto_sync_button.setEnabled(True)
        self.views.setCurrentIndex(0)
        self.go_back_reset()

        audio_path = Path(song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            self.save_button.setEnabled(False)
            return

        self.current_lyrics = LyricsManager.load(song)
        self.text_edit.setPlainText(LyricsManager.to_text(self.current_lyrics))

        if self.current_lyrics.get("lines"):
            self.status_label.setText("Loaded existing lyrics")
            self.sync_button.setEnabled(True)
        self.auto_sync_button.setEnabled(True)

    def go_back_reset(self):
        self.sync_timer.stop()
        self.player.stop()
        self._was_playing = False
        self._sync_words = []
        self._sync_index = 0

    def go_back(self):
        self.go_back_reset()
        self.back_requested.emit()

    # -- edit view actions ------------------------------------------

    def save_lyrics(self, quiet=False):

        if not self.current_song:
            return

        text = self.text_edit.toPlainText()
        lyrics = LyricsManager.from_text(text, previous=self.current_lyrics)

        try:
            LyricsManager.save(self.current_song, lyrics)
        except OSError as e:
            QMessageBox.warning(self, "Save Failed", str(e))
            return False

        self.current_lyrics = lyrics
        self._mark_has_lyrics()

        if not quiet:
            word_count = sum(
                len(line["words"]) for line in lyrics["lines"]
            )
            self.status_label.setText(
                f"Saved {len(lyrics['lines'])} lines, {word_count} words"
            )
        return True

    def _mark_has_lyrics(self):
        try:
            fresh = self.song_manager.get_song(self.current_song["id"])
            if fresh:
                fresh["has_lyrics"] = True
                self.song_manager.save_song(fresh)
                self.current_song["has_lyrics"] = True
        except (OSError, json.JSONDecodeError):
            pass

    # -- auto sync ----------------------------------------------------

    def start_auto_sync(self):

        if not self.current_song:
            return

        audio_path = Path(self.current_song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            return

        self._set_busy(True)
        self.status_label.setText(
            "Transcribing audio… (first run downloads the model)"
        )

        self._worker = TranscriptionWorker(str(audio_path), self)
        self._worker.transcript_ready.connect(self.on_transcription_done)
        self._worker.failed.connect(self.on_transcription_failed)
        self._worker.start()

    def on_transcription_done(self, segments):

        self._set_busy(False)

        if not segments:
            self.status_label.setText("Transcription returned no words")
            return

        has_lyrics = bool(
            self.current_lyrics and self.current_lyrics.get("lines")
        )

        if has_lyrics:
            # Align transcript timestamps onto the user's own lyrics
            heard_words = [
                w for seg in segments for w in seg["words"]
            ]
            lyrics = copy.deepcopy(self.current_lyrics)
            LyricsManager.align_times(lyrics, heard_words)
        else:
            # No lyrics yet — generate them directly from the transcript
            lyrics = LyricsManager.from_transcript(segments)

        try:
            LyricsManager.save(self.current_song, lyrics)
        except OSError as e:
            QMessageBox.warning(self, "Save Failed", str(e))
            return

        self.current_lyrics = lyrics
        self.text_edit.setPlainText(LyricsManager.to_text(lyrics))
        self.sync_button.setEnabled(True)
        self._mark_has_lyrics()

        word_count = sum(
            len(line["words"]) for line in lyrics["lines"]
        )
        line_count = len(lyrics["lines"])
        if has_lyrics:
            self.status_label.setText(
                f"Auto-synced {word_count} words — review in Sync Mode"
            )
        else:
            self.status_label.setText(
                f"Generated {line_count} lines, {word_count} words "
                "from audio"
            )

    def on_transcription_failed(self, message):

        self._set_busy(False)
        self.status_label.setText("")
        QMessageBox.warning(
            self,
            "Transcription Failed",
            f"Could not transcribe audio:\n{message}",
        )

    def _set_busy(self, busy):
        for button in (
            self.save_button,
            self.sync_button,
            self.auto_sync_button,
        ):
            button.setEnabled(not busy)
        self.text_edit.setEnabled(not busy)

    # -- sync mode ---------------------------------------------------

    def enter_sync_mode(self):

        if not self.current_song or not self.current_lyrics:
            return
        if not self.current_lyrics.get("lines"):
            return

        audio_path = Path(self.current_song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            return

        # Flatten words across all lines, keeping references to the
        # dicts inside current_lyrics so edits write through.
        self._sync_words = [
            word
            for line in self.current_lyrics["lines"]
            for word in line["words"]
        ]
        if not self._sync_words:
            return

        # Resume at the first word that has no timestamp yet
        self._sync_index = next(
            (i for i, w in enumerate(self._sync_words) if w.get("time") is None),
            len(self._sync_words) - 1,
        )

        self.player.load(audio_path)
        self.player.set_volume(0.8)

        duration = self.player.duration
        if duration:
            self.sync_seek_slider.setRange(0, int(duration * 1000))
            self.sync_duration_label.setText(format_time(duration))

        self.sync_play_button.setText("Play")
        self._was_playing = False
        self.render_sync_line()
        self.update_sync_position()

        self.views.setCurrentIndex(1)
        self.sync_timer.start()

    def exit_sync_mode(self):

        self.sync_timer.stop()
        self.player.stop()
        self._was_playing = False

        # Save lyrics (with timestamps) directly from the structure —
        # the text edit may be stale relative to timed words.
        try:
            LyricsManager.save(self.current_song, self.current_lyrics)
        except OSError as e:
            QMessageBox.warning(self, "Save Failed", str(e))

        timed = sum(1 for w in self._sync_words if w.get("time") is not None)
        self.status_label.setText(
            f"Sync saved — {timed}/{len(self._sync_words)} words timed"
        )
        self.views.setCurrentIndex(0)

    def toggle_sync_playback(self):

        if self.player.is_playing:
            self.player.pause()
            self.sync_play_button.setText("Resume")
        elif self.player.is_paused:
            self.player.resume()
            self.sync_play_button.setText("Pause")
        else:
            self.player.play()
            self.sync_play_button.setText("Pause")

        self._was_playing = self.player.is_playing

    def update_sync_position(self):

        position = self.player.position
        self.sync_position_label.setText(format_time(position))
        self.sync_time_label.setText(format_time(position))

        if not self.sync_seek_slider.isSliderDown():
            self.sync_seek_slider.setValue(int(position * 1000))

        # Natural end of track -> reset transport
        if self._was_playing and not (
            self.player.is_playing or self.player.is_paused
        ):
            self._was_playing = False
            self.sync_play_button.setText("Play")

    def on_sync_seek(self):
        if self.player.is_playing or self.player.is_paused:
            self.player.seek(self.sync_seek_slider.value() / 1000.0)

    def mark_word(self):

        if not self._sync_words:
            return

        word = self._sync_words[self._sync_index]
        word["time"] = round(self.player.position, 3)

        if self._sync_index < len(self._sync_words) - 1:
            self._sync_index += 1
        self.render_sync_line()

    def move_word(self, delta):

        new_index = self._sync_index + delta
        if 0 <= new_index < len(self._sync_words):
            self._sync_index = new_index
            self.render_sync_line()

    def render_sync_line(self):
        """Rebuild the word chips for the line containing current word."""

        # Clear existing chips
        while self.sync_line_container.count():
            item = self.sync_line_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._sync_words:
            return

        # Locate which line the current word belongs to
        flat = 0
        current_line = None
        current_word_pos = 0
        for line in self.current_lyrics["lines"]:
            words = line["words"]
            if flat <= self._sync_index < flat + len(words):
                current_line = words
                current_word_pos = self._sync_index - flat
                break
            flat += len(words)

        if current_line is None:
            return

        timed_count = sum(
            1 for w in self._sync_words if w.get("time") is not None
        )
        self.sync_progress_label.setText(
            f"Word {self._sync_index + 1}/{len(self._sync_words)}  •  "
            f"{timed_count} timed"
        )

        for i, word in enumerate(current_line):
            label = QLabel(word["text"])
            if i == current_word_pos:
                label.setStyleSheet(
                    "font-size: 20px; font-weight: bold; color: #2563eb;"
                )
            elif word.get("time") is not None:
                label.setStyleSheet("font-size: 20px; color: #16a34a;")
            else:
                label.setStyleSheet("font-size: 20px; color: #9ca3af;")
            self.sync_line_container.addWidget(label)
