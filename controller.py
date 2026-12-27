"""Application behaviour: connects the countdown to the Windows commands.

No GUI dependencies, so every flow can be tested headlessly.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from enum import Enum, auto

from shutdown import CommandResult, WindowsShutdown
from timer import CountdownTimer, TimerEvent, TimerState

log = logging.getLogger(__name__)

Job = Callable[[], CommandResult]
Done = Callable[[CommandResult], None]
Runner = Callable[[Job, Done], None]


class Phase(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    SENDING = auto()  # shutdown.exe is being executed
    SENT = auto()  # Windows accepted the shutdown request


class Action(Enum):
    SHUTDOWN = auto()
    ABORT = auto()


def run_inline(job: Job, done: Done) -> None:
    done(job())


class Controller:
    def __init__(
        self,
        shutdown: WindowsShutdown,
        timer: CountdownTimer | None = None,
        runner: Runner = run_inline,
        keep_awake: Callable[[bool], None] = lambda _enabled: None,
    ) -> None:
        self.shutdown = shutdown
        self.timer = timer or CountdownTimer()
        self._runner = runner
        self._keep_awake = keep_awake
        self._command_phase: Phase | None = None
        self._aborting = False
        self.on_result: Callable[[Action, CommandResult], None] = lambda _a, _r: None

    @property
    def phase(self) -> Phase:
        if self._command_phase:
            return self._command_phase
        return {
            TimerState.IDLE: Phase.IDLE,
            TimerState.RUNNING: Phase.RUNNING,
            TimerState.PAUSED: Phase.PAUSED,
        }[self.timer.state]

    @property
    def is_active(self) -> bool:
        """True while quitting would silently drop a pending shutdown."""
        return self.phase in (Phase.RUNNING, Phase.PAUSED)

    def start(self, seconds: int) -> bool:
        if self.phase is not Phase.IDLE:
            return False
        self.timer.start(seconds)
        self._keep_awake(True)
        return True

    def pause(self) -> bool:
        if self.phase is Phase.RUNNING and self.timer.pause():
            self._keep_awake(False)
            return True
        return False

    def resume(self) -> bool:
        if self.phase is Phase.PAUSED and self.timer.resume():
            self._keep_awake(True)
            return True
        return False

    def cancel(self) -> bool:
        """Cancel the countdown, or abort a shutdown this app already sent."""
        if self.phase in (Phase.RUNNING, Phase.PAUSED):
            # Nothing has been handed to Windows yet, so stopping the countdown
            # is enough. Running "shutdown /a" here could abort somebody else's.
            self.timer.cancel()
            self._keep_awake(False)
            return True
        if self.phase is Phase.SENT and not self._aborting:
            self._aborting = True
            self._execute(self.shutdown.abort, self._abort_done)
            return True
        return False

    def tick(self) -> TimerEvent | None:
        event = self.timer.tick()
        if event is TimerEvent.EXPIRED:
            self._command_phase = Phase.SENDING
            self._execute(self.shutdown.shutdown_now, self._shutdown_done)
        elif event is TimerEvent.MISSED:
            self._keep_awake(False)
        return event

    def _execute(self, job: Job, done: Done) -> None:
        def safe_job() -> CommandResult:
            try:
                return job()
            except Exception as error:  # never leave the app stuck in SENDING
                log.exception("Shutdown command crashed")
                return CommandResult(False, f"Unexpected error: {error}")

        self._runner(safe_job, done)

    def _shutdown_done(self, result: CommandResult) -> None:
        self._command_phase = Phase.SENT if result.ok else None
        self._keep_awake(False)
        self.on_result(Action.SHUTDOWN, result)

    def _abort_done(self, result: CommandResult) -> None:
        self._aborting = False
        if result.ok:
            self._command_phase = None
        self.on_result(Action.ABORT, result)
