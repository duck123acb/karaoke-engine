from pathlib import Path

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QSlider,
    QMessageBox,
)
from PySide6.QtCore import Signal, Qt, QTimer

from core.audio_player import AudioPlayer


def format_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class PlayerPage(QWidget):

    back_requested = Signal()

    def __init__(self):
        super().__init__()

        self.current_song = None
        self.player = AudioPlayer()
        self._was_playing = False

        self.setup_ui()

        # Poll playback position ~10x per second for UI updates
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.update_progress)

    def setup_ui(self):

        layout = QVBoxLayout(self)

        header = QHBoxLayout()

        back_button = QPushButton("← Back")
        back_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        back_button.clicked.connect(self.go_back)
        header.addWidget(back_button)
        header.addStretch()

        layout.addLayout(header)

        self.title = QLabel("Karaoke Player")
        layout.addWidget(self.title)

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
        layout.addStretch()

    def load_song(self, song):

        self.current_song = song

        self.title.setText(f"Karaoke Player - {song['name']}")

        audio_path = Path(song["path"])
        if not audio_path.exists():
            QMessageBox.warning(
                self,
                "Missing Audio",
                f"Audio file not found:\n{audio_path}",
            )
            self.play_button.setEnabled(False)
            return

        self.player.load(audio_path)
        self.seek_slider.setEnabled(True)
        self.play_button.setText("Play")
        self._was_playing = False

        duration = self.player.duration
        if duration:
            self.seek_slider.setRange(0, int(duration * 1000))
            self.duration_label.setText(format_time(duration))

        self.play_button.setEnabled(True)
        self.timer.start()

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

        # Song ended on its own: reset transport state
        if self._was_playing and not (
            self.player.is_playing or self.player.is_paused
        ):
            self._was_playing = False
            self.play_button.setText("Play")
            self.seek_slider.setValue(0)
            self.time_label.setText("0:00")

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
        self.back_requested.emit()
