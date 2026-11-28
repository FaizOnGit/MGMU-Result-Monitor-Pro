"""
config.py

Handles loading, saving, and providing defaults for non-sensitive application
settings (stored in %LOCALAPPDATA%\\MGMU Result Monitor Pro\\config.json).

Sensitive credentials (ERP username/password, Telegram Bot Token) are NEVER
stored here — they live in Windows Credential Manager via credentials.py.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Any, Dict

from utils import get_data_dir

CONFIG_FILENAME = "config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "check_interval": 30,
    "desktop_notifications": True,
    "alarm_sound": True,
    "auto_login": True,
    "auto_start_monitoring": False,
    "start_with_windows": False,
    "minimize_to_tray": True,
    "launch_at_startup_minimized": False,
    "remember_credentials": True,
    "telegram_enabled": False,
    "telegram_chat_id": "",
    "theme": "Dark",
    "window_geometry": "",
    "last_detected_result": "",
}


@dataclass
class AppConfig:
    """Typed wrapper around user preferences (no secrets)."""

    check_interval: int = 30
    desktop_notifications: bool = True
    alarm_sound: bool = True
    auto_login: bool = True
    auto_start_monitoring: bool = False
    start_with_windows: bool = False
    minimize_to_tray: bool = True
    launch_at_startup_minimized: bool = False
    remember_credentials: bool = True
    telegram_enabled: bool = False
    telegram_chat_id: str = ""
    theme: str = "Dark"
    window_geometry: str = ""
    last_detected_result: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ConfigManager:
    """Loads and persists AppConfig to the user-data config.json."""

    def __init__(self) -> None:
        self._path = os.path.join(get_data_dir(), CONFIG_FILENAME)
        self._config = self._load()

    @property
    def path(self) -> str:
        return self._path

    def _load(self) -> AppConfig:
        if not os.path.exists(self._path):
            cfg = AppConfig(**DEFAULT_CONFIG)
            self._save_raw(cfg.to_dict())
            return cfg

        try:
            with open(self._path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except (json.JSONDecodeError, OSError):
            raw = {}

        # Merge with defaults; ignore any legacy secret keys if present.
        merged = {**DEFAULT_CONFIG, **{k: v for k, v in raw.items() if k in DEFAULT_CONFIG}}
        # Enforce sensible bounds on check_interval (minimum 15s to avoid overloading ERP)
        merged["check_interval"] = max(15, min(3600, int(merged.get("check_interval", 30))))
        return AppConfig(**merged)

    def _save_raw(self, data: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def get(self) -> AppConfig:
        return self._config

    def save(self, config: AppConfig) -> None:
        config.check_interval = max(15, min(3600, int(config.check_interval)))
        self._config = config
        self._save_raw(config.to_dict())

    def update(self, **kwargs: Any) -> AppConfig:
        """Update individual fields and persist immediately."""
        current = self._config.to_dict()
        for k, v in kwargs.items():
            if k in DEFAULT_CONFIG:
                current[k] = v
        current["check_interval"] = max(15, min(3600, int(current.get("check_interval", 30))))
        self._config = AppConfig(**current)
        self._save_raw(self._config.to_dict())
        return self._config

    def restore_defaults(self) -> AppConfig:
        self._config = AppConfig(**DEFAULT_CONFIG)
        self._save_raw(self._config.to_dict())
        return self._config
