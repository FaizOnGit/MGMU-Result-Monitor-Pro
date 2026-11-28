"""
settings_window.py

Comprehensive Settings page (PySide6) with:
- ERP Credential management (update username, change password, Remember Me,
  remove saved credentials, test ERP login) — never displays saved passwords
- Monitoring settings (interval, auto-start on launch, auto-login)
- Notifications & Alarm settings (desktop notifications, alarm sound, test/stop)
- Telegram Notification setup (masked bot token in Windows Credential Manager,
  chat ID, enable/disable, test Telegram, remove Telegram config)
- Appearance & System settings (Dark/Light theme, Start with Windows,
  Minimize to tray, Launch minimized at startup)
"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig, ConfigManager
from credentials import CredentialManager
from monitor import test_erp_login
from telegram_notifier import send_telegram_message


class _ErpTestThread(QThread):
    done = Signal(bool, str)

    def __init__(self, username: str, password: str) -> None:
        super().__init__()
        self._u = username
        self._p = password

    def run(self) -> None:
        ok, msg = test_erp_login(self._u, self._p)
        self.done.emit(ok, msg)


class _TelegramTestThread(QThread):
    done = Signal(bool, str)

    def __init__(self, token: str, chat_id: str) -> None:
        super().__init__()
        self._token = token
        self._chat_id = chat_id

    def run(self) -> None:
        ok, msg = send_telegram_message(
            self._token,
            self._chat_id,
            "✅ *MGMU Result Monitor Pro*\nTest notification successful!",
        )
        self.done.emit(ok, msg)


class SettingsPage(QWidget):
    """Full settings page embedded in the main window."""

    def __init__(
        self,
        config_manager: ConfigManager,
        cred_manager: CredentialManager,
        on_saved: Callable[[AppConfig], None],
        on_theme_preview: Callable[[str], None],
        on_test_desktop_alert: Callable[[], None],
        on_stop_alarm: Callable[[], None],
    ) -> None:
        super().__init__()
        self._cfg_mgr = config_manager
        self._creds = cred_manager
        self._on_saved = on_saved
        self._on_theme_preview = on_theme_preview
        self._on_test_desktop = on_test_desktop_alert
        self._on_stop_alarm = on_stop_alarm
        self._erp_worker: Optional[_ErpTestThread] = None
        self._tg_worker: Optional[_TelegramTestThread] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self._body = QVBoxLayout(container)
        self._body.setContentsMargins(0, 0, 8, 0)
        self._body.setSpacing(14)

        self._build_credentials_card()
        self._build_monitoring_card()
        self._build_notifications_card()
        self._build_telegram_card()
        self._build_system_card()
        self._body.addStretch(1)

        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        # Footer
        footer = QHBoxLayout()
        footer.setSpacing(10)
        restore_btn = QPushButton("Restore Defaults")
        restore_btn.clicked.connect(self._restore_defaults)
        footer.addWidget(restore_btn)
        footer.addStretch(1)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_all)
        footer.addWidget(save_btn)
        root.addLayout(footer)

        self.load_from_state()

    def _make_card(self, heading: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(10)
        lbl = QLabel(heading)
        lbl.setObjectName("SectionTitle")
        lay.addWidget(lbl)
        self._body.addWidget(card)
        return card, lay

    # ------------------------------------------------------------------
    # Sections
    # ------------------------------------------------------------------

    def _build_credentials_card(self) -> None:
        _, lay = self._make_card("ERP Credentials (Windows Credential Manager)")

        self.cred_status_lbl = QLabel("")
        self.cred_status_lbl.setObjectName("MutedText")
        lay.addWidget(self.cred_status_lbl)

        lay.addWidget(QLabel("ERP Username"))
        self.erp_user_edit = QLineEdit()
        self.erp_user_edit.setPlaceholderText("e.g. MGMU/2023/XXXXXXXXXX")
        lay.addWidget(self.erp_user_edit)

        lay.addWidget(QLabel("New ERP Password (leave blank to keep existing password)"))
        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self.erp_pass_edit = QLineEdit()
        self.erp_pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.erp_pass_edit.setPlaceholderText("•••••••• (not displayed for security)")
        pw_row.addWidget(self.erp_pass_edit, 1)

        self.erp_pw_toggle = QPushButton("Show")
        self.erp_pw_toggle.setFixedWidth(64)
        self.erp_pw_toggle.clicked.connect(
            lambda: self._toggle_echo(self.erp_pass_edit, self.erp_pw_toggle)
        )
        pw_row.addWidget(self.erp_pw_toggle)
        lay.addLayout(pw_row)

        self.remember_chk = QCheckBox("Remember my credentials securely on this computer")
        lay.addWidget(self.remember_chk)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        save_cred_btn = QPushButton("Update Credentials")
        save_cred_btn.clicked.connect(self._update_credentials)
        btn_row.addWidget(save_cred_btn)

        self.test_erp_btn = QPushButton("Test ERP Login")
        self.test_erp_btn.clicked.connect(self._test_erp)
        btn_row.addWidget(self.test_erp_btn)

        remove_cred_btn = QPushButton("Remove Saved Credentials")
        remove_cred_btn.setObjectName("DangerButton")
        remove_cred_btn.clicked.connect(self._remove_credentials)
        btn_row.addWidget(remove_cred_btn)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        self.erp_test_lbl = QLabel("")
        self.erp_test_lbl.setWordWrap(True)
        lay.addWidget(self.erp_test_lbl)

    def _build_monitoring_card(self) -> None:
        _, lay = self._make_card("Monitoring")

        row = QHBoxLayout()
        row.addWidget(QLabel("Check Interval (seconds, min 15s):"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(15, 3600)
        self.interval_spin.setSingleStep(5)
        self.interval_spin.setSuffix(" s")
        row.addWidget(self.interval_spin)
        row.addStretch(1)
        lay.addLayout(row)

        self.auto_login_chk = QCheckBox("Automatically re-login if ERP session expires")
        lay.addWidget(self.auto_login_chk)

        self.auto_start_mon_chk = QCheckBox("Automatically start monitoring when application opens")
        lay.addWidget(self.auto_start_mon_chk)

    def _build_notifications_card(self) -> None:
        _, lay = self._make_card("Desktop Notifications & Alarm")

        self.desktop_notif_chk = QCheckBox("Enable Windows desktop notifications")
        lay.addWidget(self.desktop_notif_chk)

        self.alarm_chk = QCheckBox("Play alarm sound when a new result is detected")
        lay.addWidget(self.alarm_chk)

        row = QHBoxLayout()
        row.setSpacing(8)
        test_btn = QPushButton("Test Desktop & Alarm")
        test_btn.clicked.connect(self._on_test_desktop)
        row.addWidget(test_btn)

        stop_alarm_btn = QPushButton("Stop Alarm")
        stop_alarm_btn.clicked.connect(self._on_stop_alarm)
        row.addWidget(stop_alarm_btn)
        row.addStretch(1)
        lay.addLayout(row)

    def _build_telegram_card(self) -> None:
        _, lay = self._make_card("Telegram Notifications")

        self.tg_enabled_chk = QCheckBox("Enable Telegram notifications")
        lay.addWidget(self.tg_enabled_chk)

        self.tg_status_lbl = QLabel("")
        self.tg_status_lbl.setObjectName("MutedText")
        lay.addWidget(self.tg_status_lbl)

        lay.addWidget(QLabel("Telegram Bot Token (stored securely in Windows Credential Manager)"))
        tok_row = QHBoxLayout()
        tok_row.setSpacing(6)
        self.tg_token_edit = QLineEdit()
        self.tg_token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.tg_token_edit.setPlaceholderText("Enter Bot Token (leave blank to keep saved token)")
        tok_row.addWidget(self.tg_token_edit, 1)

        self.tg_tok_toggle = QPushButton("Show")
        self.tg_tok_toggle.setFixedWidth(64)
        self.tg_tok_toggle.clicked.connect(
            lambda: self._toggle_echo(self.tg_token_edit, self.tg_tok_toggle)
        )
        tok_row.addWidget(self.tg_tok_toggle)
        lay.addLayout(tok_row)

        lay.addWidget(QLabel("Telegram Chat ID"))
        self.tg_chat_edit = QLineEdit()
        self.tg_chat_edit.setPlaceholderText("e.g. 123456789")
        lay.addWidget(self.tg_chat_edit)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.test_tg_btn = QPushButton("Test Telegram Notification")
        self.test_tg_btn.clicked.connect(self._test_telegram)
        row.addWidget(self.test_tg_btn)

        clear_tg_btn = QPushButton("Remove Telegram Config")
        clear_tg_btn.setObjectName("DangerButton")
        clear_tg_btn.clicked.connect(self._remove_telegram)
        row.addWidget(clear_tg_btn)
        row.addStretch(1)
        lay.addLayout(row)

        self.tg_test_lbl = QLabel("")
        self.tg_test_lbl.setWordWrap(True)
        lay.addWidget(self.tg_test_lbl)

    def _build_system_card(self) -> None:
        _, lay = self._make_card("Appearance & Windows Integration")

        row = QHBoxLayout()
        row.addWidget(QLabel("Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.currentTextChanged.connect(self._on_theme_preview)
        row.addWidget(self.theme_combo)
        row.addStretch(1)
        lay.addLayout(row)

        self.start_win_chk = QCheckBox("Start with Windows")
        lay.addWidget(self.start_win_chk)

        self.min_tray_chk = QCheckBox("Minimize to system tray when closing window")
        lay.addWidget(self.min_tray_chk)

        self.launch_min_chk = QCheckBox("Launch minimized to system tray at startup")
        lay.addWidget(self.launch_min_chk)

    # ------------------------------------------------------------------
    # State & Actions
    # ------------------------------------------------------------------

    @staticmethod
    def _toggle_echo(edit: QLineEdit, btn: QPushButton) -> None:
        hidden = edit.echoMode() == QLineEdit.EchoMode.Password
        edit.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        btn.setText("Hide" if hidden else "Show")

    def load_from_state(self) -> None:
        cfg = self._cfg_mgr.get()
        self.erp_user_edit.setText(self._creds.get_saved_erp_username())
        self.erp_pass_edit.clear()
        self.remember_chk.setChecked(cfg.remember_credentials)
        self._refresh_cred_status()

        self.interval_spin.setValue(cfg.check_interval)
        self.auto_login_chk.setChecked(cfg.auto_login)
        self.auto_start_mon_chk.setChecked(cfg.auto_start_monitoring)

        self.desktop_notif_chk.setChecked(cfg.desktop_notifications)
        self.alarm_chk.setChecked(cfg.alarm_sound)

        self.tg_enabled_chk.setChecked(cfg.telegram_enabled)
        self.tg_token_edit.clear()
        self.tg_chat_edit.setText(cfg.telegram_chat_id)
        self._refresh_tg_status()

        self.theme_combo.blockSignals(True)
        self.theme_combo.setCurrentText(cfg.theme if cfg.theme in ("Dark", "Light") else "Dark")
        self.theme_combo.blockSignals(False)

        self.start_win_chk.setChecked(cfg.start_with_windows)
        self.min_tray_chk.setChecked(cfg.minimize_to_tray)
        self.launch_min_chk.setChecked(cfg.launch_at_startup_minimized)

    def _refresh_cred_status(self) -> None:
        if self._creds.has_persisted_erp_credentials():
            self.cred_status_lbl.setText("Status: Credentials saved securely in Windows Credential Manager.")
        elif self._creds.has_erp_credentials():
            self.cred_status_lbl.setText("Status: Credentials active in memory for this session only.")
        else:
            self.cred_status_lbl.setText("Status: No ERP credentials configured.")

    def _refresh_tg_status(self) -> None:
        if self._creds.has_telegram_token():
            self.tg_status_lbl.setText("Bot Token Status: Saved securely in Windows Credential Manager.")
        else:
            self.tg_status_lbl.setText("Bot Token Status: Not configured.")

    def _update_credentials(self) -> None:
        user = self.erp_user_edit.text().strip()
        new_pwd = self.erp_pass_edit.text()
        remember = self.remember_chk.isChecked()

        if not user:
            QMessageBox.warning(self, "Credentials", "Please enter your ERP username.")
            return

        if not new_pwd:
            _, existing_pwd = self._creds.get_erp_credentials()
            if not existing_pwd:
                QMessageBox.warning(self, "Credentials", "Please enter your ERP password.")
                return
            new_pwd = existing_pwd

        self._creds.save_erp_credentials(user, new_pwd, remember=remember)
        self._cfg_mgr.update(remember_credentials=remember)
        self.erp_pass_edit.clear()
        self._refresh_cred_status()
        QMessageBox.information(self, "Credentials", "ERP credentials updated successfully.")

    def _remove_credentials(self) -> None:
        reply = QMessageBox.question(
            self,
            "Remove Credentials",
            "Remove saved ERP credentials from Windows Credential Manager and memory?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._creds.clear_erp_credentials()
            self.erp_user_edit.clear()
            self.erp_pass_edit.clear()
            self._refresh_cred_status()
            QMessageBox.information(self, "Credentials", "Saved ERP credentials removed.")

    def _test_erp(self) -> None:
        user = self.erp_user_edit.text().strip()
        pwd = self.erp_pass_edit.text()
        if not pwd:
            saved_u, saved_p = self._creds.get_erp_credentials()
            if not user:
                user = saved_u
            pwd = saved_p
        if not user or not pwd:
            self.erp_test_lbl.setStyleSheet("color: #f59e0b;")
            self.erp_test_lbl.setText("Enter your ERP username and password to test login.")
            return

        self.test_erp_btn.setEnabled(False)
        self.erp_test_lbl.setStyleSheet("color: #3b82f6;")
        self.erp_test_lbl.setText("Testing ERP login in Chrome... please wait.")

        self._erp_worker = _ErpTestThread(user, pwd)
        self._erp_worker.done.connect(self._on_erp_test_done)
        self._erp_worker.start()

    def _on_erp_test_done(self, ok: bool, msg: str) -> None:
        self.test_erp_btn.setEnabled(True)
        self.erp_test_lbl.setStyleSheet(f"color: {'#22c55e' if ok else '#ef4444'};")
        self.erp_test_lbl.setText(msg)

    def _test_telegram(self) -> None:
        token = self.tg_token_edit.text().strip() or self._creds.get_telegram_token()
        chat_id = self.tg_chat_edit.text().strip()
        if not token or not chat_id:
            self.tg_test_lbl.setStyleSheet("color: #f59e0b;")
            self.tg_test_lbl.setText("Enter both Telegram Bot Token and Chat ID.")
            return

        self.test_tg_btn.setEnabled(False)
        self.tg_test_lbl.setStyleSheet("color: #3b82f6;")
        self.tg_test_lbl.setText("Sending test message...")

        self._tg_worker = _TelegramTestThread(token, chat_id)
        self._tg_worker.done.connect(self._on_tg_test_done)
        self._tg_worker.start()

    def _on_tg_test_done(self, ok: bool, msg: str) -> None:
        self.test_tg_btn.setEnabled(True)
        self.tg_test_lbl.setStyleSheet(f"color: {'#22c55e' if ok else '#ef4444'};")
        self.tg_test_lbl.setText(msg)

    def _remove_telegram(self) -> None:
        self._creds.clear_telegram_token()
        self.tg_token_edit.clear()
        self.tg_chat_edit.clear()
        self.tg_enabled_chk.setChecked(False)
        self._cfg_mgr.update(telegram_enabled=False, telegram_chat_id="")
        self._refresh_tg_status()
        self.tg_test_lbl.setText("")
        QMessageBox.information(self, "Telegram", "Telegram configuration removed.")

    def _restore_defaults(self) -> None:
        reply = QMessageBox.question(
            self,
            "Restore Defaults",
            "Restore all application preferences to defaults? (Your saved credentials will be kept.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            cfg = self._cfg_mgr.restore_defaults()
            self.load_from_state()
            self._on_saved(cfg)

    def _save_all(self) -> None:
        # Save ERP credentials if user typed a new password or username
        user = self.erp_user_edit.text().strip()
        new_pwd = self.erp_pass_edit.text()
        remember = self.remember_chk.isChecked()
        if user and new_pwd:
            self._creds.save_erp_credentials(user, new_pwd, remember=remember)
            self.erp_pass_edit.clear()
        elif user and self._creds.has_erp_credentials():
            _, existing_pwd = self._creds.get_erp_credentials()
            self._creds.save_erp_credentials(user, existing_pwd, remember=remember)

        # Save Telegram bot token if entered
        new_tok = self.tg_token_edit.text().strip()
        if new_tok:
            self._creds.save_telegram_token(new_tok)
            self.tg_token_edit.clear()

        cfg = self._cfg_mgr.update(
            check_interval=self.interval_spin.value(),
            auto_login=self.auto_login_chk.isChecked(),
            auto_start_monitoring=self.auto_start_mon_chk.isChecked(),
            desktop_notifications=self.desktop_notif_chk.isChecked(),
            alarm_sound=self.alarm_chk.isChecked(),
            remember_credentials=remember,
            telegram_enabled=self.tg_enabled_chk.isChecked(),
            telegram_chat_id=self.tg_chat_edit.text().strip(),
            theme=self.theme_combo.currentText(),
            start_with_windows=self.start_win_chk.isChecked(),
            minimize_to_tray=self.min_tray_chk.isChecked(),
            launch_at_startup_minimized=self.launch_min_chk.isChecked(),
        )
        self._refresh_cred_status()
        self._refresh_tg_status()
        self._on_saved(cfg)
        QMessageBox.information(self, "Settings", "Settings saved successfully.")
