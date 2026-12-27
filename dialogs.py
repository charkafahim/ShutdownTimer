"""Confirmation, warning and error dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from system import use_dark_title_bar


def ask(parent: QWidget | None, title: str, text: str, accept: str, reject: str,
        destructive: bool = False) -> bool:
    """Two-button question. The safe (reject) button is the default."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(accept, QMessageBox.ButtonRole.AcceptRole)
    no = box.addButton(reject, QMessageBox.ButtonRole.RejectRole)
    yes.setObjectName("danger" if destructive else "primary")
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    use_dark_title_bar(int(box.winId()))
    box.exec()
    return box.clickedButton() is yes


def show_error(parent: QWidget | None, title: str, text: str) -> None:
    box = QMessageBox(QMessageBox.Icon.Warning, title, text, QMessageBox.StandardButton.Ok, parent)
    use_dark_title_bar(int(box.winId()))
    box.exec()


class WarningDialog(QDialog):
    """Non-modal, always-on-top notice for the final minute."""

    cancel_requested = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowTitle("Shutdown Timer")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        # Do not steal the keyboard from whatever the user is typing in.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMinimumWidth(340)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(8)
        title = QLabel("Your PC is about to shut down")
        title.setObjectName("title")
        title.setStyleSheet("font-size: 13pt;")
        self._message = QLabel()
        self._message.setObjectName("muted")
        self._message.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(self._message)

        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("Cancel shutdown")
        cancel.setObjectName("danger")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.cancel_requested)
        keep = QPushButton("Keep timer")
        keep.setDefault(True)
        keep.clicked.connect(self.hide)
        row.addWidget(cancel)
        row.addWidget(keep)
        layout.addSpacing(8)
        layout.addLayout(row)

    def set_seconds(self, seconds: int) -> None:
        unit = "second" if seconds == 1 else "seconds"
        self._message.setText(f"Shutting down in {seconds} {unit}. Save your work now.")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        use_dark_title_bar(int(self.winId()))
