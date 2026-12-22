import copy
import json
import time
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QDoubleSpinBox,
    QInputDialog,
    QFrame,
    QToolButton,
    QMenu,
)
from PySide6.QtCore import Signal, Qt, QTimer

from core.audio_player import AudioPlayer
from core.lyrics_manager import LyricsManager
from core.song_manager import SongManager
from gui.transcription_worker import TranscriptionWorker


def format_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class WordRow(QFrame):
    """One editable word: text field + timestamp spinbox."""

    changed = Signal()

    def __init__(self, word, parent=None):
        super().__init__(parent)
        self.word = word

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        self.text_edit = QLineEdit(word["text"])
        self.text_edit.setPlaceholderText("word")

        self.time_spin = QDoubleSpinBox()
        self.time_spin.setRange(0.0, 3600.0)
        self.time_spin.setDecimals(2)
        self.time_spin.setSingleStep(0.1)
        self.time_spin.setSuffix(" s")
        self.time_spin.setFixedWidth(110)
        if word.get("time") is not None:
            self.time_spin.setValue(word["time"])

        layout.addWidget(self.text_edit, stretch=1)
        layout.addWidget(self.time_spin)

        self.text_edit.editingFinished.connect(self._apply)
        self.time_spin.valueChanged.connect(self._apply_time)

    def _apply(self):
        self.word["text"] = self.text_edit.text()
        self.changed.emit()

    def _apply_time(self, value):
        # Only mark as timed once the user actually touches the field
        if not self.time_spin.hasFocus() and self.word.get("time") is None:
            return
        self.word["time"] = round(value, 3)
        self.changed.emit()


