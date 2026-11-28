"""
logger.py

Structured application logging:
1. Rotating file logger writing to %LOCALAPPDATA%\\MGMU Result Monitor Pro\\monitor.log.
2. In-memory ring buffer for the Dashboard and Logs/History page.
3. Automatic secret redaction so ERP passwords or Telegram bot tokens never
   appear in logs.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import shutil
import time
from collections import deque
from typing import Callable, Deque, Iterable, List, NamedTuple, Optional

from utils import get_data_dir, redact_secrets

LOG_FILENAME = "monitor.log"


class LogEntry(NamedTuple):
    timestamp: str
    full_timestamp: str
    level: str  # "info" | "success" | "warning" | "error"
    category: str  # "monitor" | "login" | "result" | "notification" | "system"
    message: str
    details: str = ""


class LiveLogBuffer:
    """Thread-safe-enough (GIL-protected) ring buffer of recent log entries."""

    def __init__(self, max_entries: int = 1000) -> None:
        self._buffer: Deque[LogEntry] = deque(maxlen=max_entries)

    def push(
        self,
        level: str,
        message: str,
        category: str = "system",
        details: str = "",
        full_timestamp: Optional[str] = None,
    ) -> LogEntry:
        now_full = full_timestamp or time.strftime("%Y-%m-%d %H:%M:%S")
        short_ts = now_full.split(" ")[-1] if " " in now_full else now_full
        entry = LogEntry(
            timestamp=short_ts,
            full_timestamp=now_full,
            level=level,
            category=category,
            message=message,
            details=details,
        )
        self._buffer.append(entry)
        return entry

    def all(self) -> List[LogEntry]:
        return list(self._buffer)

    def clear(self) -> None:
        self._buffer.clear()


def build_file_logger() -> logging.Logger:
    """Rotating file logger: 1MB per file, keep 3 backups."""
    log_path = os.path.join(get_data_dir(), LOG_FILENAME)

    logger = logging.getLogger("mgmu_monitor")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    formatter = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", "%Y-%m-%d %H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


class AppLogger:
    """
    Facade combining the rotating file logger, live buffer, and secret redaction.
    """

    def __init__(self, secrets_provider: Optional[Callable[[], Iterable[str]]] = None) -> None:
        self._file_logger = build_file_logger()
        self.live = LiveLogBuffer()
        self._secrets_provider = secrets_provider
        self._load_recent_history()

    def _sanitize(self, text: str) -> str:
        if not text or self._secrets_provider is None:
            return text
        return redact_secrets(text, self._secrets_provider())

    def _load_recent_history(self, max_lines: int = 300) -> None:
        log_path = os.path.join(get_data_dir(), LOG_FILENAME)
        if not os.path.exists(log_path):
            return
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                lines = deque(f, maxlen=max_lines)
            for raw in lines:
                raw = raw.strip()
                if not raw:
                    continue
                parts = raw.split(" | ", 2)
                if len(parts) == 3:
                    ts, lvl_raw, msg = parts
                    lvl = lvl_raw.strip().lower()
                    if lvl not in ("info", "warning", "error"):
                        lvl = "info"
                    if "new result" in msg.lower() or "detected" in msg.lower():
                        lvl = "success"
                    self.live.push(lvl, msg, category="history", full_timestamp=ts.strip())
        except OSError:
            pass

    def log(self, level: str, message: str, category: str = "system", details: str = "") -> LogEntry:
        clean_msg = self._sanitize(message)
        clean_details = self._sanitize(details)
        file_line = f"[{category.upper()}] {clean_msg}"
        if clean_details:
            file_line += f" | Details: {clean_details}"

        if level == "warning":
            self._file_logger.warning(file_line)
        elif level == "error":
            self._file_logger.error(file_line)
        else:
            self._file_logger.info(file_line)

        return self.live.push(level, clean_msg, category=category, details=clean_details)

    def info(self, message: str, category: str = "system", details: str = "") -> LogEntry:
        return self.log("info", message, category=category, details=details)

    def success(self, message: str, category: str = "system", details: str = "") -> LogEntry:
        return self.log("success", message, category=category, details=details)

    def warning(self, message: str, category: str = "system", details: str = "") -> LogEntry:
        return self.log("warning", message, category=category, details=details)

    def error(self, message: str, category: str = "system", details: str = "") -> LogEntry:
        return self.log("error", message, category=category, details=details)

    def clear_logs(self) -> None:
        self.live.clear()
        log_path = os.path.join(get_data_dir(), LOG_FILENAME)
        for handler in self._file_logger.handlers:
            handler.acquire()
            try:
                if hasattr(handler, "stream") and handler.stream:
                    handler.stream.close()
                with open(log_path, "w", encoding="utf-8"):
                    pass
                if hasattr(handler, "_open"):
                    handler.stream = handler._open()  # type: ignore[attr-defined]
            except OSError:
                pass
            finally:
                handler.release()

    def export(self, destination_path: str) -> str:
        """Copy the current log file to a user-chosen location. Returns dest path."""
        src = os.path.join(get_data_dir(), LOG_FILENAME)
        if os.path.exists(src):
            shutil.copyfile(src, destination_path)
        else:
            with open(destination_path, "w", encoding="utf-8") as f:
                for entry in self.live.all():
                    f.write(f"{entry.full_timestamp} | {entry.level.upper():<8} | {entry.message}\n")
        return destination_path
