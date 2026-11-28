"""
app.py

Entry point for MGMU Result Monitor Pro.
Ensures only one instance runs at a time, then launches the PySide6 GUI.
Supports `--minimized` (used by "Start With Windows") to launch directly
into the system tray.
"""

from __future__ import annotations

import faulthandler
import logging
import os
import sys
import threading
import traceback

from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QMessageBox

from utils import APP_TITLE, SingleInstanceLock, get_data_dir

_FAULT_LOG_HANDLE = None


def _crash_log_path() -> str:
    return os.path.join(get_data_dir(), "crash.log")


def _write_crash_line(text: str) -> None:
    try:
        import time

        path = _crash_log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8", errors="replace") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
    except OSError:
        pass


def _install_exception_hooks() -> None:
    """Install faulthandler, sys/threading excepthooks, and Qt message handler."""
    global _FAULT_LOG_HANDLE
    log = logging.getLogger("mgmu_monitor")

    try:
        _FAULT_LOG_HANDLE = open(_crash_log_path(), "a", encoding="utf-8", errors="replace")
        faulthandler.enable(file=_FAULT_LOG_HANDLE, all_threads=True)
    except OSError:
        pass

    def _sys_hook(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _write_crash_line(f"UNHANDLED MAIN EXCEPTION:\n{tb_str}")
        log.error("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))

    def _thread_hook(args: threading.ExceptHookArgs) -> None:
        tname = args.thread.name if args.thread else "unknown"
        tb_str = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        _write_crash_line(f"UNHANDLED THREAD EXCEPTION ({tname}):\n{tb_str}")
        log.error(
            "Unhandled thread exception in %s",
            tname,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    def _qt_msg_handler(mode: QtMsgType, _context, message: str) -> None:
        if mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            _write_crash_line(f"QT {mode.name}: {message}")

    sys.excepthook = _sys_hook
    threading.excepthook = _thread_hook
    qInstallMessageHandler(_qt_msg_handler)


def main() -> None:
    _install_exception_hooks()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    lock = SingleInstanceLock()
    if not lock.acquire():
        QMessageBox.warning(
            None,
            APP_TITLE,
            f"{APP_TITLE} is already running.\nCheck your system tray.",
        )
        sys.exit(0)

    from gui import MainWindow

    start_minimized = "--minimized" in sys.argv
    window = MainWindow(start_minimized=start_minimized)
    try:
        sys.exit(app.exec())
    finally:
        lock.release()


if __name__ == "__main__":
    main()
