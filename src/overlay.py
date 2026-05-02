"""Multi-monitor cat overlay with bit-perfect alpha rendering.

Architecture:
  * One TransparentCatPane per monitor.
  * Each pane plays a pre-extracted PNG sequence (RGBA) for neko1, then
    loops neko2. PNGs are produced once on first launch by frames.py via
    the bundled ffmpeg, and cached under assets/_cache/.
  * Per-frame: load PNG -> QImage(ARGB32_Premultiplied) -> drawImage().
  * Slide-in animation moves draw_offset from off-pane-right to centered
    rest position; QPainter compositing preserves the source alpha so the
    rest of the screen stays untouched.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QPoint, QRect, QTimer,
    QAbstractAnimation, Property, Signal,
)
from PySide6.QtGui import (
    QCursor, QFont, QGuiApplication, QImage, QPainter, QPalette,
)
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QLabel, QWidget,
)

import frames as frame_cache

ASSETS = Path(__file__).resolve().parent.parent / "assets"
NEKO1_SRC = ASSETS / "neko1.webm"
NEKO2_SRC = ASSETS / "neko2.webm"

CAT_HEIGHT_RATIO = 1.0
SLIDE_IN_MS = 3000
FADE_IN_MS = 400
FADE_OUT_MS = 1000
NEKO_SOURCE_W = 1920
NEKO_SOURCE_H = 1080
FRAME_INTERVAL_MS = 33   # ~30 fps
EXTRACT_HEIGHT_DEFAULT = 720  # cache resolution; tall enough for most monitors


def _virtual_desktop_rect() -> QRect:
    rect = QRect()
    for screen in QGuiApplication.screens():
        rect = rect.united(screen.geometry()) if not rect.isEmpty() else QRect(screen.geometry())
    if rect.isEmpty():
        rect = QGuiApplication.primaryScreen().geometry()
    return rect


def _screen_under_cursor() -> QRect:
    pos = QCursor.pos()
    screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
    return screen.geometry()


def ensure_frame_cache() -> tuple[list[Path], list[Path]]:
    """Extract neko1 / neko2 PNG sequences if not already cached.

    Returns (neko1_frames, neko2_frames). Safe to call repeatedly.
    """
    neko1 = frame_cache.extract("neko1", NEKO1_SRC, EXTRACT_HEIGHT_DEFAULT)
    neko2 = frame_cache.extract("neko2", NEKO2_SRC, EXTRACT_HEIGHT_DEFAULT)
    return neko1, neko2


class TransparentCatPane(QWidget):
    """One cat for one monitor, painted from a PNG sequence with alpha."""

    def __init__(
        self,
        parent: QWidget,
        monitor_local_rect: QRect,
        neko1_frames: list[Path],
        neko2_frames: list[Path],
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAutoFillBackground(False)
        pal = self.palette()
        pal.setColor(QPalette.Window, Qt.transparent)
        self.setPalette(pal)

        self._monitor = QRect(monitor_local_rect)
        cat_h = int(monitor_local_rect.height() * CAT_HEIGHT_RATIO)
        cat_w = int(cat_h * (NEKO_SOURCE_W / NEKO_SOURCE_H))
        self._cat_w = cat_w
        self._cat_h = cat_h
        self.setGeometry(monitor_local_rect)

        self._frames1 = neko1_frames
        self._frames2 = neko2_frames
        self._stage = 1     # 1 = neko1, 2 = neko2 looping
        self._frame_idx = 0

        self._image: QImage | None = None

        rest_x = (monitor_local_rect.width() - cat_w) // 2
        rest_y = (monitor_local_rect.height() - cat_h) // 2
        self._rest_offset = QPoint(rest_x, rest_y)
        self._draw_offset = QPoint(monitor_local_rect.width(), rest_y)

        self._slide = QPropertyAnimation(self, b"draw_offset", self)
        self._slide.setDuration(SLIDE_IN_MS)
        self._slide.setEasingCurve(QEasingCurve.OutCubic)
        self._slide.setStartValue(self._draw_offset)
        self._slide.setEndValue(self._rest_offset)

        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(FRAME_INTERVAL_MS)
        self._frame_timer.timeout.connect(self._advance_frame)

    # ---------- public ----------
    def play(self) -> None:
        self._stage = 1
        self._frame_idx = 0
        self._load_current_frame()
        self._slide.start()
        self._frame_timer.start()

    def stop(self) -> None:
        self._frame_timer.stop()
        if self._slide.state() == QAbstractAnimation.Running:
            self._slide.stop()

    # ---------- Qt-style property for QPropertyAnimation ----------
    def _get_draw_offset(self) -> QPoint:
        return self._draw_offset

    def _set_draw_offset(self, p: QPoint) -> None:
        self._draw_offset = p
        self.update()

    draw_offset = Property(QPoint, _get_draw_offset, _set_draw_offset)

    # ---------- frame pipeline ----------
    def _advance_frame(self) -> None:
        frames = self._frames1 if self._stage == 1 else self._frames2
        self._frame_idx += 1
        if self._frame_idx >= len(frames):
            if self._stage == 1:
                self._stage = 2
                self._frame_idx = 0
            else:
                self._frame_idx = 0  # loop neko2
        self._load_current_frame()

    def _load_current_frame(self) -> None:
        frames = self._frames1 if self._stage == 1 else self._frames2
        if not frames:
            return
        path = frames[min(self._frame_idx, len(frames) - 1)]
        img = QImage(str(path))
        if img.isNull():
            return
        if img.format() != QImage.Format_ARGB32_Premultiplied:
            img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
        self._image = img
        self.update()

    # ---------- paint ----------
    def paintEvent(self, _event) -> None:
        if self._image is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        target = QRect(self._draw_offset.x(), self._draw_offset.y(),
                       self._cat_w, self._cat_h)
        p.drawImage(target, self._image, self._image.rect())
        p.end()


class CatOverlay(QWidget):
    """Frameless, always-on-top, multi-monitor overlay."""

    dismissed_request = Signal()

    def __init__(self, break_seconds: int) -> None:
        super().__init__()
        self._break_total = int(break_seconds)
        self._remaining = int(break_seconds)
        self._on_finished: Callable[[], None] | None = None

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)

        vrect = _virtual_desktop_rect()
        self._vrect = vrect
        self.setGeometry(vrect)

        # Make sure the PNG cache is ready (fast no-op if already extracted)
        neko1_frames, neko2_frames = ensure_frame_cache()

        self._panes: list[TransparentCatPane] = []
        for screen in QGuiApplication.screens():
            mrect = screen.geometry()
            local = QRect(
                mrect.x() - vrect.x(),
                mrect.y() - vrect.y(),
                mrect.width(),
                mrect.height(),
            )
            pane = TransparentCatPane(self, local, neko1_frames, neko2_frames)
            pane.show()
            self._panes.append(pane)

        # Countdown -- monitor under cursor, top-center
        self._countdown = QLabel(self)
        self._countdown.setAlignment(Qt.AlignCenter)
        font = QFont("Segoe UI", 96)
        font.setBold(True)
        self._countdown.setFont(font)
        self._countdown.setStyleSheet(
            "color: white;"
            "background: rgba(0, 0, 0, 0.6);"
            "border-radius: 20px;"
            "padding: 40px 60px;"
        )
        self._update_countdown_text()
        self._position_countdown()

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._fade_in = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_in.setDuration(FADE_IN_MS)
        self._fade_in.setStartValue(0.0)
        self._fade_in.setEndValue(1.0)

        self._fade_out = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_out.setDuration(FADE_OUT_MS)
        self._fade_out.setStartValue(1.0)
        self._fade_out.setEndValue(0.0)
        self._fade_out.finished.connect(self._on_fade_out_done)

        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._on_tick)

    # ---------- public ----------
    def show_cat(self, on_finished: Callable[[], None]) -> None:
        self._on_finished = on_finished
        self.show()
        self.raise_()
        self._fade_in.start()
        for pane in self._panes:
            pane.play()
        self._countdown_timer.start()

    def dismiss(self) -> None:
        self._begin_close()

    def remaining_seconds(self) -> int:
        return self._remaining

    # ---------- helpers ----------
    def _position_countdown(self) -> None:
        self._countdown.adjustSize()
        target = _screen_under_cursor()
        local_x = target.x() - self._vrect.x() + (target.width() - self._countdown.width()) // 2
        local_y = target.y() - self._vrect.y() + int(target.height() * 0.10)
        self._countdown.move(max(20, local_x), max(20, local_y))

    def _on_tick(self) -> None:
        self._remaining -= 1
        if self._remaining <= 0:
            self._countdown_timer.stop()
            self._begin_close()
            return
        self._update_countdown_text()
        self._position_countdown()

    def _update_countdown_text(self) -> None:
        m, s = divmod(max(0, self._remaining), 60)
        self._countdown.setText(f"{m}:{s:02d}")
        self._countdown.adjustSize()

    def _begin_close(self) -> None:
        self._countdown_timer.stop()
        for pane in self._panes:
            pane.stop()
        if self._fade_in.state() == QAbstractAnimation.Running:
            self._fade_in.stop()
        self._fade_out.start()

    def _on_fade_out_done(self) -> None:
        cb = self._on_finished
        self._on_finished = None
        self.hide()
        self.deleteLater()
        if cb is not None:
            cb()

    def keyPressEvent(self, event):  # noqa: N802
        event.accept()

    def mousePressEvent(self, event):  # noqa: N802
        event.accept()
