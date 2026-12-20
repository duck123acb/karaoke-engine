from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class LyricsEditorPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)

        title = QLabel("Lyrics Editor")
        layout.addWidget(title)