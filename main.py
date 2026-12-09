import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from ui.moex_integration import install

def main():
    app = QApplication(sys.argv)
    install(MainWindow)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
