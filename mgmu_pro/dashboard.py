"""
dashboard.py

The main Dashboard view (PySide6):
- Status badges: Monitoring Status (Running/Stopped/etc.) & ERP Connection Status
- Primary controls: Start, Stop, Check Now, Stop Alarm, Test Notifications
- Stat cards: Last Successful Check, Next Scheduled Check, Monitoring Interval,
  Last Detected Result, Notification Status, Total Checks / Recoveries
- Body: Current Results list + Recent Activity live log + quick navigation buttons
"""

from __future__ import annotations

import time
from typing import Callable, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

STATUS_BADGE_STYLES = {
    "running": ("●  Running", "background-color: #14532d; color: #4ade80;"),
    "success": ("●  Running", "background-color: #14532d; color: #4ade80;"),
    "paused": ("●  Paused", "background-color: #713f12; color: #facc15;"),
    "starting": ("●  Starting...", "background-color: #1e3a8a; color: #60a5fa;"),
    "stopped": ("●  Stopped", "background-color: #450a0a; color: #f87171;"),
    "auth_error": ("●  Login Failed", "background-color: #450a0a; color: #f87171;"),
    "error": ("●  Error", "background-color: #450a0a; color: #f87171;"),
    "info": ("●  Stopped", "background-color: #334155; color: #cbd5e1;"),
}

ERP_BADGE_STYLES = {
    "Connected": "background-color: #14532d; color: #4ade80;",
    "Connecting...": "background-color: #1e3a8a; color: #60a5fa;",
    "Retrying...": "background-color: #713f12; color: #facc15;",
    "Auth Failed": "background-color: #450a0a; color: #f87171;",
    "Offline / Error": "background-color: #450a0a; color: #f87171;",
    "Session Expired": "background-color: #713f12; color: #facc15;",
    "Disconnected": "background-color: #334155; color: #cbd5e1;",
}


class StatCard(QFrame):
    """Rounded card displaying a single monitoring metric."""

    def __init__(self, title: str, value: str = "--") -> None:
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        self._title = QLabel(title)
        self._title.setObjectName("CardTitle")
        layout.addWidget(self._title)

        self._value = QLabel(value)
        self._value.setObjectName("CardValue")
        self._value.setWordWrap(True)
        layout.addWidget(self._value)

    def set_value(self, value: str) -> None:
        self._value.setText(value)


