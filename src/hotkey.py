"""Global emergency hotkey: Ctrl+Alt+Shift+X.

Uses Win32 RegisterHotKey on a dedicated thread so the user can always
escape an overlay even if Qt's main loop is somehow blocked.
"""
from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, QTimer

import win32con

# Win32 hotkey IDs are arbitrary process-unique integers.
HOTKEY_ID = 0x4341_5447  # "CATG"

# Modifier mask: MOD_CONTROL | MOD_ALT | MOD_SHIFT  (no MOD_NOREPEAT, since older Win)
MODIFIERS = win32con.MOD_CONTROL | win32con.MOD_ALT | win32con.MOD_SHIFT
VK_X = 0x58


class EmergencyHotkey(QObject):
    """Listens for Ctrl+Alt+Shift+X system-wide; bounces back to the Qt thread."""

    def __init__(self, qt_app, on_pressed: Callable[[], None]) -> None:
        super().__init__()
        self._qt_app = qt_app
        self._on_pressed = on_pressed
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="cat-gk-hotkey", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        # The PostThreadMessage / WM_QUIT happens on the worker thread itself
        # via PeekMessage timeout; we just let the daemon thread die.
        self._thread = None

    # ---------- internals ----------
    def _run(self) -> None:
        # Local imports keep these heavy modules off the main thread until needed.
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32

        ok = user32.RegisterHotKey(None, HOTKEY_ID, MODIFIERS, VK_X)
        if not ok:
            return

        try:
            msg = wintypes.MSG()
            while not self._stop_event.is_set():
                # PeekMessage with a small timeout so we can observe stop_event
                ret = user32.PeekMessageW(
                    ctypes.byref(msg), None, 0, 0,
                    1,  # PM_REMOVE
                )
                if ret == 0:
                    self._stop_event.wait(0.05)
                    continue
                if msg.message == win32con.WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    self._dispatch_to_qt()
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)

    def _dispatch_to_qt(self) -> None:
        # Trampoline back to the Qt main thread so handlers can touch widgets.
        QTimer.singleShot(0, self._on_pressed)
