"""Wrapper around the native Windows shutdown.exe command."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass

log = logging.getLogger(__name__)

NO_SHUTDOWN_IN_PROGRESS = 1116
_KNOWN_ERRORS = {
    5: "Access denied. Your account may not be allowed to shut down this PC.",
    1115: "Windows is already shutting down.",
    1190: "Another shutdown is already scheduled.",
    1314: "Your account does not have the right to shut down this PC.",
}
_COMMAND_TIMEOUT = 15


@dataclass(frozen=True)
class CommandResult:
    ok: bool
    message: str = ""


class WindowsShutdown:
    def __init__(
        self,
        dry_run: bool = False,
        runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
        platform: str = sys.platform,
    ) -> None:
        self.dry_run = dry_run
        self._runner = runner
        self._platform = platform

    @staticmethod
    def executable() -> str:
        # Full path, so a stray shutdown.exe next to the app is never picked up.
        root = os.environ.get("SystemRoot", r"C:\Windows")
        return root + r"\System32\shutdown.exe"

    def shutdown_now(self) -> CommandResult:
        return self._run(["/s", "/t", "0"])

    def abort(self) -> CommandResult:
        return self._run(["/a"], harmless={NO_SHUTDOWN_IN_PROGRESS})

    def _run(self, args: list[str], harmless: frozenset[int] | set[int] = frozenset()) -> CommandResult:
        command = [self.executable(), *args]
        if self.dry_run:
            log.info("Test mode, not running: %s", command)
            return CommandResult(True, "Test mode: no command was run.")
        if self._platform != "win32":
            return CommandResult(False, "Shutdown is only supported on Windows.")

        log.info("Running: %s", command)
        try:
            done = self._runner(
                command,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=_COMMAND_TIMEOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            log.error("shutdown.exe timed out")
            return CommandResult(False, "The Windows shutdown command did not respond.")
        except OSError as error:
            log.error("Could not run shutdown.exe: %s", error)
            return CommandResult(False, f"Could not run shutdown.exe: {error}")

        if done.returncode == 0 or done.returncode in harmless:
            return CommandResult(True)
        detail = _KNOWN_ERRORS.get(done.returncode) or (done.stderr or done.stdout or "").strip()
        log.error("shutdown.exe failed (%s): %s", done.returncode, detail)
        return CommandResult(False, f"{detail or 'Windows refused the command.'} (code {done.returncode})")
