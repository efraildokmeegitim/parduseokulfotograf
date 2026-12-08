"""eOkul-Foto uygulama giriş noktası."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ui import MainWindow, get_stylesheet


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("eOkul-Foto")
    app.setStyle("Fusion")

    icon_path = Path(__file__).resolve().parent / "assets" / "icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    app.setStyleSheet(get_stylesheet(dark=window._dark_mode))

    cli_paths = [Path(arg) for arg in sys.argv[1:] if Path(arg).exists()]
    if cli_paths:
        window.add_paths(cli_paths)

    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
