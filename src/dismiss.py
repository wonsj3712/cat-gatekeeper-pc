"""Dismiss Cat confirmation gate.

Two modes:
  * False (or "none"): one-click dismiss
  * True (or "confirm"): require Yes/No confirmation
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget


def request_dismiss(confirm: bool, parent: QWidget | None = None) -> bool:
    if not confirm:
        return True
    box = QMessageBox(parent)
    box.setWindowTitle("Dismiss Cat")
    box.setText("정말 휴식을 건너뛸까요?")
    box.setInformativeText("고양이가 슬퍼할 수 있습니다.")
    yes = box.addButton("건너뛰기", QMessageBox.AcceptRole)
    box.addButton("계속 휴식", QMessageBox.RejectRole)
    box.setDefaultButton(box.buttons()[-1])
    box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    box.exec()
    return box.clickedButton() is yes
