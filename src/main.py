"""Cat Gatekeeper PC — entry point.

Wires together the state machine, tray menu, smart-mode detection,
the dismiss security gates, and the fullscreen cat overlay.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import startup  # noqa: E402
from state import Phase, StateMachine  # noqa: E402
from tray import TrayController  # noqa: E402
from overlay import CatOverlay  # noqa: E402
from dismiss import request_dismiss  # noqa: E402
from smart_mode import is_fullscreen_video_likely  # noqa: E402
from hotkey import EmergencyHotkey  # noqa: E402

ASSETS = ROOT.parent / "assets"


class App:
    def __init__(self) -> None:
        self.qt = QApplication(sys.argv)
        self.qt.setQuitOnLastWindowClosed(False)
        self.qt.setWindowIcon(QIcon(str(ASSETS / "nekoicon128.png")))

        self.cfg = config.load()
        work_s, break_s = config.current_preset(self.cfg)

        self.state = StateMachine(work_s, break_s)
        self.tray = TrayController(self.cfg)
        self.overlay: CatOverlay | None = None
        self.defer_timer = QTimer()
        self.defer_timer.setSingleShot(True)
        self.defer_timer.timeout.connect(self._defer_finished)

        self.hotkey: EmergencyHotkey | None = None
        if self.cfg.get("emergency_hotkey", True):
            self.hotkey = EmergencyHotkey(self.qt, on_pressed=self._emergency_dismiss)
            self.hotkey.start()

        self._wire()
        self._refresh_tooltip()

    # ---------- wiring ----------
    def _wire(self) -> None:
        self.tray.start_requested.connect(self._on_start)
        self.tray.stop_requested.connect(self._on_stop)
        self.tray.force_break_requested.connect(self._on_force_break)
        self.tray.dismiss_requested.connect(self._on_dismiss)
        self.tray.preset_changed.connect(self._on_preset_changed)
        self.tray.smart_mode_toggled.connect(self._on_smart_mode_toggled)
        self.tray.dismiss_confirm_toggled.connect(self._on_dismiss_confirm_toggled)
        self.tray.startup_toggled.connect(self._on_startup_toggled)
        self.tray.open_config_requested.connect(lambda: config.open_in_editor())
        self.tray.quit_requested.connect(self.qt.quit)

        self.state.phase_changed.connect(self._on_phase_changed)
        self.state.tick.connect(self._on_tick)
        self.state.work_finished.connect(self._on_work_finished)
        self.state.break_finished.connect(self._on_break_finished)

    # ---------- tray events ----------
    def _on_start(self) -> None:
        work_s, break_s = config.current_preset(self.cfg)
        self.state.update_durations(work_s, break_s)
        self.state.start_work()

    def _on_stop(self) -> None:
        self.defer_timer.stop()
        if self.overlay is not None:
            self.overlay.dismiss()
            self.overlay = None
        self.state.stop_to_idle()

    def _on_force_break(self) -> None:
        # From WORKING or DEFERRED: jump straight to RESTING.
        if self.state.phase == Phase.DEFERRED:
            self.defer_timer.stop()
        if self.state.phase in (Phase.WORKING, Phase.DEFERRED):
            self._show_cat()

    def _on_dismiss(self) -> None:
        if self.overlay is None:
            return
        if not request_dismiss(self.cfg.get("dismiss_confirm", True)):
            return
        self.overlay.dismiss()  # triggers _on_break_finished via overlay completion

    def _on_preset_changed(self, name: str) -> None:
        config.set_preset(self.cfg, name)
        if self.state.phase == Phase.IDLE:
            work_s, break_s = config.current_preset(self.cfg)
            self.state.update_durations(work_s, break_s)
        self.tray.set_phase(self.state.phase.value)
        self._refresh_tooltip()

    def _on_smart_mode_toggled(self, enabled: bool) -> None:
        config.set_smart_mode(self.cfg, enabled)

    def _on_dismiss_confirm_toggled(self, enabled: bool) -> None:
        config.set_dismiss_confirm(self.cfg, enabled)

    def _on_startup_toggled(self, enabled: bool) -> None:
        try:
            startup.set_enabled(enabled)
        except (OSError, RuntimeError) as exc:
            self.tray.show_message("Cat Gatekeeper", f"자동 실행 설정 실패: {exc}")
            self.tray.set_phase(self.state.phase.value)
            return
        status = "켜졌습니다" if enabled else "꺼졌습니다"
        self.tray.show_message("Cat Gatekeeper", f"Windows 자동 실행이 {status}.")

    # ---------- state events ----------
    def _on_phase_changed(self, phase: str) -> None:
        self.tray.set_phase(phase)
        self._refresh_tooltip()

    def _on_tick(self, _elapsed: int, _total: int) -> None:
        self._refresh_tooltip()

    def _on_work_finished(self) -> None:
        if self._should_defer():
            self.state.enter_deferred()
            defer_min = float(self.cfg.get("smart_mode_defer_minutes", 5))
            self.tray.show_message(
                "Cat Gatekeeper",
                f"풀스크린 영상이 감지되어 {_fmt(defer_min)} 후 다시 시도합니다.",
            )
            self.defer_timer.start(int(defer_min * 60 * 1000))
        else:
            self._show_cat()

    def _on_break_finished(self) -> None:
        self.overlay = None
        self.tray.show_message("Cat Gatekeeper", "휴식 종료. 다시 Start 를 눌러주세요.")

    # ---------- defer / cat ----------
    def _should_defer(self) -> bool:
        if not self.cfg.get("smart_mode", True):
            return False
        if self.state.defer_count >= int(self.cfg.get("smart_mode_max_defer_count", 3)):
            return False
        return is_fullscreen_video_likely()

    def _defer_finished(self) -> None:
        self.state.defer_count += 1
        if self._should_defer():
            self.state.enter_deferred()
            defer_min = float(self.cfg.get("smart_mode_defer_minutes", 5))
            self.defer_timer.start(int(defer_min * 60 * 1000))
        else:
            self._show_cat()

    def _show_cat(self) -> None:
        _, break_s = config.current_preset(self.cfg)
        if self.state.phase == Phase.WORKING:
            self.state.force_break_now()
        elif self.state.phase == Phase.DEFERRED:
            self.state.end_deferred_and_rest()
        # If already RESTING, no transition needed.
        self.overlay = CatOverlay(int(break_s))
        self.overlay.show_cat(on_finished=self._cat_overlay_done)

    def _emergency_dismiss(self) -> None:
        """Hotkey path -- ignores dismiss_security so the user is never trapped."""
        self.defer_timer.stop()
        if self.overlay is not None:
            self.overlay.dismiss()
        else:
            # No overlay but maybe stuck somewhere else: drop to IDLE.
            self.state.stop_to_idle()

    def _cat_overlay_done(self) -> None:
        # Triggered by either natural countdown end or Dismiss Cat.
        if self.state.phase == Phase.RESTING:
            self.state.end_break()
        self.overlay = None

    # ---------- tooltip ----------
    def _refresh_tooltip(self) -> None:
        phase = self.state.phase
        if phase == Phase.IDLE:
            preset = self.cfg["presets"][self.cfg["active_preset"]]
            self.tray.set_tooltip(
                f"Cat Gatekeeper — 대기 중 ({_fmt(preset['work_minutes'])} 작업)"
            )
        elif phase == Phase.WORKING:
            self.tray.set_tooltip(
                f"작업 중: {_clock(self.state.elapsed)} / {_clock(self.state.total)}"
            )
        elif phase == Phase.RESTING:
            self.tray.set_tooltip(
                f"휴식 중: {_clock(self.state.elapsed)} / {_clock(self.state.total)}"
            )
        elif phase == Phase.DEFERRED:
            self.tray.set_tooltip("휴식 대기 중 (영상 감지)")

    def run(self) -> int:
        return self.qt.exec()


def _clock(seconds: int) -> str:
    m, s = divmod(max(0, int(seconds)), 60)
    return f"{m}:{s:02d}"


def _fmt(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value)}분"
    return f"{value:g}분"


if __name__ == "__main__":
    sys.exit(App().run())
