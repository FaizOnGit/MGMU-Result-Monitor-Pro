"""
gui.py

Main PySide6 Application Window:
- Sidebar navigation: Dashboard, Logs & History, Settings, About
- Owns MonitorEngine lifecycle, CredentialManager, ConfigManager, AppLogger,
  AlarmController, and TrayIcon
- Polls MonitorEngine event queue safely on the Qt main thread
- Handles first-launch OnboardingDialog, auto-start monitoring, minimize-to-tray,
  and clean shutdown
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import webbrowser
from typing import Optional

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from alerts import (
    AlarmController,
    NewResultDialog,
    flash_taskbar_icon,
    send_desktop_notification,
)
from config import AppConfig, ConfigManager
from credentials import CredentialManager
from dashboard import DashboardPage
from logger import AppLogger
from logs_page import LogsPage
from monitor import MonitorEngine
from onboarding_dialog import OnboardingDialog
from settings_window import SettingsPage
from telegram_notifier import format_result_alert, send_telegram_message
from theme import get_stylesheet
from tray import TrayIcon, set_start_with_windows
from utils import APP_TITLE, APP_VERSION, ERP_LOGIN_URL, get_asset_path, get_data_dir, get_known_results_path

QUEUE_POLL_MS = 200
TIMER_TICK_MS = 1000


class AboutPage(QWidget):
    """Clean About & Privacy information page."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel(f"About {APP_TITLE}")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(20, 18, 20, 18)
        c_lay.setSpacing(10)

        ver = QLabel(f"Version {APP_VERSION}")
        ver.setObjectName("SectionTitle")
        c_lay.addWidget(ver)

        desc = QLabel(
            "MGMU Result Monitor Pro automatically monitors the MGMU ERP Result Portal "
            "and notifies you the moment a new exam result is published.\n\n"
            "Privacy & Security:\n"
            "• Your ERP credentials and Telegram Bot Token are stored locally on your "
            "Windows computer using Windows Credential Manager.\n"
            "• Credentials are never logged, never stored in plaintext files, and never "
            "transmitted anywhere except to the official MGMU ERP portal during login.\n"
            "• Application logs and settings are stored in your local Windows user-data directory."
        )
        desc.setWordWrap(True)
        c_lay.addWidget(desc)

        data_lbl = QLabel(f"User Data Directory: {get_data_dir()}")
        data_lbl.setObjectName("MutedText")
        data_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c_lay.addWidget(data_lbl)

        layout.addWidget(card)
        layout.addStretch(1)


