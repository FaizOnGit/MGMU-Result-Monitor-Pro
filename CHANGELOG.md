# Changelog

## v2.0.0 — 2026-11-28
### Added
- Modern PySide6 desktop GUI with Dark and Light themes and sidebar navigation.
- First-launch Onboarding dialog with masked password and "Remember my credentials securely on this computer".
- Secure credential storage via Windows Credential Manager (`keyring`) for ERP credentials and Telegram Bot Token.
- Telegram Bot notification support with Test Notification button.
- Dedicated Logs & Monitoring History page with search, level filter, detail view, clear, and export.
- Controllable AlarmController with Stop Alarm and 5-minute Snooze.
- "Check Now" immediate check trigger, Next Scheduled Check countdown, and ERP connection status badge.
- Automatic monitoring on startup option.
- Portable `--onefile` build mode in `build.py` and Inno Setup installer script (`installer.iss`).

### Changed
- Migrated mutable user data (`config.json`, `known_results.txt`, `monitor.log`) to `%LOCALAPPDATA%\MGMU Result Monitor Pro`.
- Replaced plaintext credential storage in `config.json` with Windows Credential Manager.
- Replaced CustomTkinter + pystray with native PySide6 + `QSystemTrayIcon`.
