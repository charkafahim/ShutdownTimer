"""Small Windows integrations via ctypes. Each is a no-op on other systems."""

from __future__ import annotations

import ctypes
import logging
import sys

log = logging.getLogger(__name__)

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


def keep_awake(enabled: bool) -> None:
    """Stop Windows from auto-sleeping while counting down.

    The display may still turn off. Must be called from the same thread each time.
    """
    if sys.platform != "win32":
        return
    flags = _ES_CONTINUOUS | (_ES_SYSTEM_REQUIRED if enabled else 0)
    if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags)):
        log.warning("SetThreadExecutionState failed")


def use_dark_title_bar(window_id: int) -> None:
    """Dark caption on Windows 10/11; matching caption colour on Windows 11."""
    if sys.platform != "win32":
        return
    try:
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        handle = ctypes.c_void_p(window_id)
        # 20 = immersive dark mode, 35 = caption colour (0x00BBGGRR)
        for attribute, value in ((20, 1), (35, 0x00201C1C)):
            data = ctypes.c_int(value)
            set_attribute(handle, attribute, ctypes.byref(data), ctypes.sizeof(data))
    except (OSError, AttributeError) as error:
        log.debug("Dark title bar unavailable: %s", error)


def allow_foreground_handover() -> None:
    """Let an already running instance bring its window to the front."""
    if sys.platform == "win32":
        ctypes.windll.user32.AllowSetForegroundWindow(-1)


def set_app_id() -> None:
    """Give notifications and the taskbar our own identity instead of Python's."""
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ShutdownTimer.App")
