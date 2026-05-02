"""Config loader / writer with safe defaults and validation."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "active_preset": "standard",
    "smart_mode": True,
    "smart_mode_max_defer_count": 3,
    "smart_mode_defer_minutes": 5,
    "dismiss_confirm": True,         # ask Yes/No before dismissing the cat
    "emergency_hotkey": True,        # Ctrl+Alt+Shift+X kills overlay anywhere
    "presets": {
        "sprint":   {"work_minutes": 25,  "break_minutes": 5},
        "standard": {"work_minutes": 50,  "break_minutes": 10},
        "deep":     {"work_minutes": 100, "break_minutes": 10},
    },
}


def load() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        save(DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_CONFIG)
    return _merge_defaults(data)


def save(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _merge_defaults(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(DEFAULT_CONFIG)
    out["presets"] = dict(DEFAULT_CONFIG["presets"])
    if isinstance(data.get("presets"), dict):
        for k, v in data["presets"].items():
            if isinstance(v, dict) and "work_minutes" in v and "break_minutes" in v:
                out["presets"][k] = {
                    "work_minutes": float(v["work_minutes"]),
                    "break_minutes": float(v["break_minutes"]),
                }
    if data.get("active_preset") in out["presets"]:
        out["active_preset"] = data["active_preset"]
    for key in ("smart_mode", "dismiss_confirm", "emergency_hotkey"):
        if isinstance(data.get(key), bool):
            out[key] = data[key]
    for key in ("smart_mode_max_defer_count", "smart_mode_defer_minutes"):
        if isinstance(data.get(key), (int, float)) and data[key] >= 0:
            out[key] = data[key]
    return out


def current_preset(cfg: dict[str, Any]) -> tuple[float, float]:
    """Returns (work_seconds, break_seconds) for the active preset."""
    p = cfg["presets"][cfg["active_preset"]]
    return p["work_minutes"] * 60, p["break_minutes"] * 60


def set_preset(cfg: dict[str, Any], name: str) -> None:
    if name in cfg["presets"]:
        cfg["active_preset"] = name
        save(cfg)


def set_smart_mode(cfg: dict[str, Any], enabled: bool) -> None:
    cfg["smart_mode"] = bool(enabled)
    save(cfg)


def set_dismiss_confirm(cfg: dict[str, Any], enabled: bool) -> None:
    cfg["dismiss_confirm"] = bool(enabled)
    save(cfg)


def open_in_editor() -> None:
    os.startfile(str(CONFIG_PATH))  # noqa: S606
