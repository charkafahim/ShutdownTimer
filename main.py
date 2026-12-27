"""Shutdown Timer entry point.

    python main.py             normal use
    python main.py --dry-run   test mode: never shuts the PC down
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

import theme
from controller import Controller
from dialogs import show_error
from instance import SingleInstance
from shutdown import WindowsShutdown
from system import keep_awake, set_app_id
from ui import BackgroundRunner, MainWindow

log = logging.getLogger("shutdown_timer")


def setup_logging() -> Path:
    folder = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "ShutdownTimer"
    path = folder / "app.log"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(
            path, maxBytes=256_000, backupCount=1, encoding="utf-8")
    except OSError:
        handler = logging.NullHandler()  # logging must never stop the app
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return path


def install_error_handlers(log_path: Path) -> None:
    showing = False

    def handle(kind, value, trace) -> None:
        nonlocal showing
        log.critical("Unhandled error", exc_info=(kind, value, trace))
        on_gui_thread = threading.current_thread() is threading.main_thread()
        if showing or not on_gui_thread or QApplication.instance() is None:
            return
        showing = True  # an error in the 200 ms tick must not stack dialogs
        message = f"Something went wrong:\n{value}\n\nDetails: {log_path}"

        def report() -> None:
            nonlocal showing
            try:
                show_error(None, "Shutdown Timer", message)
            finally:
                showing = False

        # Deferred, so the failing timer slot returns and the countdown goes on.
        QTimer.singleShot(0, report)

    sys.excepthook = handle
    threading.excepthook = lambda args: handle(args.exc_type, args.exc_value, args.exc_traceback)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    log_path = setup_logging()
    set_app_id()

    app = QApplication(argv)
    app.setApplicationName("Shutdown Timer")
    app.setStyle("Fusion")
    app.setStyleSheet(theme.STYLESHEET)
    app.setQuitOnLastWindowClosed(False)
    install_error_handlers(log_path)

    instance = SingleInstance()
    if not instance.acquire():
        return 0

    runner = BackgroundRunner()
    controller = Controller(WindowsShutdown(dry_run="--dry-run" in argv),
                            runner=runner, keep_awake=keep_awake)
    window = MainWindow(controller)
    instance.activated.connect(window.restore)
    app.aboutToQuit.connect(lambda: keep_awake(False))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
