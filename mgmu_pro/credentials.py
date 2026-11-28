"""
credentials.py

Secure credential management using Windows Credential Manager (via `keyring`).
Never stores passwords or Telegram bot tokens in plaintext files, JSON, or logs.

Supports:
- Remember Me enabled: persists ERP username/password in Windows Credential Manager
  (scoped to the current Windows user).
- Remember Me disabled: keeps ERP credentials only in application memory for the
  current session and clears them on exit.
- Telegram Bot Token storage in Windows Credential Manager.
"""

from __future__ import annotations

import os
from typing import Optional, Tuple

import keyring
from keyring.errors import PasswordDeleteError

from utils import APP_ID


def _service_name() -> str:
    return os.environ.get("MGMU_KEYRING_SERVICE") or APP_ID

_KEY_ERP_USER = "erp_username"
_KEY_ERP_PASS = "erp_password"
_KEY_TG_TOKEN = "telegram_bot_token"


class CredentialManager:
    """Manages ERP and Telegram credentials securely via Windows Credential Manager."""

    def __init__(self) -> None:
        self._session_username: str = ""
        self._session_password: str = ""

    # ------------------------------------------------------------------
    # ERP Credentials
    # ------------------------------------------------------------------

    def save_erp_credentials(self, username: str, password: str, remember: bool) -> None:
        """
        Store ERP credentials.
        If remember=True, persists to Windows Credential Manager and updates memory.
        If remember=False, stores only in memory and removes any previously saved
        credentials from Windows Credential Manager.
        """
        username = username.strip()
        self._session_username = username
        self._session_password = password

        if remember:
            try:
                if username:
                    keyring.set_password(_service_name(), _KEY_ERP_USER, username)
                if password:
                    keyring.set_password(_service_name(), _KEY_ERP_PASS, password)
            except Exception:  # noqa: BLE001 - keep in session memory if vault is unavailable
                pass
        else:
            self._delete_keyring_key(_KEY_ERP_USER)
            self._delete_keyring_key(_KEY_ERP_PASS)

    def get_erp_credentials(self) -> Tuple[str, str]:
        """
        Retrieve ERP credentials from memory first, falling back to
        Windows Credential Manager.
        """
        if self._session_username and self._session_password:
            return self._session_username, self._session_password

        try:
            user = keyring.get_password(_service_name(), _KEY_ERP_USER) or ""
            pwd = keyring.get_password(_service_name(), _KEY_ERP_PASS) or ""
        except Exception:  # noqa: BLE001
            user, pwd = "", ""

        if user and pwd:
            self._session_username = user
            self._session_password = pwd
        return user, pwd

    def get_saved_erp_username(self) -> str:
        """Return only the username (safe to prefill in UI)."""
        user, _ = self.get_erp_credentials()
        return user

    def has_erp_credentials(self) -> bool:
        user, pwd = self.get_erp_credentials()
        return bool(user and pwd)

    def has_persisted_erp_credentials(self) -> bool:
        """True if credentials are saved in Windows Credential Manager."""
        try:
            user = keyring.get_password(_service_name(), _KEY_ERP_USER)
            pwd = keyring.get_password(_service_name(), _KEY_ERP_PASS)
            return bool(user and pwd)
        except Exception:  # noqa: BLE001
            return False

    def clear_erp_credentials(self) -> None:
        """Remove ERP credentials from both memory and Windows Credential Manager."""
        self._session_username = ""
        self._session_password = ""
        self._delete_keyring_key(_KEY_ERP_USER)
        self._delete_keyring_key(_KEY_ERP_PASS)

    def clear_session_memory(self) -> None:
        """Clear in-memory credentials (e.g. on application exit)."""
        self._session_username = ""
        self._session_password = ""

    # ------------------------------------------------------------------
    # Telegram Bot Token
    # ------------------------------------------------------------------

    def save_telegram_token(self, token: str) -> None:
        token = token.strip()
        if token:
            keyring.set_password(_service_name(), _KEY_TG_TOKEN, token)
        else:
            self.clear_telegram_token()

    def get_telegram_token(self) -> str:
        try:
            return keyring.get_password(_service_name(), _KEY_TG_TOKEN) or ""
        except Exception:  # noqa: BLE001
            return ""

    def has_telegram_token(self) -> bool:
        return bool(self.get_telegram_token())

    def clear_telegram_token(self) -> None:
        self._delete_keyring_key(_KEY_TG_TOKEN)

    # ------------------------------------------------------------------
    # Secret list for log redaction
    # ------------------------------------------------------------------

    def active_secrets(self) -> list[str]:
        """Return currently known secrets so the logger can redact them if needed."""
        secrets: list[str] = []
        if self._session_password:
            secrets.append(self._session_password)
        tg = self.get_telegram_token()
        if tg:
            secrets.append(tg)
        return secrets

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _delete_keyring_key(key: str) -> None:
        try:
            keyring.delete_password(_service_name(), key)
        except PasswordDeleteError:
            pass
        except Exception:  # noqa: BLE001
            pass
