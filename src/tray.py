"""System tray with state-aware menu and live tooltip.

We use Qt's QSystemTrayIcon (instead of pystray) so the entire app stays
on a single Qt event loop -- no extra threads, no cross-thread quirks
when toggling overlays or dialogs.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ICON_PATH = ASSETS / "nekoicon128.png"


class TrayController(QObject):
    """Owns the tray icon + menu; routes user actions back via signals."""

    start_requested = Signal()
    stop_requested = Signal()
    force_break_requested = Signal()
    dismiss_requested = Signal()
    preset_changed = Signal(str)
    smart_mode_toggled = Signal(bool)
    dismiss_confirm_toggled = Signal(bool)
    startup_toggled = Signal(bool)
    open_config_requested = Signal()
    quit_requested = Signal()

    def __init__(self, cfg: dict) -> None:
        super().__init__()
        self._cfg = cfg
        self._icon = QSystemTrayIcon(QIcon(str(ICON_PATH)))
        self._icon.setToolTip("Cat Gatekeeper — 대기 중")
        self._menu = QMenu()
        self._icon.setContextMenu(self._menu)
        self._icon.activated.connect(self._on_activated)
        self._phase = "idle"
        self._build_menu()
        self._icon.show()

    # ---------- public ----------
    def set_phase(self, phase: str) -> None:
        self._phase = phase
        self._build_menu()

    def set_tooltip(self, text: str) -> None:
        self._icon.setToolTip(text)

    def show_message(self, title: str, text: str) -> None:
        self._icon.showMessage(title, text, QSystemTrayIcon.Information, 2500)

    # ---------- internals ----------
    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._menu.exec(self._icon.geometry().center())

    def _build_menu(self) -> None:
        self._menu.clear()

        if self._phase == "idle":
            self._build_idle_menu()
        elif self._phase == "working":
            self._build_working_menu()
        elif self._phase == "resting":
            self._build_resting_menu()
        elif self._phase == "deferred":
            self._build_deferred_menu()

        self._menu.addSeparator()
        quit_action = QAction("종료", self._menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(quit_action)

    def _build_idle_menu(self) -> None:
        preset = self._cfg["presets"][self._cfg["active_preset"]]
        header = QAction(f"상태: 대기 중", self._menu)
        header.setEnabled(False)
        self._menu.addAction(header)
        self._menu.addSeparator()

        start = QAction(
            f"▶ Start ({_fmt_minutes(preset['work_minutes'])} 작업)",
            self._menu,
        )
        start.triggered.connect(self.start_requested.emit)
        self._menu.addAction(start)
        self._menu.addSeparator()

        self._add_preset_submenu()
        self._add_smart_mode_action()
        self._add_dismiss_confirm_action()
        self._add_startup_action()
        self._menu.addSeparator()

        cfg_action = QAction("설정 파일 열기", self._menu)
        cfg_action.triggered.connect(self.open_config_requested.emit)
        self._menu.addAction(cfg_action)

    def _build_working_menu(self) -> None:
        header = QAction("작업 중", self._menu)
        header.setEnabled(False)
        self._menu.addAction(header)
        self._menu.addSeparator()

        stop = QAction("⏹ Stop (작업 취소)", self._menu)
        stop.triggered.connect(self.stop_requested.emit)
        self._menu.addAction(stop)

        force = QAction("▶ 즉시 휴식 시작", self._menu)
        force.triggered.connect(self.force_break_requested.emit)
        self._menu.addAction(force)

    def _build_resting_menu(self) -> None:
        header = QAction("휴식 중", self._menu)
        header.setEnabled(False)
        self._menu.addAction(header)
        self._menu.addSeparator()

        dismiss = QAction("✕ Dismiss Cat (강제 종료)", self._menu)
        dismiss.triggered.connect(self.dismiss_requested.emit)
        self._menu.addAction(dismiss)

    def _build_deferred_menu(self) -> None:
        header = QAction("휴식 대기 중 (영상 감지)", self._menu)
        header.setEnabled(False)
        self._menu.addAction(header)
        self._menu.addSeparator()

        force = QAction("✕ 그래도 휴식 시작", self._menu)
        force.triggered.connect(self.force_break_requested.emit)
        self._menu.addAction(force)

    def _add_preset_submenu(self) -> None:
        sub = self._menu.addMenu("프리셋")
        group = QActionGroup(sub)
        group.setExclusive(True)
        for name, preset in self._cfg["presets"].items():
            label = (
                f"{_preset_display_name(name)} "
                f"({_fmt_minutes(preset['work_minutes'])}/"
                f"{_fmt_minutes(preset['break_minutes'])})"
            )
            act = QAction(label, sub, checkable=True)
            act.setChecked(name == self._cfg["active_preset"])
            act.triggered.connect(lambda _checked=False, n=name: self.preset_changed.emit(n))
            group.addAction(act)
            sub.addAction(act)

    def _add_smart_mode_action(self) -> None:
        act = QAction("Smart Mode (풀스크린 영상 감지)", self._menu, checkable=True)
        act.setChecked(bool(self._cfg.get("smart_mode", True)))
        act.toggled.connect(self.smart_mode_toggled.emit)
        self._menu.addAction(act)

    def _add_dismiss_confirm_action(self) -> None:
        act = QAction("Dismiss 시 확인 받기", self._menu, checkable=True)
        act.setChecked(bool(self._cfg.get("dismiss_confirm", True)))
        act.toggled.connect(self.dismiss_confirm_toggled.emit)
        self._menu.addAction(act)

    def _add_startup_action(self) -> None:
        from startup import is_enabled

        act = QAction("Windows 시작 시 자동 실행", self._menu, checkable=True)
        act.setChecked(is_enabled())
        act.toggled.connect(self.startup_toggled.emit)
        self._menu.addAction(act)


def _fmt_minutes(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value)}분"
    return f"{value:g}분"


def _preset_display_name(name: str) -> str:
    return {"sprint": "Sprint", "standard": "Standard", "deep": "Deep"}.get(
        name, name.capitalize()
    )
