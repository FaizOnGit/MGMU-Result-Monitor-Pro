"""
utils.py

Shared helpers used across the app:
- App metadata constants.
- Resolving paths correctly whether running as a script or a frozen
  PyInstaller .exe.
- Resolving the Windows user-data directory (%LOCALAPPDATA%\\MGMU Result Monitor Pro)
  so user data never lives inside the installation directory.
- A single-instance lock so double-clicking the exe twice doesn't spawn two
  monitors fighting over the same Chrome session / config file.
- Log sanitization helpers to ensure secrets never leak into logs.
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from typing import Iterable

try:
    import msvcrt  # Windows-only, used for the single-instance file lock.
except ImportError:  # pragma: no cover - allows import on non-Windows for dev/testing
    msvcrt = None

APP_TITLE = "MGMU Result Monitor Pro"
APP_ID = "MGMUResultMonitorPro"
APP_VERSION = "2.0.0"
ERP_LOGIN_URL = "https://erp.mgmu.ac.in/login.htm"


def is_frozen() -> bool:
    """True when running as a PyInstaller-built .exe."""
    return getattr(sys, "frozen", False)


def get_base_dir() -> str:
    """
    Directory the app should treat as its 'install' root.
    When frozen, this is the folder containing the .exe.
    When running from source, it's the project folder.
    """
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir() -> str:
    """
    Folder for mutable app data: config.json, known_results.txt, monitor.log.
    Stored in the Windows user-data directory (%LOCALAPPDATA%\\MGMU Result Monitor Pro)
    rather than the installation directory.
    """
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, APP_TITLE)
    os.makedirs(path, exist_ok=True)
    return path


def get_asset_path(filename: str) -> str:
    """
    Resolve a bundled asset (icon, sound, etc.) whether running from source
    or from a PyInstaller bundle (where bundled data is unpacked to
    sys._MEIPASS at runtime).
    """
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        base = get_base_dir()
    return os.path.join(base, "assets", filename)


def get_known_results_path(username: str) -> str:
    """
    Return the user-isolated baseline file path inside %LOCALAPPDATA%\\MGMU Result Monitor Pro.
    Migrates a legacy known_results.txt once for the first user if present.
    Returns "" if no username is provided.
    """
    clean_user = (username or "").strip().lower()
    if not clean_user:
        return ""
    data_dir = get_data_dir()
    user_hash = hashlib.sha256(clean_user.encode("utf-8")).hexdigest()[:12]
    user_path = os.path.join(data_dir, f"known_results_{user_hash}.txt")

    legacy_path = os.path.join(data_dir, "known_results.txt")
    if not os.path.exists(user_path) and os.path.exists(legacy_path):
        try:
            os.replace(legacy_path, user_path)
        except OSError:
            pass
    return user_path


def redact_secrets(text: str, secrets: Iterable[str]) -> str:
    """Replace any non-empty secret strings in text with [REDACTED]."""
    if not text:
        return text
    result = text
    for secret in secrets:
        if secret and len(secret) >= 3:
            result = result.replace(secret, "[REDACTED]")
    return result


class SingleInstanceLock:
    """
    Prevents a second copy of the app from running at the same time.
    Uses a lock file in the system temp directory with an exclusive
    Windows file lock (msvcrt.locking). If the lock can't be acquired,
    another instance is already running.
    """

    def __init__(self, name: str = "mgmu_result_monitor_pro.lock") -> None:
        self._lock_path = os.path.join(tempfile.gettempdir(), name)
        self._file = None

    def acquire(self) -> bool:
        try:
            self._file = open(self._lock_path, "w")
            if msvcrt is not None:
                msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            if self._file:
                self._file.close()
                self._file = None
            return False

    def release(self) -> None:
        if self._file is None:
            return
        try:
            if msvcrt is not None:
                self._file.seek(0)
                msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
            self._file.close()
        except OSError:
            pass
        finally:
            self._file = None
