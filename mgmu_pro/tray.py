"""
tray.py

Native Windows system tray integration using PySide6's QSystemTrayIcon,
plus the HKCU\\...\\Run registry helper for "Start With Windows" (no admin needed).
"""

from __future__ import annotations

import os
import sys
from typing import Callable, Optional

from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from utils import APP_ID, APP_TITLE, get_asset_path


class TrayIcon:
    """Wraps QSystemTrayIcon with monitoring controls and desktop notifications."""

    def __init__(
        self,
        parent: QWidget,
        on_open: Callable[[], None],
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        on_check_now: Callable[[], None],
        on_open_erp: Callable[[], None],
        on_settings: Callable[[], None],
        on_exit: Callable[[], None],
    ) -> None:
        self._parent = parent
        self._tray: Optional[QSystemTrayIcon] = None

        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        icon = self._load_icon()
        self._tray = QSystemTrayIcon(icon, parent)
        self._tray.setToolTip(APP_TITLE)

        menu = QMenu(parent)

        open_act = QAction("Open Dashboard", parent)
        open_act.triggered.connect(on_open)
        menu.addAction(open_act)

        menu.addSeparator()

        self._start_act = QAction("Start Monitoring", parent)
        self._start_act.triggered.connect(on_start)
        menu.addAction(self._start_act)

        self._stop_act = QAction("Stop Monitoring", parent)
        self._stop_act.triggered.connect(on_stop)
        self._stop_act.setEnabled(False)
        menu.addAction(self._stop_act)

        self._check_now_act = QAction("Check Now", parent)
        self._check_now_act.triggered.connect(on_check_now)
        self._check_now_act.setEnabled(False)
        menu.addAction(self._check_now_act)

        menu.addSeparator()

        erp_act = QAction("Open ERP Portal", parent)
        erp_act.triggered.connect(on_open_erp)
        menu.addAction(erp_act)

        settings_act = QAction("Settings", parent)
        settings_act.triggered.connect(on_settings)
        menu.addAction(settings_act)

        menu.addSeparator()

        exit_act = QAction("Exit", parent)
        exit_act.triggered.connect(on_exit)
        menu.addAction(exit_act)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: on_open()
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick
            else None
        )
        self._tray.show()

    @staticmethod
    def _load_icon() -> QIcon:
        path = get_asset_path("icon.ico")
        if os.path.exists(path):
            return QIcon(path)
        pix = QPixmap(64, 64)
        pix.fill()
        return QIcon(pix)

    def is_available(self) -> bool:
        return self._tray is not None and self._tray.isVisible()

    def set_monitoring_state(self, running: bool) -> None:
        if self._tray is None:
            return
        self._start_act.setEnabled(not running)
        self._stop_act.setEnabled(running)
        self._check_now_act.setEnabled(running)
        state_text = "Monitoring Active" if running else "Idle"
        self._tray.setToolTip(f"{APP_TITLE} — {state_text}")

    def notify(self, title: str, message: str) -> None:
        if self._tray is not None:
            self._tray.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Information,
                10000,
            )

    def stop(self) -> None:
        if self._tray is not None:
            self._tray.hide()


# ------------------------------------------------------------------
# "Start With Windows" registry helper (current user, no admin needed)
# ------------------------------------------------------------------

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_start_with_windows(enabled: bool, exe_path: str | None = None) -> None:
    """
    Adds/removes a value under HKCU\\...\\Run so the app launches at login.
    """
    if sys.platform != "win32":
        return

    import winreg

    target = exe_path or sys.executable
    if not getattr(sys, "frozen", False):
        app_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
        cmd = f'"{target}" "{app_py}" --minimized'
    else:
        cmd = f'"{target}" --minimized'

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_ID)
                except FileNotFoundError:
                    pass
    except OSError:
        pass
