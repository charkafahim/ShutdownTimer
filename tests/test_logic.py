"""Countdown, validation, command and flow tests. No GUI and no real shutdown."""

from __future__ import annotations

import subprocess

import pytest

from controller import Action, Controller, Phase
from duration import MAX_SECONDS, DurationError, Unit, describe, format_hms, parse_duration
from shutdown import CommandResult, WindowsShutdown
from timer import CountdownTimer, TimerEvent, TimerState


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeWindows:
    """Stands in for subprocess.run and records every command."""

    def __init__(self, code: int = 0, error: Exception | None = None) -> None:
        self.code, self.error = code, error
        self.calls: list[list[str]] = []

    def __call__(self, command, **_kwargs):
        self.calls.append(command[1:])
        if self.error:
            raise self.error
        return subprocess.CompletedProcess(command, self.code, "", "boom" if self.code else "")


def build(code: int = 0, error: Exception | None = None):
    clock, windows, awake, results = Clock(), FakeWindows(code, error), [], []
    controller = Controller(
        WindowsShutdown(runner=windows, platform="win32"),
        timer=CountdownTimer(clock),
        keep_awake=awake.append,
    )
    controller.on_result = lambda action, result: results.append((action, result))
    return controller, clock, windows, awake, results


# ----------------------------------------------------------------- validation
@pytest.mark.parametrize("text,unit,expected", [
    ("3600", Unit.SECONDS, 3600),
    ("1800", Unit.SECONDS, 1800),
    (" 30 ", Unit.MINUTES, 1800),
    ("2", Unit.HOURS, 7200),
    ("1.5", Unit.HOURS, 5400),
    (".5", Unit.MINUTES, 30),
    ("24", Unit.HOURS, MAX_SECONDS),
])
def test_valid_durations(text, unit, expected):
    assert parse_duration(text, unit) == expected


@pytest.mark.parametrize("text,unit", [
    ("", Unit.SECONDS), ("   ", Unit.SECONDS), ("0", Unit.SECONDS), ("0.0", Unit.HOURS),
    ("-5", Unit.MINUTES), ("+5", Unit.MINUTES), ("abc", Unit.MINUTES), ("1e9", Unit.SECONDS),
    ("nan", Unit.SECONDS), ("inf", Unit.HOURS), ("1,800", Unit.SECONDS), ("1,5", Unit.HOURS),
    ("1.5", Unit.SECONDS), ("0.0001", Unit.HOURS), ("24.01", Unit.HOURS),
    ("86401", Unit.SECONDS), ("9999999999999999", Unit.SECONDS), (".", Unit.MINUTES),
    ("١٢", Unit.MINUTES),
])
def test_invalid_durations(text, unit):
    with pytest.raises(DurationError):
        parse_duration(text, unit)


def test_formatting():
    assert format_hms(0) == "00:00:00"
    assert format_hms(3661) == "01:01:01"
    assert format_hms(MAX_SECONDS) == "24:00:00"
    assert describe(5400) == "1 hour 30 minutes"
    assert describe(1) == "1 second"


# ---------------------------------------------------------------------- timer
def test_countdown_follows_the_clock_not_the_tick_count():
    clock = Clock()
    timer = CountdownTimer(clock)
    timer.start(3600)
    clock.now += 1234.5  # no ticks at all in between
    assert timer.remaining() == pytest.approx(2365.5)
    assert timer.remaining_seconds() == 2366


def test_pause_resume_loses_nothing():
    clock = Clock()
    timer = CountdownTimer(clock)
    timer.start(600)
    for _ in range(50):
        clock.now += 1.37
        timer.pause()
        clock.now += 500  # time spent paused does not count
        assert timer.tick() is None
        timer.resume()
    assert timer.remaining() == pytest.approx(600 - 50 * 1.37)


def test_only_one_timer_at_a_time():
    timer = CountdownTimer(Clock())
    timer.start(10)
    with pytest.raises(RuntimeError):
        timer.start(10)


def test_warning_once_then_expiry():
    clock = Clock()
    timer = CountdownTimer(clock)
    timer.start(120)
    events = []
    for _ in range(700):
        clock.now += 0.2
        events.append(timer.tick())
    assert [e for e in events if e] == [TimerEvent.WARNING, TimerEvent.EXPIRED]
    assert timer.state is TimerState.IDLE


def test_warning_repeats_after_resume_in_last_minute():
    clock = Clock()
    timer = CountdownTimer(clock)
    timer.start(30)
    assert timer.tick() is TimerEvent.WARNING
    timer.pause()
    timer.resume()
    assert timer.tick() is TimerEvent.WARNING


