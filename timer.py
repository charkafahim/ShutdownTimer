"""Deadline-based countdown using a monotonic clock. No GUI dependencies."""

from __future__ import annotations

import time
from collections.abc import Callable
from enum import Enum, auto

from duration import whole_seconds

WARNING_SECONDS = 60
# If the deadline is noticed later than this (the PC was asleep, or the process
# was frozen), do NOT shut down: the user is probably back at the computer.
MAX_LATE_SECONDS = 60


class TimerState(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()


class TimerEvent(Enum):
    WARNING = auto()
    EXPIRED = auto()
    MISSED = auto()


class CountdownTimer:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._state = TimerState.IDLE
        self._total = 0
        self._deadline = 0.0
        self._paused_remaining = 0.0
        self._warned = False

    @property
    def state(self) -> TimerState:
        return self._state

    @property
    def total(self) -> int:
        return self._total

    def remaining(self) -> float:
        if self._state is TimerState.RUNNING:
            return max(0.0, self._deadline - self._clock())
        if self._state is TimerState.PAUSED:
            return self._paused_remaining
        return 0.0

    def remaining_seconds(self) -> int:
        return whole_seconds(self.remaining())

    def start(self, seconds: int) -> None:
        if self._state is not TimerState.IDLE:
            raise RuntimeError("A timer is already active.")
        if seconds <= 0:
            raise ValueError("Duration must be positive.")
        self._total = seconds
        self._deadline = self._clock() + seconds
        self._warned = False
        self._state = TimerState.RUNNING

    def pause(self) -> bool:
        # A timer that has already run out cannot be paused; tick() handles it.
        if self._state is not TimerState.RUNNING or self.remaining() <= 0:
            return False
        self._paused_remaining = self.remaining()
        self._state = TimerState.PAUSED
        return True

    def resume(self) -> bool:
        if self._state is not TimerState.PAUSED:
            return False
        self._deadline = self._clock() + self._paused_remaining
        self._warned = False  # warn again if we resume inside the last minute
        self._state = TimerState.RUNNING
        return True

    def cancel(self) -> bool:
        if self._state is TimerState.IDLE:
            return False
        self._state = TimerState.IDLE
        return True

    def tick(self) -> TimerEvent | None:
        """Advance the state machine. Call a few times per second."""
        if self._state is not TimerState.RUNNING:
            return None
        left = self._deadline - self._clock()
        if left <= 0:
            self._state = TimerState.IDLE
            return TimerEvent.MISSED if -left > MAX_LATE_SECONDS else TimerEvent.EXPIRED
        if not self._warned and left <= WARNING_SECONDS:
            self._warned = True
            return TimerEvent.WARNING
        return None
