import sys
from PySide6.QtWidgets import QApplication
from gui.home import KaraokeApp

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = KaraokeApp()
    window.show()

    sys.exit(app.exec())
