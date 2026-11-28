"""
alerts.py

Handles everything that happens when a new result is detected:
- Continuous controllable alarm sound (repeats indefinitely until Stop Alarm
  or Snooze is clicked; never stops automatically after a few seconds)
- Windows desktop notification (QSystemTrayIcon + plyer fallback)
- Taskbar icon flash (Windows FlashWindowEx)
- Styled PySide6 NewResultDialog with Open ERP, Stop Alarm, Snooze, and Dismiss
"""

from __future__ import annotations

import threading
import webbrowser
from typing import Callable, List, Optional

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from utils import APP_TITLE, ERP_LOGIN_URL

try:
    from plyer import notification as plyer_notification
except ImportError:  # pragma: no cover
    plyer_notification = None

try:
    import winsound
except ImportError:  # pragma: no cover
    winsound = None

try:
    import ctypes
except ImportError:  # pragma: no cover
    ctypes = None


class AlarmController:
    """
    Plays a continuous alarm beep sequence in an independent background thread.
    It repeats indefinitely until stop() or snooze() is explicitly called.
    """

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._snooze_timer: Optional[QTimer] = None
        self._is_playing = False
        self._is_snoozed = False

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    @property
    def is_snoozed(self) -> bool:
        return self._is_snoozed

    @property
    def is_active(self) -> bool:
        """True if currently ringing OR waiting on a snooze timer."""
        return self._is_playing or self._is_snoozed

    def start(self, enabled: bool = True) -> None:
        """Start continuous alarm sound until manually stopped."""
        self.stop()
        if not enabled:
            return

        self._stop_event.clear()
        self._is_playing = True
        self._is_snoozed = False

        def _beep_loop() -> None:
            try:
                while not self._stop_event.is_set():
                    if winsound is not None:
                        try:
                            winsound.Beep(2500, 650)
                        except RuntimeError:
                            # Audio device busy or unavailable; pause briefly and retry
                            if self._stop_event.wait(0.5):
                                break
                            continue
                    # Short gap between beeps; wait() returns True immediately on stop()
                    if self._stop_event.wait(0.35):
                        break
            finally:
                self._is_playing = False

        self._thread = threading.Thread(target=_beep_loop, daemon=True, name="AlarmThread")
        self._thread.start()

    def stop(self) -> None:
        """Stop the alarm immediately and cancel any active snooze timer."""
        self._stop_event.set()
        self._is_playing = False
        self._is_snoozed = False
        if self._snooze_timer is not None:
            self._snooze_timer.stop()
            self._snooze_timer.deleteLater()
            self._snooze_timer = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def snooze(
        self,
        parent: QWidget,
        minutes: int = 5,
        on_resume: Optional[Callable[[], None]] = None,
    ) -> None:
        """Silence the alarm temporarily and restart it after `minutes`."""
        self.stop()
        self._is_snoozed = True
        self._snooze_timer = QTimer(parent)
        self._snooze_timer.setSingleShot(True)

        def _fire() -> None:
            self._is_snoozed = False
            self._snooze_timer = None
            if on_resume:
                on_resume()
            else:
                self.start(enabled=True)

        self._snooze_timer.timeout.connect(_fire)
        self._snooze_timer.start(max(1, int(minutes)) * 60 * 1000)


def send_desktop_notification(title: str, message: str, tray_icon=None) -> bool:
    """
    Send a Windows desktop notification. Uses QSystemTrayIcon.showMessage first,
    with plyer as a fallback.
    """
    sent = False
    if tray_icon is not None:
        try:
            if tray_icon.is_available():
                tray_icon.notify(title, message)
                sent = True
        except Exception:  # noqa: BLE001
            pass

    if not sent and plyer_notification is not None:
        try:
            plyer_notification.notify(
                title=title,
                message=message[:250],
                timeout=15,
                app_name=APP_TITLE,
            )
            sent = True
        except Exception:  # noqa: BLE001
            pass
    return sent


def flash_taskbar_icon(window: QWidget) -> None:
    """Flashes the window's taskbar entry (Windows only)."""
    if ctypes is None or window is None:
        return
    try:
        hwnd = int(window.winId())
        FLASHW_ALL = 3
        FLASHW_TIMERNOFG = 12

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint),
                ("hwnd", ctypes.c_void_p),
                ("dwFlags", ctypes.c_uint),
                ("uCount", ctypes.c_uint),
                ("dwTimeout", ctypes.c_uint),
            ]

        info = FLASHWINFO(
            ctypes.sizeof(FLASHWINFO), hwnd, FLASHW_ALL | FLASHW_TIMERNOFG, 5, 0
        )
        ctypes.windll.user32.FlashWindowEx(ctypes.pointer(info))
    except Exception:  # noqa: BLE001
        pass


class NewResultDialog(QDialog):
    """
    Celebratory popup shown when a new result is detected.
    Dismissing or closing the popup does NOT stop the continuous alarm;
    only clicking Stop Alarm (here or on the Dashboard/Settings) stops it.
    """

    def __init__(
        self,
        parent: Optional[QWidget],
        new_results: List[str],
        alarm: AlarmController,
    ) -> None:
        super().__init__(parent)
        self._alarm = alarm
        self.setWindowTitle("New Result Detected!")
        self.setMinimumSize(460, 330)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)

        title = QLabel("🎉  New Result Published!")
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        subtitle = QLabel("The following new exam result(s) appeared on the MGMU ERP portal:")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("MutedText")
        layout.addWidget(subtitle)

        list_widget = QListWidget()
        for item in new_results:
            list_widget.addItem(f"  •  {item}")
        layout.addWidget(list_widget, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        open_btn = QPushButton("Open ERP Portal")
        open_btn.setObjectName("PrimaryButton")
        open_btn.clicked.connect(lambda: webbrowser.open(ERP_LOGIN_URL))
        btn_row.addWidget(open_btn)

        stop_alarm_btn = QPushButton("Stop Alarm")
        stop_alarm_btn.setObjectName("DangerButton")
        stop_alarm_btn.clicked.connect(self._stop_alarm)
        btn_row.addWidget(stop_alarm_btn)

        snooze_btn = QPushButton("Snooze 5m")
        snooze_btn.clicked.connect(self._snooze_alarm)
        btn_row.addWidget(snooze_btn)

        dismiss_btn = QPushButton("Hide Popup")
        dismiss_btn.clicked.connect(self.accept)
        btn_row.addWidget(dismiss_btn)

        layout.addLayout(btn_row)

    def _stop_alarm(self) -> None:
        self._alarm.stop()

    def _snooze_alarm(self) -> None:
        if self.parent() is not None:
            self._alarm.snooze(self.parent(), minutes=5)  # type: ignore[arg-type]
        else:
            self._alarm.stop()
        self.accept()
