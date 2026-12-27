"""Allow only one running copy, so there can only ever be one timer."""

from __future__ import annotations

import getpass

from PySide6.QtCore import QDir, QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from system import allow_foreground_handover


class SingleInstance(QObject):
    activated = Signal()

    def __init__(self, name: str = "ShutdownTimer") -> None:
        super().__init__()
        self._name = f"{name}-{getpass.getuser()}"
        self._lock = QLockFile(QDir.temp().filePath(f"{self._name}.lock"))
        self._lock.setStaleLockTime(0)  # stale only if the owning process is gone
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        """True if we are the first copy. Otherwise wake the first one."""
        if not self._lock.tryLock(100):
            allow_foreground_handover()
            socket = QLocalSocket()
            socket.connectToServer(self._name)
            socket.waitForConnected(500)
            socket.disconnectFromServer()
            return False
        QLocalServer.removeServer(self._name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_connection)
        self._server.listen(self._name)
        return True

    def _on_connection(self) -> None:
        connection = self._server.nextPendingConnection()
        if connection is not None:
            connection.disconnected.connect(connection.deleteLater)
        self.activated.emit()