class DashboardPage(QWidget):
    """Primary dashboard page."""

    def __init__(self, callbacks: dict[str, Callable]) -> None:
        super().__init__()
        self._cb = callbacks
        self._next_check_ts: Optional[float] = None
        self._is_running = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Top header + status badges + primary controls
        header = QHBoxLayout()
        header.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        page_title = QLabel("Monitoring Dashboard")
        page_title.setObjectName("PageTitle")
        title_col.addWidget(page_title)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.status_badge = QLabel("●  Stopped")
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setStyleSheet(STATUS_BADGE_STYLES["stopped"][1])
        badge_row.addWidget(self.status_badge)

        self.erp_badge = QLabel("ERP: Disconnected")
        self.erp_badge.setObjectName("StatusBadge")
        self.erp_badge.setStyleSheet(ERP_BADGE_STYLES["Disconnected"])
        badge_row.addWidget(self.erp_badge)
        badge_row.addStretch(1)
        title_col.addLayout(badge_row)

        header.addLayout(title_col, 1)

        # Action buttons
        self.start_btn = QPushButton("▶  Start Monitoring")
        self.start_btn.setObjectName("PrimaryButton")
        self.start_btn.clicked.connect(self._cb["on_start"])
        header.addWidget(self.start_btn)

        self.stop_btn = QPushButton("■  Stop Monitoring")
        self.stop_btn.setObjectName("DangerButton")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._cb["on_stop"])
        header.addWidget(self.stop_btn)

        self.check_now_btn = QPushButton("↻  Check Now")
        self.check_now_btn.setEnabled(False)
        self.check_now_btn.clicked.connect(self._cb["on_check_now"])
        header.addWidget(self.check_now_btn)

        self.stop_alarm_btn = QPushButton("🔕  Stop Alarm")
        self.stop_alarm_btn.setVisible(False)
        self.stop_alarm_btn.clicked.connect(self._cb["on_stop_alarm"])
        header.addWidget(self.stop_alarm_btn)

        root.addLayout(header)

        # Dismissible error / auth-failure banner (hidden by default)
        self.error_banner = QFrame()
        self.error_banner.setObjectName("Card")
        self.error_banner.setStyleSheet(
            "QFrame#Card { background-color: #450a0a; border: 1px solid #dc2626; border-radius: 10px; }"
        )
        banner_lay = QHBoxLayout(self.error_banner)
        banner_lay.setContentsMargins(14, 10, 14, 10)
        banner_lay.setSpacing(10)

        self.error_banner_label = QLabel("")
        self.error_banner_label.setWordWrap(True)
        self.error_banner_label.setStyleSheet("color: #fecaca; font-weight: 600;")
        banner_lay.addWidget(self.error_banner_label, 1)

        self.error_settings_btn = QPushButton("Update Credentials")
        self.error_settings_btn.setObjectName("PrimaryButton")
        self.error_settings_btn.clicked.connect(self._cb["on_open_settings"])
        banner_lay.addWidget(self.error_settings_btn)

        dismiss_banner_btn = QPushButton("Dismiss")
        dismiss_banner_btn.clicked.connect(self.clear_error_banner)
        banner_lay.addWidget(dismiss_banner_btn)

        self.error_banner.setVisible(False)
        root.addWidget(self.error_banner)

        # Stats Grid (2 x 3)
        stats_grid = QGridLayout()
        stats_grid.setSpacing(12)

        self.last_check_card = StatCard("Last Successful Check", "Never")
        self.next_check_card = StatCard("Next Scheduled Check", "--")
        self.interval_card = StatCard("Monitoring Interval", "30s")
        self.last_result_card = StatCard("Last Detected Result", "None yet")
        self.notif_status_card = StatCard("Notification Status", "Desktop: On | Telegram: Off")
        self.checks_card = StatCard("Total Checks / Recoveries", "0 / 0")

        stats_grid.addWidget(self.last_check_card, 0, 0)
        stats_grid.addWidget(self.next_check_card, 0, 1)
        stats_grid.addWidget(self.interval_card, 0, 2)
        stats_grid.addWidget(self.last_result_card, 1, 0)
        stats_grid.addWidget(self.notif_status_card, 1, 1)
        stats_grid.addWidget(self.checks_card, 1, 2)
        root.addLayout(stats_grid)

        # Body: Results list + Live log & Quick actions
        body = QHBoxLayout()
        body.setSpacing(14)

        # Left: Current Results
        results_card = QFrame()
        results_card.setObjectName("Card")
        res_layout = QVBoxLayout(results_card)
        res_layout.setContentsMargins(16, 14, 16, 14)
        res_layout.setSpacing(8)

        res_header = QHBoxLayout()
        res_title = QLabel("Published Exam Results")
        res_title.setObjectName("SectionTitle")
        res_header.addWidget(res_title)
        res_header.addStretch(1)
        self.results_count_label = QLabel("0 entries")
        self.results_count_label.setObjectName("MutedText")
        res_header.addWidget(self.results_count_label)
        res_layout.addLayout(res_header)

        self.results_list = QListWidget()
        res_layout.addWidget(self.results_list, 1)
        body.addWidget(results_card, 3)

        # Right: Live Log + Quick Buttons
        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        log_card = QFrame()
        log_card.setObjectName("Card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(16, 14, 16, 14)
        log_layout.setSpacing(8)

        log_title = QLabel("Recent Activity")
        log_title.setObjectName("SectionTitle")
        log_layout.addWidget(log_title)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(200)
        log_layout.addWidget(self.log_view, 1)
        right_col.addWidget(log_card, 1)

        # Quick action buttons
        quick_row1 = QHBoxLayout()
        quick_row1.setSpacing(8)
        open_erp_btn = QPushButton("Open ERP")
        open_erp_btn.clicked.connect(self._cb["on_open_erp"])
        quick_row1.addWidget(open_erp_btn)

        test_notif_btn = QPushButton("Test Notifications")
        test_notif_btn.clicked.connect(self._cb["on_test_notifications"])
        quick_row1.addWidget(test_notif_btn)
        right_col.addLayout(quick_row1)

        quick_row2 = QHBoxLayout()
        quick_row2.setSpacing(8)
        settings_btn = QPushButton("Open Settings")
        settings_btn.clicked.connect(self._cb["on_open_settings"])
        quick_row2.addWidget(settings_btn)

        logs_btn = QPushButton("View Logs")
        logs_btn.clicked.connect(self._cb["on_view_logs"])
        quick_row2.addWidget(logs_btn)
        right_col.addLayout(quick_row2)

        body.addLayout(right_col, 2)
        root.addLayout(body, 1)

        self._total_checks = 0
        self._recovery_count = 0
        self._has_real_results = False

    # ------------------------------------------------------------------
    # Public update API
    # ------------------------------------------------------------------

    def set_status(self, status_key: str) -> None:
        text, style = STATUS_BADGE_STYLES.get(status_key, STATUS_BADGE_STYLES["info"])
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(style)

        running = status_key in ("running", "success", "starting", "paused")
        self._is_running = running
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)
        self.check_now_btn.setEnabled(status_key in ("running", "success"))
        if status_key in ("starting", "running", "success"):
            self.clear_error_banner()
        if not running:
            self._next_check_ts = None
            self.next_check_card.set_value("--")

    def show_error_banner(self, message: str, show_credentials_btn: bool = False) -> None:
        self.error_banner_label.setText(message)
        self.error_settings_btn.setVisible(show_credentials_btn)
        self.error_banner.setVisible(True)

    def clear_error_banner(self) -> None:
        self.error_banner.setVisible(False)
        self.error_banner_label.clear()

    def set_erp_status(self, status_text: str) -> None:
        style = ERP_BADGE_STYLES.get(status_text, ERP_BADGE_STYLES["Disconnected"])
        self.erp_badge.setText(f"ERP: {status_text}")
        self.erp_badge.setStyleSheet(style)

    def set_interval(self, seconds: int) -> None:
        self.interval_card.set_value(f"{seconds}s")

    def set_notification_status(self, desktop_on: bool, telegram_on: bool, telegram_configured: bool) -> None:
        d_txt = "On" if desktop_on else "Off"
        if telegram_on and telegram_configured:
            t_txt = "On"
        elif telegram_on:
            t_txt = "Not Configured"
        else:
            t_txt = "Off"
        self.notif_status_card.set_value(f"Desktop: {d_txt}  |  Telegram: {t_txt}")

    def set_last_detected_result(self, text: str) -> None:
        self.last_result_card.set_value(text or "None yet")

    def set_last_check(self) -> None:
        self.last_check_card.set_value(time.strftime("%I:%M:%S %p"))

    def set_next_check(self, epoch_ts: float) -> None:
        self._next_check_ts = epoch_ts
        self.tick_countdown()

    def tick_countdown(self) -> None:
        if not self._is_running or self._next_check_ts is None:
            return
        remaining = max(0, int(self._next_check_ts - time.time()))
        self.next_check_card.set_value(f"In {remaining}s")

    def set_total_checks(self, count: int) -> None:
        self._total_checks = count
        self.checks_card.set_value(f"{self._total_checks} / {self._recovery_count}")

    def set_recovery_count(self, count: int) -> None:
        self._recovery_count = count
        self.checks_card.set_value(f"{self._total_checks} / {self._recovery_count}")

    def set_alarm_active(self, active: bool, snoozed: bool = False) -> None:
        self.stop_alarm_btn.setVisible(active)
        if snoozed:
            self.stop_alarm_btn.setText("🔕  Cancel Snooze")
        else:
            self.stop_alarm_btn.setText("🔕  Stop Alarm")

    def set_loading_results(self) -> None:
        if self._has_real_results:
            return
        self.results_list.clear()
        self.results_count_label.setText("Scanning...")
        self.results_list.addItem("⏳  Connecting to MGMU ERP and fetching your published results...")

    def set_results_error(self, message: str) -> None:
        if self._has_real_results:
            return
        self.results_list.clear()
        self.results_count_label.setText("Scan failed")
        self.results_list.addItem(f"⚠  {message}")

    def set_results(self, results: List[str]) -> None:
        self.results_list.clear()
        self._has_real_results = bool(results)
        self.results_count_label.setText(f"{len(results)} entries")
        if not results:
            self.results_list.addItem("No results recorded yet. Start monitoring to fetch your results.")
            return
        for item in results:
            self.results_list.addItem(f"•  {item}")

    def append_log(self, timestamp: str, level: str, message: str) -> None:
        prefix = level.upper()
        self.log_view.appendPlainText(f"[{timestamp}] [{prefix}] {message}")
