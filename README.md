# Cat Gatekeeper PC

A Windows desktop port of [zokuzoku/cat-gatekeeper](https://github.com/zokuzoku/cat-gatekeeper) — that very same orange tabby that fights doomscrolling, but stepped out of the browser to guard your **whole PC**.

> **Heads up — this is a personal port for my own use.**
> The code in this repo is MIT-licensed and was rewritten in Python from scratch.
> The cat videos and icons are **not** included; `setup.ps1` downloads them at install time from the upstream project's repository, where they remain `All Rights Reserved` to the original author. **Do not redistribute the assets.**

---

## What it does

A Pomodoro-style timer that stays out of your way until it doesn't:

1. You click **▶ Start** in the tray.
2. The tray icon counts your work session (e.g. 50 minutes).
3. When time's up, a fullscreen orange tabby slides onto every monitor you have, blocking the screen for the configured break (e.g. 10 minutes).
4. The cat fades out, the timer resets to idle, and you click Start again whenever you're ready.

Three built-in presets, swappable from the tray:

| Preset    | Work | Break |
| --------- | ---- | ----- |
| Sprint    | 25m  | 5m    |
| Standard  | 50m  | 10m   |
| Deep      | 100m | 10m   |

All durations are editable in `config.json`.

## How it differs from the original Chrome extension

| Original (browser extension) | This (desktop) |
| --- | --- |
| Tracks time per website (`x.com`, `youtube.com`, …) | Single global Pomodoro timer for the whole PC |
| Auto-starts when you open a tracked site | **Manual Start** from the tray (you decide when you need it) |
| Cat covers the browser tab | Cat covers **every monitor** — true alpha-channel video so the rest of the screen behind the cat outline stays visible |
| Settings via popup UI | Tray menu + `config.json` |
| — | `Ctrl + Alt + Shift + X` global emergency dismiss |
| — | Smart Mode: skips the cat if a fullscreen video / presentation is detected (configurable defer count) |

## Install

Requirements: **Windows 10/11**, **Python 3.10+** on PATH, internet connection (only during initial setup).

```powershell
git clone https://github.com/wonsj3712/cat-gatekeeper-pc.git
cd cat-gatekeeper-pc
.\setup.bat
```

`setup.bat` does three things:

1. Creates a `.venv` and installs dependencies (`PySide6`, `pywin32`, `psutil`, `imageio-ffmpeg`).
2. Downloads `neko1.webm`, `neko2.webm`, and `nekoicon128.png` directly from the upstream `zokuzoku/cat-gatekeeper` repository into `assets/`.
3. Generates a multi-size `nekoicon.ico` for shortcuts (Pillow is used briefly and uninstalled).

Then run the app:

```powershell
.\run.bat
```

A cat icon appears in the system tray; right-click for the menu.

### Optional: Start Menu and auto-start at login

```powershell
.\tools\install_shortcuts.bat
```

This creates two shortcuts that point to the venv's `pythonw.exe`:

* `Start Menu\Programs\Cat Gatekeeper.lnk` — type "cat" in Start to launch
* `Start Menu\Programs\Startup\Cat Gatekeeper.lnk` — runs at every login

To toggle just the auto-start without removing the Start Menu entry:

```powershell
.\tools\disable_autostart.bat
.\tools\enable_autostart.bat
```

You can also enable or disable auto-start at any time from the tray menu using
**Windows 시작 시 자동 실행**. The checkbox reflects the actual Windows Startup
shortcut state.

To remove everything: `.\tools\uninstall_shortcuts.bat`.

## Tray menu

* **Idle**: Start, change preset (Sprint/Standard/Deep), toggle Smart Mode, toggle Dismiss confirmation, toggle **Start with Windows**, open `config.json`, Quit
* **Working**: Stop, jump straight to break
* **Resting**: Dismiss Cat (asks for confirmation by default)
* **Deferred** (Smart Mode delay active): force the break anyway

Hover the tray icon for a live `mm:ss / mm:ss` countdown.

## Configuration

Edit `config.json` (auto-generated from `config.example.json` on first launch) or change settings live from the tray menu:

```json
{
  "active_preset": "standard",
  "smart_mode": true,
  "smart_mode_max_defer_count": 3,
  "smart_mode_defer_minutes": 5,
  "dismiss_confirm": true,
  "emergency_hotkey": true,
  "presets": {
    "sprint":   {"work_minutes": 25,  "break_minutes": 5},
    "standard": {"work_minutes": 50,  "break_minutes": 10},
    "deep":     {"work_minutes": 100, "break_minutes": 10}
  }
}
```

`work_minutes` and `break_minutes` accept fractional values (e.g. `0.2` for a 12-second work timer when you're testing).

## Architecture (~1,200 lines, single process, single Qt event loop)

```
src/
├── main.py        # entry point, wires every other module together
├── overlay.py     # multi-monitor fullscreen overlay (PNG sequence + alpha)
├── frames.py      # one-time webm -> PNG sequence extraction via ffmpeg
├── state.py       # IDLE / WORKING / RESTING / DEFERRED state machine
├── tray.py        # QSystemTrayIcon menu, dynamic per state
├── smart_mode.py  # foreground fullscreen-video detection (Win32 API)
├── dismiss.py     # confirmation dialog before Dismiss Cat
├── hotkey.py      # global Ctrl+Alt+Shift+X via Win32 RegisterHotKey
└── config.py      # JSON load / save / validation
```

### Why a PNG sequence instead of playing the webm directly?

VP9-with-alpha works in browsers because Chromium's video pipeline composites the alpha channel correctly. Qt 6.11's FFmpeg media backend, by contrast, drops the alpha plane and renders an opaque rectangle behind the cat — every Qt video widget I tried (`QVideoWidget`, `QGraphicsVideoItem`, `QVideoSink` with custom `paintEvent`) produced a black box around the cat outline.

The fix is to step out of Qt's video pipeline entirely:

1. On first run, `frames.py` shells out to bundled `ffmpeg.exe` (via `imageio-ffmpeg`) to decode each webm into a PNG sequence with a real alpha channel (`-pix_fmt rgba`). Output is cached under `assets/_cache/`.
2. At playback, a `QTimer` advances a frame index at ~30 fps; each tick loads the PNG via `QImage`, converts to `Format_ARGB32_Premultiplied`, and `QPainter.drawImage` composites it on a `WA_TranslucentBackground` widget.

Result: pixel-perfect alpha, identical look to the original browser extension, no codec drama on Windows.

## Credits & license

* **Original idea, Chrome extension, all visual assets**: [zokuzoku/cat-gatekeeper](https://github.com/zokuzoku/cat-gatekeeper) by **Nagomi Kitajima** (MIT for code, *All Rights Reserved* for assets — see upstream `ASSETS_LICENSE.md`).
* **This desktop port (code only)**: MIT — see [LICENSE](LICENSE).
* The original cat videos and icons are downloaded from upstream by `setup.ps1` and are not bundled in this repository. If you fork or share this port, do **not** commit those files.

If you're the upstream author and would prefer this port not exist, or want changes to attribution, please open an issue and I'll respond promptly.
