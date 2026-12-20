from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class PlayerPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)

        title = QLabel("Karaoke Player")
        layout.addWidget(title)