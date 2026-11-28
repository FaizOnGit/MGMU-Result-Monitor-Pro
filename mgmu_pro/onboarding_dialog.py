"""
onboarding_dialog.py

First-launch ERP credential setup dialog.
- Requests ERP Username and Password (masked with show/hide toggle).
- Includes "Remember my credentials securely on this computer" checkbox.
- Supports testing ERP login in a background QThread without freezing UI.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import ConfigManager
from credentials import CredentialManager
from monitor import test_erp_login
from utils import APP_TITLE


class _LoginTestWorker(QThread):
    finished_signal = Signal(bool, str)

    def __init__(self, username: str, password: str) -> None:
        super().__init__()
        self._username = username
        self._password = password

    def run(self) -> None:
        ok, msg = test_erp_login(self._username, self._password)
        self.finished_signal.emit(ok, msg)


class OnboardingDialog(QDialog):
    """First-launch / credential entry dialog."""

    def __init__(
        self,
        parent: Optional[QWidget],
        cred_manager: CredentialManager,
        config_manager: ConfigManager,
    ) -> None:
        super().__init__(parent)
        self._creds = cred_manager
        self._cfg_mgr = config_manager
        self._worker: Optional[_LoginTestWorker] = None

        self.setWindowTitle(f"Welcome to {APP_TITLE}")
        self.setMinimumWidth(440)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)

        title = QLabel("Connect Your MGMU ERP Account")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        desc = QLabel(
            "Enter your MGMU ERP student credentials to start monitoring results. "
            "Your credentials are stored locally in Windows Credential Manager and "
            "are only used to sign in to the official MGMU ERP portal."
        )
        desc.setWordWrap(True)
        desc.setObjectName("MutedText")
        layout.addWidget(desc)

        layout.addSpacing(4)

        layout.addWidget(QLabel("ERP Username"))
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("e.g. MGMU/2023/XXXXXXXXXX")
        existing_user = self._creds.get_saved_erp_username()
        if existing_user:
            self.username_edit.setText(existing_user)
        layout.addWidget(self.username_edit)

        layout.addWidget(QLabel("ERP Password"))
        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Enter your ERP password")
        pw_row.addWidget(self.password_edit, 1)

        self.toggle_pw_btn = QPushButton("Show")
        self.toggle_pw_btn.setFixedWidth(64)
        self.toggle_pw_btn.clicked.connect(self._toggle_pw)
        pw_row.addWidget(self.toggle_pw_btn)
        layout.addLayout(pw_row)

        self.remember_chk = QCheckBox("Remember my credentials securely on this computer")
        self.remember_chk.setChecked(self._cfg_mgr.get().remember_credentials)
        layout.addWidget(self.remember_chk)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setObjectName("MutedText")
        layout.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.test_btn = QPushButton("Test Login")
        self.test_btn.clicked.connect(self._on_test_login)
        btn_row.addWidget(self.test_btn)

        btn_row.addStretch(1)

        skip_btn = QPushButton("Later")
        skip_btn.clicked.connect(self.reject)
        btn_row.addWidget(skip_btn)

        self.save_btn = QPushButton("Save & Continue")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)

        layout.addLayout(btn_row)

    def _toggle_pw(self) -> None:
        is_hidden = self.password_edit.echoMode() == QLineEdit.EchoMode.Password
        self.password_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if is_hidden else QLineEdit.EchoMode.Password
        )
        self.toggle_pw_btn.setText("Hide" if is_hidden else "Show")

    def _on_test_login(self) -> None:
        user = self.username_edit.text().strip()
        pwd = self.password_edit.text()
        if not user or not pwd:
            self.status_label.setStyleSheet("color: #f59e0b;")
            self.status_label.setText("Please enter both ERP username and password first.")
            return

        self.test_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.status_label.setStyleSheet("color: #3b82f6;")
        self.status_label.setText("Testing ERP login in Chrome... please wait.")

        self._worker = _LoginTestWorker(user, pwd)
        self._worker.finished_signal.connect(self._on_test_finished)
        self._worker.start()

    def _on_test_finished(self, ok: bool, message: str) -> None:
        self.test_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        color = "#22c55e" if ok else "#ef4444"
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(message)

    def _on_save(self) -> None:
        user = self.username_edit.text().strip()
        pwd = self.password_edit.text()
        if not user or not pwd:
            self.status_label.setStyleSheet("color: #ef4444;")
            self.status_label.setText("Both ERP username and password are required.")
            return

        remember = self.remember_chk.isChecked()
        self._creds.save_erp_credentials(user, pwd, remember=remember)
        self._cfg_mgr.update(remember_credentials=remember)
        self.accept()