def test_cannot_pause_a_timer_that_already_ran_out():
    clock = Clock()
    timer = CountdownTimer(clock)
    timer.start(5)
    clock.now += 6
    assert not timer.pause()
    assert timer.tick() is TimerEvent.EXPIRED


# ----------------------------------------------------------------- controller
def test_nothing_runs_until_the_countdown_reaches_zero():
    controller, clock, windows, awake, _ = build()
    controller.start(1800)
    assert awake == [True]
    clock.now += 1799.9
    controller.tick()
    assert windows.calls == []
    clock.now += 0.2
    assert controller.tick() is TimerEvent.EXPIRED
    assert windows.calls == [["/s", "/t", "0"]]
    assert controller.phase is Phase.SENT
    assert awake[-1] is False
    clock.now += 100
    controller.tick()
    assert len(windows.calls) == 1  # never sent twice


@pytest.mark.parametrize("paused", [False, True])
def test_cancel_prevents_shutdown(paused):
    controller, clock, windows, awake, _ = build()
    controller.start(60)
    if paused:
        controller.pause()
    assert controller.cancel()
    clock.now += 10_000
    assert controller.tick() is None
    assert windows.calls == []  # not even /a: nothing was scheduled
    assert controller.phase is Phase.IDLE
    assert awake[-1] is False


def test_second_start_is_refused():
    controller, *_ = build()
    assert controller.start(100)
    assert not controller.start(5)
    controller.pause()
    assert not controller.start(5)
    assert controller.timer.total == 100


def test_cancel_after_sending_aborts():
    controller, clock, windows, _, results = build()
    controller.start(1)
    clock.now += 2
    controller.tick()
    assert controller.cancel()
    assert windows.calls[-1] == ["/a"]
    assert controller.phase is Phase.IDLE
    assert results[-1][0] is Action.ABORT


@pytest.mark.parametrize("kwargs", [
    {"code": 5},
    {"code": 1190},
    {"error": OSError("missing")},
    {"error": subprocess.TimeoutExpired("shutdown", 15)},
    {"error": ValueError("unexpected")},
])
def test_command_failures_are_reported_and_recoverable(kwargs):
    controller, clock, _, awake, results = build(**kwargs)
    controller.start(1)
    clock.now += 2
    controller.tick()
    action, result = results[-1]
    assert action is Action.SHUTDOWN and not result.ok and result.message
    assert controller.phase is Phase.IDLE
    assert awake[-1] is False
    assert controller.start(10)


def test_failed_abort_keeps_cancel_available():
    controller, clock, windows, _, results = build()
    controller.start(1)
    clock.now += 2
    controller.tick()
    windows.code = 5
    controller.cancel()
    assert not results[-1][1].ok
    assert controller.phase is Phase.SENT
    windows.code = 0
    assert controller.cancel()
    assert controller.phase is Phase.IDLE


def test_overdue_after_sleep_does_not_shut_down():
    controller, clock, windows, awake, _ = build()
    controller.start(600)
    clock.now += 4 * 3600  # PC slept through the deadline
    assert controller.tick() is TimerEvent.MISSED
    assert windows.calls == []
    assert controller.phase is Phase.IDLE
    assert awake[-1] is False


def test_nothing_is_accepted_while_command_is_in_flight():
    pending = []
    clock = Clock()
    controller = Controller(
        WindowsShutdown(dry_run=True),
        timer=CountdownTimer(clock),
        runner=lambda job, done: pending.append((job, done)),
    )
    controller.start(1)
    clock.now += 2
    controller.tick()
    assert controller.phase is Phase.SENDING
    assert not controller.cancel() and not controller.pause() and not controller.start(5)
    job, done = pending.pop()
    done(job())
    assert controller.phase is Phase.SENT


# ------------------------------------------------------------------- commands
def test_abort_with_nothing_pending_is_not_an_error():
    assert WindowsShutdown(runner=FakeWindows(1116), platform="win32").abort().ok


def test_dry_run_and_non_windows_never_run_anything():
    windows = FakeWindows()
    assert WindowsShutdown(dry_run=True, runner=windows, platform="win32").shutdown_now().ok
    result = WindowsShutdown(runner=windows, platform="linux").shutdown_now()
    assert isinstance(result, CommandResult) and not result.ok
    assert windows.calls == []


def test_full_path_to_shutdown_exe(monkeypatch):
    monkeypatch.setenv("SystemRoot", r"D:\Win")
    assert WindowsShutdown.executable() == r"D:\Win\System32\shutdown.exe"
