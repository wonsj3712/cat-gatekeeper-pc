"""Manage the per-user Windows startup shortcut."""
from __future__ import annotations

import os
from pathlib import Path

from pywintypes import com_error
from win32com.client import Dispatch

ROOT = Path(__file__).resolve().parent.parent
LINK_NAME = "Cat Gatekeeper.lnk"


def shortcut_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise RuntimeError("APPDATA is not available")
    return (
        Path(appdata)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
        / LINK_NAME
    )


def is_enabled() -> bool:
    try:
        return shortcut_path().is_file()
    except RuntimeError:
        return False


def set_enabled(enabled: bool) -> None:
    link = shortcut_path()
    if not enabled:
        link.unlink(missing_ok=True)
        return

    pythonw = ROOT / ".venv" / "Scripts" / "pythonw.exe"
    main_script = ROOT / "src" / "main.py"
    icon = ROOT / "assets" / "nekoicon.ico"
    if not pythonw.is_file():
        raise FileNotFoundError("Python environment not found. Run setup.bat first.")

    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        shortcut = Dispatch("WScript.Shell").CreateShortCut(str(link))
        shortcut.Targetpath = str(pythonw)
        shortcut.Arguments = f'-X utf8 "{main_script}"'
        shortcut.WorkingDirectory = str(ROOT)
        if icon.is_file():
            shortcut.IconLocation = str(icon)
        shortcut.Description = "Cat Gatekeeper - Pomodoro guard with cute orange cat"
        shortcut.save()
    except com_error as exc:
        raise RuntimeError("Windows could not update the Startup shortcut") from exc
