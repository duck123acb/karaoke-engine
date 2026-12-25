from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QInputDialog,
    QToolButton,
    QMenu,
    QDialog,
    QListWidget,
    QListWidgetItem,
    QDialogButtonBox,
    QComboBox,
)

from PySide6.QtCore import Signal, Qt

from core.song_manager import SongManager
from core import transcriber
from core.transcriber import MODEL_CHOICES
from gui.youtube_worker import (
    YoutubeImportWorker,
    YoutubeSearchWorker,
    InstrumentalDownloadWorker,
)
from gui.vocal_worker import VocalRemovalWorker


class InstrumentalPickerDialog(QDialog):
    """Lets the user pick a YouTube search result."""

    def __init__(self, results, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choose Instrumental")
        self.resize(560, 320)

        layout = QVBoxLayout(self)

        self.list = QListWidget()
        for r in results:
            duration = r.get("duration")
            suffix = (
                f"  ({duration // 60}:{duration % 60:02d})"
                if duration
                else ""
            )
            item = QListWidgetItem(f"{r['title']}{suffix}")
            item.setData(Qt.ItemDataRole.UserRole, r["url"])
            self.list.addItem(item)
        layout.addWidget(self.list)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_url(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None


class SongEntry(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)
    delete_requested = Signal(object)
    youtube_instrumental_requested = Signal(object)
    reduce_vocals_requested = Signal(object)

    def __init__(self, song):
        super().__init__()

        self.song = song

        layout = QHBoxLayout(self)

        info_layout = QVBoxLayout()

        title = QLabel(song["name"])
        title.setStyleSheet("font-weight: bold;")

        status = QLabel(self._status_text(song))
        status.setStyleSheet("color: gray;")

        info_layout.addWidget(title)
        info_layout.addWidget(status)

        edit_button = QPushButton("Edit Lyrics")
        play_button = QPushButton("Open Player")
        delete_button = QPushButton("Remove")

        for button in (edit_button, play_button, delete_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Instrumental options menu
        self.instrumental_button = QToolButton()
        self.instrumental_button.setText("Instrumental")
        self.instrumental_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.instrumental_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        menu = QMenu(self.instrumental_button)
        yt_action = menu.addAction("Find Instrumental on YouTube… (Recommended)")
        reduce_action = menu.addAction("Quick Vocal Reduction")
        yt_action.triggered.connect(
            lambda: self.youtube_instrumental_requested.emit(self.song)
        )
        reduce_action.triggered.connect(
            lambda: self.reduce_vocals_requested.emit(self.song)
        )
        self.instrumental_button.setMenu(menu)

        edit_button.clicked.connect(
            lambda: self.edit_requested.emit(self.song)
        )

        play_button.clicked.connect(
            lambda: self.play_requested.emit(self.song)
        )

        delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self.song)
        )

        layout.addLayout(info_layout)
        layout.addStretch()
        layout.addWidget(edit_button)
        layout.addWidget(play_button)
        layout.addWidget(self.instrumental_button)
        layout.addWidget(delete_button)

    @staticmethod
    def _status_text(song):
        parts = []
        parts.append("Lyrics ready" if song.get("has_lyrics") else "No lyrics")
        if song.get("instrumental_audio"):
            parts.append("Instrumental ready")
        else:
            parts.append("Instrumental missing")
        return "  •  ".join(parts)


class LibraryPage(QWidget):

    edit_requested = Signal(object)
    play_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.song_manager = SongManager()
        self.songs = []
        self._worker = None

        self.setup_ui()
        self.refresh()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel("Karaoke Engine")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        buttons_row = QHBoxLayout()

        self.import_button = QPushButton("Import from Disk")
        self.import_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.import_button.clicked.connect(self.import_song)

        self.youtube_button = QPushButton("Import from YouTube")
        self.youtube_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.youtube_button.clicked.connect(self.import_youtube)

        buttons_row.addWidget(self.import_button)
        buttons_row.addWidget(self.youtube_button)
        buttons_row.addStretch()

        model_label = QLabel("Whisper model:")
        self.model_combo = QComboBox()
        self.model_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.model_combo.setToolTip(
            "Speech-to-text model for lyric generation. Larger models "
            "are more accurate but slower; first use downloads the "
            "model (~75MB–3GB)."
        )
        self.model_combo.addItems(MODEL_CHOICES)
        current = transcriber.current_model()
        if current not in MODEL_CHOICES:
            self.model_combo.addItem(current)
        self.model_combo.setCurrentText(current)
        self.model_combo.currentTextChanged.connect(transcriber.set_model)

        buttons_row.addWidget(model_label)
        buttons_row.addWidget(self.model_combo)

        layout.addLayout(buttons_row)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: gray;")
        layout.addWidget(self.status_label)

        self.song_layout = QVBoxLayout()
        layout.addLayout(self.song_layout)

        layout.addStretch()

    def refresh(self):
        """Reload the song list from disk."""
        self.songs = self.song_manager.load_all()

        while self.song_layout.count():
            item = self.song_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for song in self.songs:
            entry = SongEntry(song)

            entry.edit_requested.connect(self.edit_requested.emit)
            entry.play_requested.connect(self.play_requested.emit)
            entry.delete_requested.connect(self.delete_song)
            entry.youtube_instrumental_requested.connect(
                self.find_youtube_instrumental
            )
            entry.reduce_vocals_requested.connect(self.reduce_vocals)

            self.song_layout.addWidget(entry)

    def import_song(self):

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Import from Disk",
            "",
            "Audio Files (*.mp3 *.wav)"
        )

        if not filepath:
            return

        try:
            self.song_manager.import_song(filepath)
        except (ValueError, FileNotFoundError, OSError) as e:
            QMessageBox.warning(self, "Import Failed", str(e))
            return

        self.refresh()

    def import_youtube(self):

        url, ok = QInputDialog.getText(
            self,
            "Import from YouTube",
            "YouTube URL:",
        )

        if not ok or not url.strip():
            return

        self.status_label.setText("Downloading audio…")
        self._set_import_buttons_enabled(False)

        self._worker = YoutubeImportWorker(
            url.strip(), self.song_manager, self
        )
        self._worker.progress.connect(self.status_label.setText)
        self._worker.song_ready.connect(self.on_youtube_imported)
        self._worker.failed.connect(self.on_youtube_failed)
        self._worker.start()

    def on_youtube_imported(self, song):

        self._set_import_buttons_enabled(True)
        self.status_label.setText("")
        self.refresh()

    def on_youtube_failed(self, message):

        self._set_import_buttons_enabled(True)
        self.status_label.setText("")
        QMessageBox.warning(
            self,
            "YouTube Import Failed",
            f"Could not import audio:\n{message}",
        )

    def _set_import_buttons_enabled(self, enabled):
        self.import_button.setEnabled(enabled)
        self.youtube_button.setEnabled(enabled)

    # -- instrumental acquisition ------------------------------------

    def _confirm_replace_instrumental(self, song):
        if not song.get("instrumental_audio"):
            return True
        reply = QMessageBox.question(
            self,
            "Replace Instrumental",
            f"An instrumental already exists for '{song['name']}'.\n\n"
            "Replace it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def find_youtube_instrumental(self, song):

        if not self._confirm_replace_instrumental(song):
            return

        self.status_label.setText(
            f"Searching YouTube for '{song['name']} instrumental'…"
        )
        self._set_import_buttons_enabled(False)

        self._search_worker = YoutubeSearchWorker(
            f"{song['name']} instrumental karaoke", self
        )
        self._search_worker.results_ready.connect(
            lambda results: self._on_instrumental_results(song, results)
        )
        self._search_worker.failed.connect(self.on_instrumental_failed)
        self._search_worker.start()

    def _on_instrumental_results(self, song, results):

        self._set_import_buttons_enabled(True)
        self.status_label.setText("")

        if not results:
            QMessageBox.information(
                self,
                "No Results",
                "No YouTube results found. Try the Quick Vocal Reduction "
                "option instead.",
            )
            return

        dialog = InstrumentalPickerDialog(results, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        url = dialog.selected_url()
        if not url:
            return

        self.status_label.setText("Downloading instrumental…")
        self._set_import_buttons_enabled(False)

        self._inst_worker = InstrumentalDownloadWorker(
            url, song, self.song_manager, self
        )
        self._inst_worker.progress.connect(self.status_label.setText)
        self._inst_worker.song_ready.connect(self.on_instrumental_ready)
        self._inst_worker.failed.connect(self.on_instrumental_failed)
        self._inst_worker.start()

    def reduce_vocals(self, song):

        if not self._confirm_replace_instrumental(song):
            return

        self.status_label.setText(
            f"Reducing vocals for '{song['name']}'…"
        )
        self._set_import_buttons_enabled(False)

        self._vocal_worker = VocalRemovalWorker(
            song, self.song_manager, self
        )
        self._vocal_worker.song_ready.connect(self.on_instrumental_ready)
        self._vocal_worker.failed.connect(self.on_instrumental_failed)
        self._vocal_worker.start()

    def on_instrumental_ready(self, song):

        self._set_import_buttons_enabled(True)
        self.status_label.setText("")
        self.refresh()

    def on_instrumental_failed(self, message):

        self._set_import_buttons_enabled(True)
        self.status_label.setText("")
        QMessageBox.warning(
            self,
            "Instrumental Failed",
            f"Could not get instrumental:\n{message}",
        )

    def delete_song(self, song):

        reply = QMessageBox.question(
            self,
            "Remove Song",
            f"Remove '{song['name']}' and all its data?\n\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.song_manager.delete_song(song["id"])
        except OSError as e:
            QMessageBox.warning(self, "Remove Failed", str(e))
            return

        self.refresh()
