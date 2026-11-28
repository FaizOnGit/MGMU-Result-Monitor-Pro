"""
test_alert.py

Standalone test harness for the PySide6 NewResultDialog + AlarmController
using fake data, without Chrome/Selenium/ERP.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget

from alerts import AlarmController, NewResultDialog
from theme import get_stylesheet


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(get_stylesheet("Dark"))

    alarm = AlarmController()
    win = QWidget()
    win.setWindowTitle("Alert Test Harness")
    win.resize(360, 140)
    lay = QVBoxLayout(win)

    def trigger() -> None:
        alarm.start(enabled=True)
        dlg = NewResultDialog(win, ["ET SUMMER (REG) 2026 - TEST"], alarm)
        dlg.exec()

    btn = QPushButton("Trigger Test Result Alert")
    btn.setObjectName("PrimaryButton")
    btn.clicked.connect(trigger)
    lay.addWidget(btn)

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