class MainWindow(QMainWindow):
    def __init__(self, start_minimized: bool = False) -> None:
        super().__init__()
        self._force_exit = False

        self.config_manager = ConfigManager()
        self.cred_manager = CredentialManager()
        self.logger = AppLogger(secrets_provider=self.cred_manager.active_secrets)
        self.alarm = AlarmController()
        self.event_queue: "queue.Queue" = queue.Queue()
        self.engine: Optional[MonitorEngine] = None

        cfg = self.config_manager.get()
        self._apply_theme(cfg.theme)

        self.setWindowTitle(APP_TITLE)
        self.resize(1100, 720)
        self.setMinimumSize(940, 620)
        self._set_icon()

        # Root layout: Sidebar + Stacked Pages
        root = QWidget()
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)
        main_row = QHBoxLayout(root)
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(0)

        self._nav_buttons: list[QPushButton] = []
        main_row.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        main_row.addWidget(self.stack, 1)

        self.dashboard = DashboardPage(self._build_callbacks())
        self.logs_page = LogsPage(
            self.logger,
            on_export=self._export_logs,
            on_open_folder=self._open_logs_folder,
        )
        self.settings_page = SettingsPage(
            self.config_manager,
            self.cred_manager,
            on_saved=self._on_settings_saved,
            on_theme_preview=self._apply_theme,
            on_test_desktop_alert=self._test_notifications,
            on_stop_alarm=self._stop_alarm,
        )
        self.about_page = AboutPage()

        self.stack.addWidget(self.dashboard)
        self.stack.addWidget(self.logs_page)
        self.stack.addWidget(self.settings_page)
        self.stack.addWidget(self.about_page)

        self._switch_page(0)

        # Initialize Dashboard state
        self.dashboard.set_results(self._read_known_results())
        self.dashboard.set_interval(cfg.check_interval)
        self.dashboard.set_last_detected_result(cfg.last_detected_result)
        self.dashboard.set_notification_status(
            cfg.desktop_notifications,
            cfg.telegram_enabled,
            bool(cfg.telegram_chat_id and self.cred_manager.has_telegram_token()),
        )

        # System tray
        self.tray = TrayIcon(
            parent=self,
            on_open=self._restore_from_tray,
            on_start=self._start_monitoring,
            on_stop=self._stop_monitoring,
            on_check_now=self._check_now,
            on_open_erp=self._open_erp,
            on_settings=lambda: self._open_page_from_tray(2),
            on_exit=self._exit_app,
        )

        # Timers
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_events)
        self._poll_timer.start(QUEUE_POLL_MS)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start(TIMER_TICK_MS)

        self.logger.info("Application started.", category="system")

        if start_minimized and cfg.minimize_to_tray and self.tray.is_available():
            QTimer.singleShot(100, self.hide)
        else:
            self.show()

        # First-launch onboarding or auto-start
        QTimer.singleShot(250, self._post_launch_init)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(14, 20, 14, 16)
        lay.setSpacing(6)

        brand = QLabel("MGMU Result\nMonitor Pro")
        brand.setObjectName("BrandTitle")
        lay.addWidget(brand)

        sub = QLabel(f"v{APP_VERSION}")
        sub.setObjectName("BrandSubtitle")
        lay.addWidget(sub)
        lay.addSpacing(16)

        nav_items = [
            ("Dashboard", 0),
            ("Logs & History", 1),
            ("Settings", 2),
            ("About", 3),
        ]
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_page(i))
            lay.addWidget(btn)
            self._nav_buttons.append(btn)

        lay.addStretch(1)

        erp_btn = QPushButton("Open ERP Portal")
        erp_btn.clicked.connect(self._open_erp)
        lay.addWidget(erp_btn)
        return sidebar

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 2:
            self.settings_page.load_from_state()

    def _set_icon(self) -> None:
        icon_path = get_asset_path("icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

    def _apply_theme(self, theme_name: str) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(get_stylesheet(theme_name))

    def _read_known_results(self) -> list[str]:
        username = self.cred_manager.get_saved_erp_username()
        path = get_known_results_path(username)
        if not path or not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            return sorted(line.strip() for line in f if line.strip())

    def _build_callbacks(self) -> dict:
        return {
            "on_start": self._start_monitoring,
            "on_stop": self._stop_monitoring,
            "on_check_now": self._check_now,
            "on_stop_alarm": self._stop_alarm,
            "on_open_erp": self._open_erp,
            "on_open_settings": lambda: self._switch_page(2),
            "on_view_logs": lambda: self._switch_page(1),
            "on_test_notifications": self._test_notifications,
        }

    # ------------------------------------------------------------------
    # Post-launch onboarding & auto-start
    # ------------------------------------------------------------------

    def _post_launch_init(self) -> None:
        if not self.cred_manager.has_erp_credentials():
            if self.isVisible():
                dlg = OnboardingDialog(self, self.cred_manager, self.config_manager)
                if dlg.exec():
                    self.settings_page.load_from_state()
                    self.logger.info("ERP credentials configured.", category="login")

        cfg = self.config_manager.get()
        if cfg.auto_start_monitoring and self.cred_manager.has_erp_credentials():
            self._start_monitoring()

    # ------------------------------------------------------------------
    # Monitoring lifecycle
    # ------------------------------------------------------------------

    def _start_monitoring(self) -> None:
        username, password = self.cred_manager.get_erp_credentials()
        if not username or not password:
            dlg = OnboardingDialog(self, self.cred_manager, self.config_manager)
            if not dlg.exec():
                self.dashboard.set_status("stopped")
                return
            username, password = self.cred_manager.get_erp_credentials()
            if not username or not password:
                return

        if self.engine is not None and self.engine.is_alive():
            return

        cfg = self.config_manager.get()
        self.engine = MonitorEngine(
            username=username,
            password=password,
            check_interval=cfg.check_interval,
            event_queue=self.event_queue,
            auto_login=cfg.auto_login,
        )
        self.engine.start()
        self.dashboard.set_status("starting")
        self.tray.set_monitoring_state(True)

    def _stop_monitoring(self) -> None:
        if self.engine is not None:
            self.engine.stop()
        self.tray.set_monitoring_state(False)
        self.logger.info("Stop requested by user.", category="monitor")

    def _check_now(self) -> None:
        if self.engine is not None and self.engine.is_alive():
            self.engine.check_now()

    def _stop_alarm(self) -> None:
        self.alarm.stop()
        self.dashboard.set_alarm_active(False)

    # ------------------------------------------------------------------
    # Event queue & timers
    # ------------------------------------------------------------------

    def _poll_events(self) -> None:
        try:
            while True:
                event = self.event_queue.get_nowait()
                try:
                    self._handle_event(event)
                except Exception as exc:  # noqa: BLE001
                    self.logger.error(f"UI event handling error: {exc}", category="system")
        except queue.Empty:
            pass

    def _handle_event(self, event) -> None:
        cfg = self.config_manager.get()

        if event.kind == "log":
            entry = self.logger.log(event.level, event.message, category="monitor")
            self.dashboard.append_log(entry.timestamp, entry.level, entry.message)
            self.logs_page.append_entry(entry)

        elif event.kind == "status":
            status_val = event.payload if event.payload else event.message
            self.dashboard.set_status(status_val)
            self.tray.set_monitoring_state(status_val in ("running", "success", "starting", "paused"))
            if status_val == "starting":
                self.dashboard.set_loading_results()

        elif event.kind == "erp_status":
            self.dashboard.set_erp_status(event.message)

        elif event.kind == "next_check":
            if event.payload:
                self.dashboard.set_next_check(float(event.payload))

        elif event.kind == "results":
            self.dashboard.set_results(event.payload or [])
            self.dashboard.set_last_check()

        elif event.kind == "stats":
            if event.message == "total_checks":
                self.dashboard.set_total_checks(int(event.payload))
                self.dashboard.set_last_check()
            elif event.message == "recovery_count":
                self.dashboard.set_recovery_count(int(event.payload))

        elif event.kind == "new_result":
            results = event.payload or []
            entry = self.logger.success(
                f"New result(s) detected: {', '.join(results)}", category="result"
            )
            self.dashboard.append_log(entry.timestamp, entry.level, entry.message)
            self.logs_page.append_entry(entry)

            if results:
                self.config_manager.update(last_detected_result=results[-1])
                self.dashboard.set_last_detected_result(results[-1])

            self._trigger_all_notifications(results, cfg)

        elif event.kind == "auth_error":
            entry = self.logger.error(event.message, category="login")
            self.dashboard.append_log(entry.timestamp, entry.level, entry.message)
            self.logs_page.append_entry(entry)
            self.dashboard.set_status("auth_error")
            self.dashboard.set_results_error(event.message)
            self.dashboard.show_error_banner(event.message, show_credentials_btn=True)
            self.tray.set_monitoring_state(False)

        elif event.kind == "error":
            entry = self.logger.error(event.message, category="monitor")
            self.dashboard.append_log(entry.timestamp, entry.level, entry.message)
            self.logs_page.append_entry(entry)
            self.dashboard.set_status("error")
            self.dashboard.set_results_error(event.message)
            self.dashboard.show_error_banner(event.message, show_credentials_btn=False)
            self.tray.set_monitoring_state(False)

    def _on_tick(self) -> None:
        self.dashboard.tick_countdown()
        self.dashboard.set_alarm_active(self.alarm.is_active, snoozed=self.alarm.is_snoozed)

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    def _trigger_all_notifications(self, results: list[str], cfg: AppConfig) -> None:
        if cfg.desktop_notifications:
            send_desktop_notification("MGMU Result Alert", "\n".join(results), tray_icon=self.tray)

        if cfg.alarm_sound:
            self.alarm.start(enabled=True)
            self.dashboard.set_alarm_active(True)

        flash_taskbar_icon(self)
        dlg = NewResultDialog(self, results, self.alarm)
        dlg.show()

        if cfg.telegram_enabled:
            token = self.cred_manager.get_telegram_token()
            chat_id = cfg.telegram_chat_id
            if token and chat_id:
                self._send_telegram_async(token, chat_id, format_result_alert(results))

    def _send_telegram_async(self, token: str, chat_id: str, text: str) -> None:
        def _worker() -> None:
            ok, msg = send_telegram_message(token, chat_id, text)
            level = "success" if ok else "error"
            self.event_queue.put(
                type("Ev", (), {"kind": "log", "level": level, "message": msg, "payload": None})()
            )

        threading.Thread(target=_worker, daemon=True).start()

    def _test_notifications(self) -> None:
        cfg = self.config_manager.get()
        sample = ["TEST RESULT - Notification & Alarm Check"]
        self.logger.info("Test notification triggered.", category="notification")
        self.logs_page.reload()
        self._trigger_all_notifications(sample, cfg)

    # ------------------------------------------------------------------
    # Settings & Logs actions
    # ------------------------------------------------------------------

    def _on_settings_saved(self, cfg: AppConfig) -> None:
        self._apply_theme(cfg.theme)
        set_start_with_windows(cfg.start_with_windows)
        self.dashboard.set_interval(cfg.check_interval)
        self.dashboard.set_notification_status(
            cfg.desktop_notifications,
            cfg.telegram_enabled,
            bool(cfg.telegram_chat_id and self.cred_manager.has_telegram_token()),
        )
        if self.engine is not None and self.engine.is_alive():
            self.engine.update_interval(cfg.check_interval)
        self.dashboard.set_results(self._read_known_results())
        self.logger.info("Settings saved.", category="system")
        self.logs_page.reload()

    def _open_erp(self) -> None:
        webbrowser.open(ERP_LOGIN_URL)

    def _open_logs_folder(self) -> None:
        path = get_data_dir()
        try:
            if sys.platform == "win32":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:  # noqa: BLE001
            QMessageBox.information(self, APP_TITLE, f"Logs are stored at:\n{path}")

    def _export_logs(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Export Monitoring Logs",
            "mgmu_monitor_export.log",
            "Log files (*.log);;All files (*.*)",
        )
        if dest:
            self.logger.export(dest)
            QMessageBox.information(self, APP_TITLE, f"Logs exported to:\n{dest}")

    # ------------------------------------------------------------------
    # Tray & Lifecycle
    # ------------------------------------------------------------------

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _open_page_from_tray(self, index: int) -> None:
        self._switch_page(index)
        self._restore_from_tray()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._force_exit:
            event.accept()
            return

        cfg = self.config_manager.get()
        if cfg.minimize_to_tray and self.tray.is_available():
            event.ignore()
            self.hide()
            self.tray.notify(APP_TITLE, "Minimized to system tray. Monitoring continues in background.")
        else:
            event.accept()
            self._exit_app()

    def _exit_app(self) -> None:
        self._force_exit = True
        self.alarm.stop()
        if self.engine is not None:
            self.engine.stop()
            self.engine.join(timeout=4)
        self.cred_manager.clear_session_memory()
        self.tray.stop()
        self.logger.info("Application closed.", category="system")
        app = QApplication.instance()
        if app is not None:
            app.quit()
