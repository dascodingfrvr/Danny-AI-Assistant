"""Danny desktop application entry point."""

import sys

from PySide6.QtWidgets import QApplication

from app.ui.widgets.floating_duck import FloatingDuck


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("Danny")
    application.setQuitOnLastWindowClosed(False)
    duck = FloatingDuck()
    duck.show()

    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
