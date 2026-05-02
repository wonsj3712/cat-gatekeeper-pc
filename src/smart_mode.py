"""Smart Mode: detect when the active window is a likely fullscreen video.

Strategy:
  1) Foreground window covers an entire monitor's working area.
  2) Foreground process is a known media-capable app
     (browsers running YouTube/Netflix, players, presentation tools).

If both hold, the caller defers showing the cat for a few minutes.
"""
from __future__ import annotations

import os
from typing import Iterable

import psutil
import win32gui
import win32process
import win32api
import win32con

# Process names that commonly host fullscreen video / presentations.
VIDEO_PROCESS_HINTS: tuple[str, ...] = (
    "vlc.exe",
    "mpc-hc.exe",
    "mpc-hc64.exe",
    "mpc-be.exe",
    "mpc-be64.exe",
    "wmplayer.exe",
    "potplayer.exe",
    "potplayermini.exe",
    "potplayermini64.exe",
    "mpv.exe",
    "kmplayer.exe",
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "whale.exe",
    "brave.exe",
    "opera.exe",
    "netflix.exe",
    "powerpnt.exe",
    "wpsoffice.exe",
    "zoom.exe",
    "teams.exe",
    "discord.exe",
)


def _foreground_process_name() -> str | None:
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid <= 0:
            return None
        proc = psutil.Process(pid)
        return os.path.basename(proc.exe()).lower()
    except (psutil.Error, OSError):
        return None


def _foreground_covers_monitor() -> bool:
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return False
    try:
        wl, wt, wr, wb = win32gui.GetWindowRect(hwnd)
    except Exception:
        return False

    monitor = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
    info = win32api.GetMonitorInfo(monitor)
    ml, mt, mr, mb = info["Monitor"]

    # Tolerate 4px around edges (DPI rounding, borderless apps).
    tol = 4
    return (
        wl <= ml + tol
        and wt <= mt + tol
        and wr >= mr - tol
        and wb >= mb - tol
    )


def is_fullscreen_video_likely(extra_hints: Iterable[str] = ()) -> bool:
    """Returns True when the foreground looks like fullscreen video/presentation."""
    proc = _foreground_process_name()
    if not proc:
        return False
    hints = set(VIDEO_PROCESS_HINTS) | {h.lower() for h in extra_hints}
    if proc not in hints:
        return False
    return _foreground_covers_monitor()
