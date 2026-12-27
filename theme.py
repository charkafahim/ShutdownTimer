"""Colours, stylesheet and the runtime-drawn application icon."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

BACKGROUND = "#1c1c20"
CARD = "#27272c"
BORDER = "#36363d"
TEXT = "#f3f3f5"
MUTED = "#a0a0ab"
BLUE = "#2f7fe0"
GREEN = "#4cc27a"
AMBER = "#e5ad4b"
RED = "#e5636b"

STYLESHEET = f"""
QWidget {{
    color: {TEXT};
    font-family: "Segoe UI Variable Text", "Segoe UI";
    font-size: 10pt;
}}
QMainWindow, QDialog, QMessageBox {{ background: {BACKGROUND}; }}
QLabel {{ background: transparent; }}
#title {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 18pt; font-weight: 600; }}
#muted {{ color: {MUTED}; }}
#countdown {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 56px; font-weight: 300; }}
#section {{ color: {MUTED}; font-size: 9pt; font-weight: 600; }}
#error {{ color: {RED}; font-size: 9pt; }}
#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}

QLineEdit {{
    background: {BACKGROUND}; border: 1px solid {BORDER}; border-bottom: 2px solid #5a5a63;
    border-radius: 6px; padding: 6px 10px; font-size: 13pt;
    selection-background-color: {BLUE};
}}
QLineEdit:focus {{ border-bottom: 2px solid {BLUE}; }}
QLineEdit[invalid="true"] {{ border-bottom: 2px solid {RED}; }}
QLineEdit:disabled {{ color: {MUTED}; }}

QPushButton {{
    background: #323238; border: 1px solid #404048; border-radius: 6px;
    padding: 7px 10px; min-height: 18px;
}}
QPushButton:hover {{ background: #3b3b42; }}
QPushButton:pressed {{ background: #2d2d32; }}
QPushButton:focus {{ border: 1px solid #8ab8f0; }}
QPushButton:disabled {{ color: #6b6b74; background: #29292e; border-color: #34343a; }}
QPushButton:checked {{ background: #24405f; border-color: {BLUE}; }}
QPushButton:checked:disabled {{ color: {MUTED}; border-color: #3a5575; }}

QPushButton#primary {{ background: {BLUE}; border-color: #4a92ea; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: #3d8ce9; }}
QPushButton#primary:pressed {{ background: #2870c8; }}
QPushButton#primary:disabled {{ background: #29384c; border-color: #2e3f55; color: #76849a; }}

QPushButton#danger {{ color: {RED}; border-color: #6a3a40; }}
QPushButton#danger:hover {{ background: #4a2a2f; }}
QPushButton#danger:disabled {{ color: #6b6b74; border-color: #34343a; }}

QProgressBar {{ background: #3a3a41; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {GREEN}; border-radius: 2px; }}

QMenu {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; border-radius: 4px; }}
QMenu::item:selected {{ background: #3b3b42; }}
"""


def app_icon(colour: str = BLUE) -> QIcon:
    """A power symbol on a rounded tile, drawn at several sizes."""
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
        pen = QPen(QColor("white"), max(1.6, size * 0.09))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        arc = QRectF(size * 0.24, size * 0.26, size * 0.52, size * 0.52)
        painter.drawArc(arc, 125 * 16, 290 * 16)  # open at the top
        painter.drawLine(int(size / 2), int(size * 0.19), int(size / 2), int(size * 0.48))
        painter.end()
        icon.addPixmap(pixmap)
    return icon
