"""Window smoke tests. Skipped when PySide6 is not installed. Never shuts down."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

import theme  # noqa: E402
import ui  # noqa: E402
from controller import Controller, Phase  # noqa: E402
from shutdown import WindowsShutdown  # noqa: E402
from timer import CountdownTimer  # noqa: E402


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    instance.setStyle("Fusion")
    instance.setStyleSheet(theme.STYLESHEET)
    instance.setQuitOnLastWindowClosed(False)
    return instance


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)
    monkeypatch.setattr(ui, "show_error", lambda *a, **k: None)
    clock = Clock()
    controller = Controller(WindowsShutdown(dry_run=True), timer=CountdownTimer(clock))
    widget = ui.MainWindow(controller)
    widget.clock = clock
    widget.show()
    app.processEvents()
    yield widget
    widget._ticker.stop()
    widget.warning.hide()
    widget.tray.hide()
    widget.hide()
    widget.deleteLater()


def test_presets_and_preview(window):
    window.preset_buttons[2].click()
    assert window.input.text() == "1"
    assert window.countdown.text() == "01:00:00"


def test_invalid_input_cannot_start(window):
    window.input.setText("-5")
    window.start_button.click()
    assert window.controller.phase is Phase.IDLE
    assert window.error.text()


def test_start_pause_resume_cancel(window):
    window.start_button.click()
    assert window.controller.phase is Phase.RUNNING
    assert not window.start_button.isEnabled()
    window.pause_button.click()
    assert window.pause_button.text() == "Resume"
    window.pause_button.click()
    window.cancel_button.click()
    assert window.controller.phase is Phase.IDLE
    assert window.start_button.isEnabled()


def test_declining_confirmation_does_not_start(window, monkeypatch):
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)
    window.start_button.click()
    assert window.controller.phase is Phase.IDLE


def test_warning_appears_in_last_minute(window):
    window.start_button.click()
    window.clock.now += 30 * 60 - 45
    window.on_tick()
    assert window.warning.isVisible()
    window.warning.cancel_requested.emit()
    assert window.controller.phase is Phase.IDLE
    assert not window.warning.isVisible()


def test_close_hides_to_tray_only_while_active(window):
    window.tray.available = True
    window.start_button.click()
    window.close()
    assert not window.isVisible()
    assert window.controller.phase is Phase.RUNNING
    window.restore()
    assert window.isVisible()


def test_startup_wiring(app):
    """main() must build and run without crashing (quits immediately)."""
    from PySide6.QtCore import QTimer

    import main

    QTimer.singleShot(300, lambda: app.exit(0))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(main, "QApplication", lambda _argv: app)
        patch.setattr(main.sys, "excepthook", main.sys.excepthook)
        patch.setattr(main.threading, "excepthook", main.threading.excepthook)
        assert main.main(["main.py", "--dry-run"]) == 0


def test_nothing_is_clipped(window):
    for widget in (window.status, window.countdown, window.detail, window.start_button):
        assert widget.height() >= widget.sizeHint().height()
