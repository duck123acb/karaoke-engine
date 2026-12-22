import bisect
import math
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QSlider,
    QMessageBox,
    QDoubleSpinBox,
)
from PySide6.QtCore import Signal, Qt, QTimer

from core.audio_player import AudioPlayer
from core.lyrics_manager import LyricsManager
from core.song_manager import SongManager


def format_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


# Word chip styles by state
STYLE_CURRENT = "font-size: 28px; font-weight: bold; color: #2563eb;"
STYLE_SUNG = "font-size: 28px; color: #e5e7eb;"
STYLE_UPCOMING = "font-size: 28px; color: #6b7280;"
STYLE_NEXT_LINE = "font-size: 18px; color: #9ca3af;"


class PlayerPage(QWidget):

    back_requested = Signal()
    open_editor_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.current_song = None
        self.song_manager = SongManager()
        self.player = AudioPlayer()
        self.lyrics = None
        self._flat_words = []      # [(line_idx, word_idx, word_dict)]
        self._word_times = []      # parallel list of times or None
        self._timed_indices = []   # indices into _flat_words that have times
        self._timed_word_times = []  # times of timed words, sorted
        self._displayed_line = -1  # line_idx currently shown in lyrics_area
        self._was_playing = False
        self._line_labels = {}     # line_idx -> [QLabel, ...]
        self._no_lyrics_label = None

        self.setup_ui()

        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.update_progress)

    def setup_ui(self):

        layout = QVBoxLayout(self)

        header = QHBoxLayout()

        back_button = QPushButton("← Back")
        back_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        back_button.clicked.connect(self.go_back)
        header.addWidget(back_button)
        header.addStretch()

        editor_button = QPushButton("Edit Lyrics")
        editor_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        editor_button.clicked.connect(self.open_editor)
        header.addWidget(editor_button)

        layout.addLayout(header)

        self.title = QLabel("Karaoke Player")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)

        # Lyric display area
        self.lyrics_area = QVBoxLayout()
        self.lyrics_area.setSpacing(12)
        self.lyrics_area.addStretch()
        layout.addLayout(self.lyrics_area, stretch=1)

        # Countdown shown during pauses before the next lyric line
        self.countdown_label = QLabel("")
        self.countdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown_label.setStyleSheet(
            "font-size: 72px; font-weight: bold; color: #2563eb;"
        )
        self.countdown_label.hide()
        layout.addWidget(self.countdown_label)

        # Transport controls
        controls = QHBoxLayout()

        self.play_button = QPushButton("Play")
        self.play_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.play_button.clicked.connect(self.toggle_playback)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stop_button.clicked.connect(self.player.stop)

        controls.addWidget(self.play_button)
        controls.addWidget(self.stop_button)

        controls.addWidget(QLabel("Offset"))
        self.offset_spin = QDoubleSpinBox()
        self.offset_spin.setRange(-10.0, 10.0)
        self.offset_spin.setDecimals(2)
        self.offset_spin.setSingleStep(0.05)
        self.offset_spin.setSuffix(" s")
        self.offset_spin.setFixedWidth(90)
        self.offset_spin.setToolTip(
            "Shift lyric timing: negative = lyrics come sooner, "
            "positive = lyrics pushed back"
        )
        self.offset_spin.valueChanged.connect(self._on_offset_changed)
        controls.addWidget(self.offset_spin)

        controls.addStretch()

        layout.addLayout(controls)

        # Seek slider + time labels
        seek_row = QHBoxLayout()

        self.time_label = QLabel("0:00")
        self.duration_label = QLabel("0:00")

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 0)
        self.seek_slider.sliderReleased.connect(self.on_seek_released)

        seek_row.addWidget(self.time_label)
        seek_row.addWidget(self.seek_slider)
        seek_row.addWidget(self.duration_label)

        layout.addLayout(seek_row)

        # Volume
        volume_row = QHBoxLayout()

        volume_row.addWidget(QLabel("Volume"))

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.valueChanged.connect(
            lambda v: self.player.set_volume(v / 100.0)
        )

        volume_row.addWidget(self.volume_slider)

        layout.addLayout(volume_row)

    # -- song loading -----------------------------------------------

    def load_song(self, song):

        self.current_song = song
        self.title.setText(f"Karaoke Player - {song['name']}")
        self._displayed_line = -1
        self._line_labels = {}
        self._no_lyrics_label = None
        self._was_playing = False
        self.clear_lyrics_display()
        self.countdown_label.hide()

        # Restore this song's saved lyric offset without re-saving it
        self.offset_spin.blockSignals(True)
        self.offset_spin.setValue(float(song.get("lyric_offset", 0.0)))
        self.offset_spin.blockSignals(False)

        # Prefer instrumental stem; fall back to original audio
        audio_path = self._resolve_audio(song)
        if audio_path is None or not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found for '{song['name']}'.",
            )
            self.play_button.setEnabled(False)
            return

        self.player.load(audio_path)
        self.player.set_volume(self.volume_slider.value() / 100.0)

        duration = self.player.duration
        if duration:
            self.seek_slider.setRange(0, int(duration * 1000))
            self.duration_label.setText(format_time(duration))

        self.lyrics = LyricsManager.load(song)
        self._build_word_index()
        self._render_lyrics(0.0)

        self.play_button.setEnabled(True)
        self.play_button.setText("Play")
        self.timer.start()

    def _resolve_audio(self, song):
        folder = Path(song["folder"])
        if song.get("instrumental_audio"):
            return folder / song["instrumental_audio"]
        if song.get("original_audio"):
            return folder / song["original_audio"]
        return Path(song["path"])

    def _build_word_index(self):
        """Flatten words and collect timed positions for bisect."""
        self._flat_words = []
        self._word_times = []
        self._timed_indices = []
        self._timed_word_times = []

        if not self.lyrics:
            return

        for line_idx, line in enumerate(self.lyrics.get("lines", [])):
            for word_idx, word in enumerate(line.get("words", [])):
                self._flat_words.append((line_idx, word_idx, word))
                t = word.get("time")
                self._word_times.append(t)
                if t is not None:
                    self._timed_indices.append(len(self._flat_words) - 1)
                    self._timed_word_times.append(t)

    # -- lyric display ----------------------------------------------

    def clear_lyrics_display(self):
        while self.lyrics_area.count():
            item = self.lyrics_area.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.lyrics_area.addStretch()

    def _line_for_position(self, position):
        """Return index of lyric line active at `position`.

        Uses the last timed word at or before the position.
        """
        if not self._timed_indices:
            return 0
        times = [
            self._flat_words[i][2].get("time")
            for i in self._timed_indices
        ]
        idx = bisect.bisect_right(times, position) - 1
        if idx < 0:
            return 0
        return self._flat_words[self._timed_indices[idx]][0]

    def _active_word_for_position(self, position):
        """Return (line_idx, word_idx) of the word being sung, or None."""
        if not self._timed_indices:
            return None
        times = [
            self._flat_words[i][2].get("time")
            for i in self._timed_indices
        ]
        idx = bisect.bisect_right(times, position) - 1
        if idx < 0:
            return None
        flat_idx = self._timed_indices[idx]
        line_idx, word_idx, _ = self._flat_words[flat_idx]
        return line_idx, word_idx

    def _prev_timed_time(self, position):
        """Time of last timed word at/before position, or None."""
        if not self._timed_word_times:
            return None
        idx = bisect.bisect_right(self._timed_word_times, position) - 1
        return self._timed_word_times[idx] if idx >= 0 else None

    def _next_timed_time(self, position):
        """Time of next timed word after position, or None."""
        if not self._timed_word_times:
            return None
        idx = bisect.bisect_right(self._timed_word_times, position)
        return (
            self._timed_word_times[idx]
            if idx < len(self._timed_word_times)
            else None
        )

    def _update_countdown(self, lyric_position):
        """Show a 3-2-1 countdown during pauses before the next line."""
        label = self.countdown_label
        nxt = self._next_timed_time(lyric_position)
        if nxt is None:
            label.hide()
            return

        prev = self._prev_timed_time(lyric_position)
        gap = nxt - (prev if prev is not None else 0.0)
        remaining = nxt - lyric_position

        # Only count down for real pauses (>= 2s between words),
        # and only during the final 3 seconds before the next word
        if gap >= 2.0 and 0.0 < remaining <= 3.0:
            label.setText(str(max(1, math.ceil(remaining))))
            label.show()
        else:
            label.hide()

    def _render_lyrics(self, position):
        """Show current line large + next line small; highlight active word."""

        if not self.lyrics or not self.lyrics.get("lines"):
            if self._no_lyrics_label is None:
                label = QLabel("No lyrics for this song")
                label.setStyleSheet("color: gray; font-size: 18px;")
                label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.lyrics_area.insertWidget(0, label)
                self._no_lyrics_label = label
            return

        current_line_idx = self._line_for_position(position)
        active = self._active_word_for_position(position)

        # Rebuild display only when the line changes
        if current_line_idx != self._displayed_line:
            self._rebuild_lyric_lines(current_line_idx)
            self._displayed_line = current_line_idx

        self._style_active_line(current_line_idx, active)

    def _rebuild_lyric_lines(self, current_line_idx):
        """Recreate word chips for current + next line."""

        # Remove old lyric widgets (keep the stretch at the end)
        while self.lyrics_area.count() > 1:
            item = self.lyrics_area.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._line_labels = {}

        lines = self.lyrics["lines"]
        for offset, style in ((0, None), (1, STYLE_NEXT_LINE)):
            line_idx = current_line_idx + offset
            if line_idx >= len(lines):
                break
            line = lines[line_idx]

            row = QHBoxLayout()
            row.setSpacing(10)
            row.addStretch()

            labels = []
            for word in line.get("words", []):
                label = QLabel(word["text"])
                label.setStyleSheet(style or STYLE_UPCOMING)
                labels.append(label)
                row.addWidget(label)

            row.addStretch()
            container = QWidget()
            container.setLayout(row)
            self.lyrics_area.insertWidget(
                self.lyrics_area.count() - 1, container
            )
            self._line_labels[line_idx] = labels

    def _style_active_line(self, current_line_idx, active):
        """Update word chip styles for the current line."""

        labels = self._line_labels.get(current_line_idx)
        if not labels:
            return

        active_word_idx = active[1] if active and active[0] == current_line_idx else -1

        # Find position of each word within its line for sung/current state
        for word_idx, label in enumerate(labels):
            if word_idx == active_word_idx:
                label.setStyleSheet(STYLE_CURRENT)
            elif active_word_idx >= 0 and word_idx < active_word_idx:
                label.setStyleSheet(STYLE_SUNG)
            elif active_word_idx < 0:
                # Before first timed word: all upcoming
                label.setStyleSheet(STYLE_UPCOMING)
            else:
                label.setStyleSheet(STYLE_UPCOMING)

    # -- transport ----------------------------------------------------

    def toggle_playback(self):

        if not self.current_song:
            return

        if self.player.is_playing:
            self.player.pause()
            self.play_button.setText("Resume")
        elif self.player.is_paused:
            self.player.resume()
            self.play_button.setText("Pause")
        else:
            self.player.play()
            self.play_button.setText("Pause")

        self._was_playing = self.player.is_playing

    def update_progress(self):

        if not self.current_song:
            return

        position = self.player.position
        duration = self.player.duration or 0

        self.time_label.setText(format_time(position))

        if duration and not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(position * 1000))

        # Negative offset = lyrics sooner, positive = lyrics later
        lyric_position = position - self.offset_spin.value()
        self._render_lyrics(lyric_position)
        self._update_countdown(lyric_position)

        # Song ended on its own: reset transport state
        if self._was_playing and not (
            self.player.is_playing or self.player.is_paused
        ):
            self._was_playing = False
            self.play_button.setText("Play")
            self.seek_slider.setValue(0)
            self.time_label.setText("0:00")
            self._render_lyrics(-self.offset_spin.value())

    def _on_offset_changed(self, value):
        """Persist the lyric offset to song.json as it's adjusted."""
        if not self.current_song:
            return
        self.current_song["lyric_offset"] = value
        self.song_manager.save_song(self.current_song)

    def on_seek_released(self):
        if not self.current_song:
            return
        if not (self.player.is_playing or self.player.is_paused):
            return
        self.player.seek(self.seek_slider.value() / 1000.0)

    def go_back(self):

        self.timer.stop()
        self.player.stop()
        self._was_playing = False
        self._displayed_line = -1
        self.clear_lyrics_display()
        self._no_lyrics_label = None
        self.countdown_label.hide()
        self.back_requested.emit()

    def open_editor(self):

        self.timer.stop()
        self.player.stop()
        self._was_playing = False
        self.countdown_label.hide()
        self.open_editor_requested.emit(self.current_song)
