"""
build.py

PyInstaller build script for MGMU Result Monitor Pro.

Usage:
    python build.py              # Builds --onedir distribution (used by Inno Setup installer)
    python build.py --portable   # Builds --onefile standalone portable EXE
"""

from __future__ import annotations

import sys

import PyInstaller.__main__


def build(portable: bool = False) -> None:
    name = "MGMU Result Monitor Pro Portable" if portable else "MGMU Result Monitor Pro"
    mode_flag = "--onefile" if portable else "--onedir"

    args = [
        "app.py",
        f"--name={name}",
        "--windowed",
        mode_flag,
        "--icon=assets/icon.ico",
        "--add-data=assets;assets",
        "--collect-all=selenium",
        "--collect-all=webdriver_manager",
        "--collect-all=trio",
        "--collect-all=trio_websocket",
        "--collect-all=websocket",
        "--collect-all=plyer",
        "--collect-all=keyring",
        "--hidden-import=keyring.backends.Windows",
        "--noconfirm",
        "--clean",
    ]
    PyInstaller.__main__.run(args)


if __name__ == "__main__":
    build(portable="--portable" in sys.argv)
