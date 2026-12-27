"""System tray icon with Open and Exit."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from theme import BLUE, GREEN, app_icon


class Tray(QObject):
    open_requested = Signal()
    exit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self._icons = {False: app_icon(BLUE), True: app_icon(GREEN)}
        self._active = False
        self.icon = QSystemTrayIcon(self._icons[False], self)

        self._menu = QMenu()  # keep a reference; the tray does not own it
        for label, signal in (("Open", self.open_requested), ("Exit", self.exit_requested)):
            action = QAction(label, self._menu)
            action.triggered.connect(lambda _checked=False, s=signal: s.emit())
            self._menu.addAction(action)
        self.icon.setContextMenu(self._menu)
        self.icon.activated.connect(self._activated)
        self.icon.messageClicked.connect(self.open_requested)
        self.icon.setToolTip("Shutdown Timer")
        if self.available:
            self.icon.show()

    def update_status(self, tooltip: str, running: bool) -> None:
        if tooltip != self.icon.toolTip():
            self.icon.setToolTip(tooltip)
        if running != self._active:
            self._active = running
            self.icon.setIcon(self._icons[running])

    def notify(self, title: str, message: str, warning: bool = False) -> None:
        if not self.available:
            return
        kind = QSystemTrayIcon.MessageIcon.Warning if warning else QSystemTrayIcon.MessageIcon.Information
        self.icon.showMessage(title, message, kind, 8000)

    def hide(self) -> None:
        self.icon.hide()

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_requested.emit()
