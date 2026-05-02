"""State machine: IDLE -> WORKING -> RESTING -> IDLE.

Owns the single source of truth for current state, elapsed seconds,
and defer counters. Emits Qt signals so the tray and overlay can react.
"""
from __future__ import annotations

from enum import Enum
from PySide6.QtCore import QObject, QTimer, Signal


class Phase(str, Enum):
    IDLE = "idle"
    WORKING = "working"
    RESTING = "resting"
    DEFERRED = "deferred"  # smart-mode delay before showing the cat


class StateMachine(QObject):
    phase_changed = Signal(str)            # new phase value
    tick = Signal(int, int)                # elapsed_sec, total_sec
    work_finished = Signal()               # request: maybe show cat (smart mode hook)
    break_finished = Signal()              # break ended naturally

    def __init__(self, work_seconds: float, break_seconds: float) -> None:
        super().__init__()
        self._work_total = int(work_seconds)
        self._break_total = int(break_seconds)
        self._phase = Phase.IDLE
        self._elapsed = 0
        self._timer = QTimer()
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self.defer_count = 0

    # ---------- queries ----------
    @property
    def phase(self) -> Phase:
        return self._phase

    @property
    def elapsed(self) -> int:
        return self._elapsed

    @property
    def total(self) -> int:
        if self._phase == Phase.WORKING:
            return self._work_total
        if self._phase == Phase.RESTING:
            return self._break_total
        return 0

    # ---------- mutations ----------
    def update_durations(self, work_seconds: float, break_seconds: float) -> None:
        self._work_total = int(work_seconds)
        self._break_total = int(break_seconds)

    def start_work(self) -> None:
        if self._phase != Phase.IDLE:
            return
        self.defer_count = 0
        self._enter(Phase.WORKING)

    def stop_to_idle(self) -> None:
        self._enter(Phase.IDLE)

    def force_break_now(self) -> None:
        if self._phase == Phase.WORKING:
            self._enter(Phase.RESTING)

    def enter_deferred(self) -> None:
        """Smart mode delays cat by one defer interval; tracker stays paused."""
        self._enter(Phase.DEFERRED)

    def end_deferred_and_rest(self) -> None:
        self._enter(Phase.RESTING)

    def end_break(self) -> None:
        self._enter(Phase.IDLE)
        self.break_finished.emit()

    # ---------- internals ----------
    def _enter(self, phase: Phase) -> None:
        self._phase = phase
        self._elapsed = 0
        if phase in (Phase.WORKING, Phase.RESTING):
            self._timer.start()
        else:
            self._timer.stop()
        self.phase_changed.emit(phase.value)
        self.tick.emit(self._elapsed, self.total)

    def _on_tick(self) -> None:
        self._elapsed += 1
        self.tick.emit(self._elapsed, self.total)
        if self._phase == Phase.WORKING and self._elapsed >= self._work_total:
            self._timer.stop()
            self.work_finished.emit()
        elif self._phase == Phase.RESTING and self._elapsed >= self._break_total:
            self._timer.stop()
            self.end_break()
