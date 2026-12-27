"""Main window. Presentation only; behaviour lives in controller.py."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPropertyAnimation,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import theme
from controller import Action, Controller, Done, Job, Phase
from dialogs import WarningDialog, ask, show_error
from duration import DurationError, Unit, describe, format_hms, parse_duration
from shutdown import CommandResult
from system import use_dark_title_bar
from timer import TimerEvent
from tray import Tray

PRESETS = (("15 min", 15, Unit.MINUTES), ("30 min", 30, Unit.MINUTES),
           ("1 hour", 1, Unit.HOURS), ("2 hours", 2, Unit.HOURS))


class BackgroundRunner(QObject):
    """Runs a command off the GUI thread and delivers the result back on it."""

    _finished = Signal(object, object)

    def __init__(self) -> None:
        super().__init__()
        # Queued, so the callback always runs on the GUI thread.
        self._finished.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def __call__(self, job: Job, done: Done) -> None:
        threading.Thread(target=lambda: self._finished.emit(done, job()), daemon=True).start()

    def _deliver(self, done: Done, result: CommandResult) -> None:
        done(result)


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.controller = controller
        controller.on_result = self._command_finished
        self._exiting = False
        self._asking = False
        self._tray_hint_shown = False
        self._shown_phase: Phase | None = None

        self.setWindowTitle("Shutdown Timer")
        self.setWindowIcon(theme.app_icon())
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
        self._build()

        self.tray = Tray(self)
        self.tray.open_requested.connect(self.restore)
        self.tray.exit_requested.connect(self.request_exit)
        self.warning = WarningDialog()
        self.warning.cancel_requested.connect(self.cancel_timer)

        self._ticker = QTimer(self)
        self._ticker.setInterval(200)
        self._ticker.timeout.connect(self.on_tick)
        self._ticker.start()
        self.refresh()
        # Size only after every label has its text, or rows get clipped.
        self.ensurePolished()
        self.centralWidget().layout().activate()
        self.setFixedSize(self.sizeHint())

    # ---------------------------------------------------------------- layout
    def _build(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(20, 16, 20, 20)
        page.setSpacing(12)

        header = QVBoxLayout()
        header.setSpacing(0)
        title = QLabel("Shutdown Timer")
        title.setObjectName("title")
        subtitle_text = "Schedule your Windows shutdown."
        if self.controller.shutdown.dry_run:
            subtitle_text += "  (Test mode)"
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName("muted")
        header.addWidget(title)
        header.addWidget(subtitle)
        page.addLayout(header)

        input_card, layout = self._card()
        layout.addWidget(self._section("DURATION"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = QLineEdit("30")
        self.input.setAccessibleName("Duration")
        self.input.setMaxLength(12)
        self.input.textChanged.connect(self._input_changed)
        self.input.returnPressed.connect(self.start_timer)
        row.addWidget(self.input, 1)
        self.units = QButtonGroup(self)
        self.unit_buttons: dict[Unit, QPushButton] = {}
        for index, unit in enumerate(Unit):
            button = QPushButton(unit.label)
            button.setCheckable(True)
            button.clicked.connect(self._input_changed)
            self.units.addButton(button, index)
            self.unit_buttons[unit] = button
            row.addWidget(button)
        self.unit_buttons[Unit.MINUTES].setChecked(True)
        layout.addLayout(row)

        presets = QHBoxLayout()
        presets.setSpacing(6)
        self.preset_buttons: list[QPushButton] = []
        for label, value, unit in PRESETS:
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, v=value, u=unit: self.apply_preset(v, u))
            self.preset_buttons.append(button)
            presets.addWidget(button)
        layout.addLayout(presets)

        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setMinimumHeight(16)
        layout.addWidget(self.error)
        page.addWidget(input_card)

        display_card, layout = self._card()
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown = QLabel("00:00:00")
        self.countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown.setObjectName("countdown")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.detail = QLabel()
        self.detail.setObjectName("muted")
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (self.status, self.countdown, self.progress, self.detail):
            layout.addWidget(widget)
        page.addWidget(display_card)

        self._fade_effect = QGraphicsOpacityEffect(self.status)
        self._fade_effect.setOpacity(1.0)
        self.status.setGraphicsEffect(self._fade_effect)
        self._fade = QPropertyAnimation(self._fade_effect, b"opacity", self)
        self._fade.setDuration(220)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.start_button = QPushButton("Start Timer")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self.start_timer)
        self.pause_button = QPushButton("Pause")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.cancel_button = QPushButton("Cancel Timer")
        self.cancel_button.setObjectName("danger")
        self.cancel_button.clicked.connect(self.cancel_timer)
        for button in (self.start_button, self.pause_button, self.cancel_button):
            buttons.addWidget(button, 1)
        page.addLayout(buttons)

        root.setMinimumWidth(420)

    @staticmethod
    def _card() -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        return card, layout

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("section")
        return label

    # ---------------------------------------------------------------- input
    def selected_unit(self) -> Unit:
        return list(Unit)[self.units.checkedId()]

    def apply_preset(self, value: int, unit: Unit) -> None:
        self.unit_buttons[unit].setChecked(True)
        self.input.setText(str(value))
        self._input_changed()

    def _set_error(self, message: str) -> None:
        self.error.setText(message)
        self.input.setProperty("invalid", bool(message))
        self.input.style().unpolish(self.input)
        self.input.style().polish(self.input)

    def _input_changed(self, *_args) -> None:
        try:
            parse_duration(self.input.text(), self.selected_unit())
        except DurationError as error:
            self._set_error(str(error))
        else:
            self._set_error("")
        self.refresh()

    # ---------------------------------------------------------------- actions
    def start_timer(self) -> None:
        if self.controller.phase is not Phase.IDLE or self._asking:
            return
        try:
            seconds = parse_duration(self.input.text(), self.selected_unit())
        except DurationError as error:
            self._set_error(str(error))
            self.input.setFocus()
            return
        when = datetime.now() + timedelta(seconds=seconds)
        if self._confirm(
            "Start timer",
            f"Shut down this PC in {describe(seconds)}, at about {when:%H:%M}?\n\n"
            "Save your work before then.",
            "Start Timer",
            "Not now",
        ):
            self.controller.start(seconds)
            self.refresh()

    def toggle_pause(self) -> None:
        if self.controller.phase is Phase.PAUSED:
            self.controller.resume()
        elif self.controller.pause():
            self.warning.hide()
        self.refresh()

    def cancel_timer(self) -> None:
        if self.controller.cancel():
            self.warning.hide()
        self.refresh()

    def _confirm(self, title: str, text: str, accept: str, reject: str,
                 destructive: bool = False) -> bool:
        self._asking = True
        try:
            return ask(self, title, text, accept, reject, destructive)
        finally:
            self._asking = False

    # ---------------------------------------------------------------- updates
    def on_tick(self) -> None:
        event = self.controller.tick()
        if event is TimerEvent.WARNING:
            left = self.controller.timer.remaining_seconds()
            self.warning.set_seconds(left)
            self.warning.show()
            self.warning.raise_()
            self.tray.notify("Shutting down soon", f"Your PC shuts down in {left} seconds.", True)
            QApplication.alert(self.warning)
        elif event is TimerEvent.EXPIRED:
            self.warning.hide()
        elif event is TimerEvent.MISSED:
            self.warning.hide()
            # Deferred: a dialog opened inside this slot would stall the ticker.
            QTimer.singleShot(0, self._report_missed)
        if self.warning.isVisible():
            self.warning.set_seconds(self.controller.timer.remaining_seconds())
        self.refresh()

    def _report_missed(self) -> None:
        self.restore()
        show_error(self, "Shutdown skipped",
                   "The timer ran out while the PC was asleep or unresponsive, "
                   "so it was not shut down.")

    def refresh(self) -> None:
        if not hasattr(self, "tray"):
            return  # still constructing
        controller = self.controller
        phase = controller.phase
        idle = phase is Phase.IDLE

        if idle:
            try:
                seconds = parse_duration(self.input.text(), self.selected_unit())
            except DurationError:
                seconds = 0
            fraction = 0.0
        else:
            seconds = controller.timer.remaining_seconds()
            total = controller.timer.total
            fraction = controller.timer.remaining() / total if total else 0.0
        self.countdown.setText(format_hms(seconds))
        self.progress.setValue(round(fraction * 1000))

        text, colour, detail = {
            Phase.IDLE: ("Inactive", theme.MUTED, "No shutdown scheduled"),
            Phase.RUNNING: ("Running", theme.GREEN, "Time until shutdown"),
            Phase.PAUSED: ("Paused", theme.AMBER, "Countdown is on hold"),
            Phase.SENDING: ("Shutting down", theme.GREEN, "Contacting Windows…"),
            Phase.SENT: ("Shutting down", theme.GREEN, "Windows is shutting down"),
        }[phase]
        self.detail.setText(detail)
        if phase is not self._shown_phase:
            self._shown_phase = phase
            self.status.setText(f"●  {text}")
            self.status.setStyleSheet(f"color: {colour}; font-weight: 600;")
            self.countdown.setStyleSheet(f"color: {theme.MUTED if idle else theme.TEXT};")
            self._fade.start()

        for widget in (self.input, *self.unit_buttons.values(), *self.preset_buttons):
            widget.setEnabled(idle)
        self.start_button.setEnabled(idle)
        self.pause_button.setEnabled(phase in (Phase.RUNNING, Phase.PAUSED))
        self.pause_button.setText("Resume" if phase is Phase.PAUSED else "Pause")
        self.cancel_button.setEnabled(phase in (Phase.RUNNING, Phase.PAUSED, Phase.SENT))

        tooltip = "Shutdown Timer" if idle else f"Shutdown Timer – {text} {format_hms(seconds)}"
        self.tray.update_status(tooltip, phase is Phase.RUNNING)

    def _command_finished(self, action: Action, result: CommandResult) -> None:
        self.refresh()
        if result.ok:
            if action is Action.SHUTDOWN and self.controller.shutdown.dry_run:
                self.restore()
                show_error(self, "Test mode", "The countdown finished. The PC would shut down now.")
                self.controller.cancel()
                self.refresh()
            return
        self.restore()
        title = "Shutdown failed" if action is Action.SHUTDOWN else "Could not cancel shutdown"
        show_error(self, title, result.message)

    # ---------------------------------------------------------------- window
    def restore(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def request_exit(self) -> None:
        if self._asking or self._exiting:
            return
        if self.controller.is_active:
            self.restore()
            if not self._confirm(
                "Exit Shutdown Timer?",
                "A timer is active. If you exit, it is cancelled and this PC will not shut down.",
                "Cancel timer and exit",
                "Keep timer",
                destructive=True,
            ):
                return
            expired_meanwhile = not self.controller.is_active
            self.controller.cancel()  # also aborts if already sent to Windows
            if expired_meanwhile:
                return  # stay open so the abort can finish and report
        self._exiting = True
        self._ticker.stop()
        self.warning.hide()
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Never block a Windows logoff or shutdown.
        if self._exiting or QApplication.instance().isSavingSession():
            event.accept()
            return
        event.ignore()
        if self.controller.is_active and self.tray.available:
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.notify("Still counting down",
                                 "Shutdown Timer is in the tray. Right-click it to exit.")
        else:
            QTimer.singleShot(0, self.request_exit)  # quit outside the close event

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        tray = getattr(self, "tray", None)
        if (event.type() == QEvent.Type.WindowStateChange and self.isMinimized()
                and tray is not None and tray.available):
            QTimer.singleShot(0, self.hide)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        use_dark_title_bar(int(self.winId()))