class LyricsEditorPage(QWidget):

    back_requested = Signal()
    open_player_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.current_song = None
        self.current_lyrics = None
        self.song_manager = SongManager()

        self.player = AudioPlayer()
        self._worker = None
        self._word_rows = []

        self.setup_ui()

        self.position_timer = QTimer(self)
        self.position_timer.setInterval(100)
        self.position_timer.timeout.connect(self.update_position)

        self.busy_timer = QTimer(self)
        self.busy_timer.setInterval(1000)
        self._busy_start = 0.0
        self.busy_timer.timeout.connect(self._update_busy_status)

    # -- UI -----------------------------------------------------------

    def setup_ui(self):

        layout = QVBoxLayout(self)

        header = QHBoxLayout()

        back_button = QPushButton("← Back")
        back_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        back_button.clicked.connect(self.go_back)
        header.addWidget(back_button)
        header.addStretch()

        player_button = QPushButton("Open Player →")
        player_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        player_button.clicked.connect(self.open_player)
        header.addWidget(player_button)

        layout.addLayout(header)

        self.title = QLabel("Lyrics Editor")
        layout.addWidget(self.title)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- left: line list ---
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.line_list = QListWidget()
        self.line_list.currentRowChanged.connect(self.on_line_selected)
        left_layout.addWidget(self.line_list)

        line_buttons = QHBoxLayout()

        self.add_button = QPushButton("Add Line")
        self.add_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.add_button.clicked.connect(self.add_line)

        self.delete_button = QPushButton("Delete")
        self.delete_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.delete_button.clicked.connect(self.delete_line)

        self.up_button = QPushButton("↑")
        self.up_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.up_button.clicked.connect(lambda: self.move_line(-1))

        self.down_button = QPushButton("↓")
        self.down_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.down_button.clicked.connect(lambda: self.move_line(1))

        for b in (self.add_button, self.delete_button,
                  self.up_button, self.down_button):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        line_buttons.addWidget(self.add_button)
        line_buttons.addWidget(self.delete_button)
        line_buttons.addWidget(self.up_button)
        line_buttons.addWidget(self.down_button)

        left_layout.addLayout(line_buttons)
        splitter.addWidget(left)

        # --- right: word/timestamp editor ---
        right = QWidget()
        right_layout = QVBoxLayout(right)

        # Audition transport
        transport = QHBoxLayout()

        self.play_button = QPushButton("Play")
        self.play_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.play_button.clicked.connect(self.toggle_playback)
        self.play_button.setEnabled(False)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stop_button.clicked.connect(self.player.stop)
        self.stop_button.setEnabled(False)

        self.position_label = QLabel("0:00")

        transport.addWidget(self.play_button)
        transport.addWidget(self.stop_button)
        transport.addStretch()
        transport.addWidget(self.position_label)
        right_layout.addLayout(transport)

        # Word rows
        self.words_container = QWidget()
        self.words_layout = QVBoxLayout(self.words_container)
        self.words_layout.setContentsMargins(0, 0, 0, 0)
        self.words_layout.setSpacing(2)
        self.words_layout.addStretch()
        right_layout.addWidget(self.words_container, stretch=1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        layout.addWidget(splitter, stretch=1)

        # Bottom controls
        controls = QHBoxLayout()

        self.save_button = QPushButton("Save Lyrics")
        self.save_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.save_button.clicked.connect(lambda: self.save_lyrics(False))
        self.save_button.setEnabled(False)

        self.auto_sync_button = QToolButton()
        self.auto_sync_button.setText("Auto Sync")
        self.auto_sync_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.auto_sync_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.auto_sync_button.setEnabled(False)
        self.auto_sync_button.setToolTip(
            "Generate lyrics from audio, or auto-assign timestamps "
            "to existing lyrics"
        )

        sync_menu = QMenu(self.auto_sync_button)
        self._align_action = sync_menu.addAction(
            "Align timestamps to existing lyrics"
        )
        self._generate_action = sync_menu.addAction(
            "Regenerate lyrics from audio (overwrites wording)"
        )
        self._align_action.triggered.connect(
            lambda: self.start_auto_sync("align")
        )
        self._generate_action.triggered.connect(
            lambda: self.start_auto_sync("generate")
        )
        self.auto_sync_button.setMenu(sync_menu)
        self._sync_mode = "generate"

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: gray;")

        controls.addWidget(self.save_button)
        controls.addWidget(self.auto_sync_button)
        controls.addStretch()
        controls.addWidget(self.status_label)

        layout.addLayout(controls)

    # -- song loading -----------------------------------------------

    def load_song(self, song):

        self.current_song = song
        self.current_lyrics = None

        self.title.setText(f"Lyrics Editor - {song['name']}")
        self.status_label.setText("")
        self.line_list.clear()
        self._clear_word_rows()
        self.save_button.setEnabled(False)
        self.auto_sync_button.setEnabled(False)
        self.play_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.player.stop()
        self.position_timer.stop()

        audio_path = Path(song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            return

        self.player.load(audio_path)
        self.player.set_volume(0.8)
        self.current_lyrics = LyricsManager.load(song)
        self._refresh_line_list()

        has_lines = bool(self.current_lyrics.get("lines"))
        self.save_button.setEnabled(True)
        self.auto_sync_button.setEnabled(True)
        self._align_action.setEnabled(has_lines)
        self._generate_action.setEnabled(True)
        self.play_button.setEnabled(True)
        self.stop_button.setEnabled(True)

        if has_lines:
            self.line_list.setCurrentRow(0)
            self.status_label.setText("Loaded existing lyrics")
        else:
            self.status_label.setText(
                "No lyrics yet — use Auto Sync or Add Line"
            )

    def go_back(self):
        self.position_timer.stop()
        self.player.stop()
        self.back_requested.emit()

    def open_player(self):
        self.position_timer.stop()
        self.player.stop()
        self.open_player_requested.emit(self.current_song)

    # -- line list ----------------------------------------------------

    def _line_text(self, line):
        return " ".join(w.get("text", "") for w in line.get("words", []))

    def _refresh_line_list(self, select_row=0):
        self.line_list.blockSignals(True)
        self.line_list.clear()
        for line in self.current_lyrics.get("lines", []):
            text = self._line_text(line)
            item = QListWidgetItem(text if text else "(empty line)")
            self.line_list.addItem(item)
        self.line_list.blockSignals(False)
        if self.line_list.count():
            self.line_list.setCurrentRow(
                min(select_row, self.line_list.count() - 1)
            )
        else:
            self._clear_word_rows()

    def _selected_line_index(self):
        return self.line_list.currentRow()

    def _selected_line(self):
        if self.current_lyrics is None:
            return None
        idx = self._selected_line_index()
        if idx < 0 or idx >= len(self.current_lyrics["lines"]):
            return None
        return self.current_lyrics["lines"][idx]

    def on_line_selected(self, row):
        self._clear_word_rows()
        line = self._selected_line()
        if line is None:
            return
        for word in line.get("words", []):
            row_widget = WordRow(word, self.words_container)
            row_widget.changed.connect(self._on_word_changed)
            self.words_layout.insertWidget(
                self.words_layout.count() - 1, row_widget
            )
            self._word_rows.append(row_widget)

    def _clear_word_rows(self):
        for row in self._word_rows:
            row.setParent(None)
            row.deleteLater()
        self._word_rows = []

    def _on_word_changed(self):
        # Update the list item's display text
        idx = self._selected_line_index()
        if 0 <= idx < self.line_list.count():
            line = self.current_lyrics["lines"][idx]
            text = self._line_text(line)
            item = self.line_list.item(idx)
            block = self.line_list.blockSignals(True)
            item.setText(text if text else "(empty line)")
            self.line_list.blockSignals(block)

    # -- line operations ----------------------------------------------

    def add_line(self):
        text, ok = QInputDialog.getText(
            self, "Add Line", "Lyrics for this line:"
        )
        if not ok:
            return
        words = [
            {"text": w, "time": None} for w in text.split() if w
        ]
        if not words:
            return
        self.current_lyrics["lines"].append({"words": words})
        self._refresh_line_list(len(self.current_lyrics["lines"]) - 1)

    def delete_line(self):
        idx = self._selected_line_index()
        if idx < 0:
            return
        del self.current_lyrics["lines"][idx]
        self._refresh_line_list(max(0, idx - 1))

    def move_line(self, delta):
        idx = self._selected_line_index()
        lines = self.current_lyrics["lines"]
        new_idx = idx + delta
        if idx < 0 or not (0 <= new_idx < len(lines)):
            return
        lines[idx], lines[new_idx] = lines[new_idx], lines[idx]
        self._refresh_line_list(new_idx)

    # -- save ---------------------------------------------------------

    def save_lyrics(self, quiet=False):

        if not self.current_song:
            return False

        try:
            LyricsManager.save(self.current_song, self.current_lyrics)
        except OSError as e:
            QMessageBox.warning(self, "Save Failed", str(e))
            return False

        self._mark_has_lyrics()

        if not quiet:
            word_count = sum(
                len(line["words"])
                for line in self.current_lyrics.get("lines", [])
            )
            timed = sum(
                1
                for line in self.current_lyrics.get("lines", [])
                for w in line["words"]
                if w.get("time") is not None
            )
            self.status_label.setText(
                f"Saved {len(self.current_lyrics['lines'])} lines, "
                f"{word_count} words ({timed} timed)"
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

    def start_auto_sync(self, mode="generate"):

        if not self.current_song:
            return

        has_lyrics = bool(
            self.current_lyrics and self.current_lyrics.get("lines")
        )
        if mode == "align" and not has_lyrics:
            QMessageBox.information(
                self,
                "No Lyrics",
                "This song has no lyrics to align. "
                "Use 'Regenerate lyrics from audio' instead.",
            )
            return
        if mode == "generate" and has_lyrics:
            reply = QMessageBox.question(
                self,
                "Overwrite Lyrics?",
                "This will replace the existing lyrics with "
                "Whisper's transcription of the audio. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._sync_mode = mode
        audio_path = Path(self.current_song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            return

        self._set_busy(True)
        self._busy_start = time.time()
        self.status_label.setText("Transcribing audio… 0s")
        self.busy_timer.start()

        self._worker = TranscriptionWorker(str(audio_path), self)
        self._worker.transcript_ready.connect(self.on_transcription_done)
        self._worker.failed.connect(self.on_transcription_failed)
        self._worker.start()

    def _update_busy_status(self):
        elapsed = int(time.time() - self._busy_start)
        self.status_label.setText(f"Transcribing audio… {elapsed}s")

    def on_transcription_done(self, segments):

        self.busy_timer.stop()
        self._set_busy(False)

        if not segments:
            self.status_label.setText("Transcription returned no words")
            return

        if self._sync_mode == "align":
            heard_words = [w for seg in segments for w in seg["words"]]
            lyrics = copy.deepcopy(self.current_lyrics)
            LyricsManager.align_times(lyrics, heard_words)
        else:
            lyrics = LyricsManager.from_transcript(segments)

        try:
            LyricsManager.save(self.current_song, lyrics)
        except OSError as e:
            QMessageBox.warning(self, "Save Failed", str(e))
            return

        self.current_lyrics = lyrics
        self._refresh_line_list(0)
        self._mark_has_lyrics()

        word_count = sum(
            len(line["words"]) for line in lyrics["lines"]
        )
        if self._sync_mode == "align":
            self.status_label.setText(
                f"Auto-synced {word_count} words — review timestamps"
            )
        else:
            self.status_label.setText(
                f"Generated {len(lyrics['lines'])} lines, "
                f"{word_count} words from audio"
            )

    def on_transcription_failed(self, message):

        self.busy_timer.stop()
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
            self.auto_sync_button,
            self.add_button,
            self.delete_button,
        ):
            button.setEnabled(not busy)

    # -- audition playback ----------------------------------------------

    def toggle_playback(self):

        if not self.current_song:
            return

        if self.player.is_playing:
            self.player.pause()
            self.play_button.setText("Resume")
            self.position_timer.stop()
        elif self.player.is_paused:
            self.player.resume()
            self.play_button.setText("Pause")
            self.position_timer.start()
        else:
            self.player.play()
            self.play_button.setText("Pause")
            self.position_timer.start()

    def update_position(self):

        self.position_label.setText(
            format_time(self.player.position)
        )

        if not (self.player.is_playing or self.player.is_paused):
            self.position_timer.stop()
            self.play_button.setText("Play")
            self.position_label.setText(format_time(self.player.position))
