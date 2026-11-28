# MGMU Result Monitor Pro

A modern, open-source Windows desktop application that automatically monitors the **MGMU ERP Result Portal** (`https://erp.mgmu.ac.in/login.htm`) and alerts you the instant a new exam result is published.

> **Disclaimer:** This is an **unofficial, student-built open-source application** and is **not affiliated with, endorsed by, or officially supported by MGM University (MGMU)**. Use it responsibly.

---

## Features

- **Modern Windows Desktop UI (PySide6)** with Dark and Light themes.
- **Secure Credential Management**: Stores your ERP username/password and Telegram Bot Token in **Windows Credential Manager** (`keyring`) — never in plaintext files.
- **Remember Me Control**: Choose whether to save credentials securely on your Windows account or keep them in memory for the current session only.
- **Live Monitoring Dashboard**: Shows Monitoring Status, ERP Connection Status, Last Check, Next Scheduled Check countdown, Current Results, and Recent Activity.
- **Instant Alerts**: Windows desktop notifications, controllable alarm sound (Stop / Snooze 5m), taskbar flash, in-app popup, and **Telegram Bot notifications**.
- **Logs & History**: Searchable, filterable monitoring history with export and secret redaction.
- **System Tray & Windows Startup**: Minimize to tray, Check Now / Start / Stop from tray, single-instance lock, and optional "Start with Windows".
- **Resilient Recovery**: Handles temporary internet outages, slow page loads, and expired sessions automatically.

---

## Download & Install (For Students)

No Python or technical setup required:

1. Go to **GitHub → Releases**.
2. Download the latest **Windows Installer** (`MGMU-Result-Monitor-Pro-Setup-v2.0.0.exe`) or the **Portable EXE** (`MGMU Result Monitor Pro Portable.exe`).
3. Run the installer (no administrator privileges required) and open **MGMU Result Monitor Pro**.
4. Enter your own MGMU ERP username and password on the welcome screen, optionally configure Telegram notifications in **Settings**, and click **Start Monitoring**.

---

## Privacy, Security & Responsible Use

- Your ERP credentials are stored **only locally on your Windows computer** in Windows Credential Manager (or in RAM only if *Remember Me* is unchecked).
- Credentials are **never** transmitted anywhere except directly to the official MGMU ERP login page (`https://erp.mgmu.ac.in/login.htm`).
- Logs, settings, and per-account result baselines (`known_results_<hash>.txt`) are stored in `%LOCALAPPDATA%\MGMU Result Monitor Pro\` and automatically redact passwords and tokens.
- **Responsible Monitoring**: The default check interval is **30 seconds** (enforced minimum **15 seconds**). Please use a reasonable interval (e.g., 30–120 seconds) so you do not place unnecessary load on the university's ERP servers.

---

## Telegram Notification Setup (Optional)

1. Open Telegram and message `@BotFather` with `/newbot` to create a bot and copy the **Bot Token**.
2. Message your new bot once, then get your **Chat ID** (e.g. via `@userinfobot`).
3. In **MGMU Result Monitor Pro → Settings → Telegram Notifications**:
   - Enable **Telegram notifications**
   - Paste your **Bot Token** and **Chat ID**
   - Click **Test Telegram Notification** and then **Save Settings**.

---

## Project Structure

```text
├── .gitignore
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
└── mgmu_pro/
    ├── app.py                  # Entry point & single-instance lock
    ├── gui.py                  # Main PySide6 window & event loop
    ├── dashboard.py            # Dashboard view
    ├── logs_page.py            # Searchable Logs & History view
    ├── settings_window.py      # Settings & credential management view
    ├── onboarding_dialog.py    # First-launch ERP login setup
    ├── monitor.py              # Selenium ERP monitor & tiered recovery
    ├── credentials.py          # Windows Credential Manager wrapper (keyring)
    ├── config.py               # Non-secret user preferences
    ├── logger.py               # Rotating file logger + secret redaction
    ├── alerts.py               # Desktop notifications, alarm, popup
    ├── telegram_notifier.py    # Telegram Bot API client
    ├── tray.py                 # QSystemTrayIcon + Start with Windows
    ├── theme.py                # Dark & Light QSS stylesheets
    ├── utils.py                # Path helpers & single-instance lock
    ├── build.py                # PyInstaller build script
    ├── installer.iss           # Inno Setup installer script
    ├── requirements.txt
    └── assets/
        └── icon.ico
```

---

## Developer Setup (Run from Source)

### Prerequisites
- Windows 10/11
- Python 3.10+
- Google Chrome installed

### Steps
```bash
git clone https://github.com/<your-username>/mgmu-result-monitor-pro.git
cd mgmu-result-monitor-pro/mgmu_pro
pip install -r requirements.txt
python app.py
```

---

## Building the Windows EXE & Installer

1. Build the folder distribution (for installer):
   ```bash
   cd mgmu_pro
   python build.py
   ```
   Output: `mgmu_pro/dist/MGMU Result Monitor Pro/MGMU Result Monitor Pro.exe`

2. Build the standalone portable EXE:
   ```bash
   python build.py --portable
   ```
   Output: `mgmu_pro/dist/MGMU Result Monitor Pro Portable.exe`

3. Build the Windows Installer (requires [Inno Setup 6](https://jrsoftware.org/isinfo.php)):
   Open `mgmu_pro/installer.iss` in Inno Setup Compiler and click **Compile**, or run:
   ```bash
   iscc mgmu_pro\installer.iss
   ```

---

## Troubleshooting

- **ChromeDriver / Chrome errors**: Ensure Google Chrome is installed and up to date; `webdriver-manager` downloads the matching ChromeDriver automatically.
- **Login failed**: Use **Settings → Test ERP Login** to verify your username and password on `https://erp.mgmu.ac.in/login.htm`.
- **Telegram test fails**: Verify you have sent at least one `/start` message to your bot and that your Chat ID is correct.

---

## License

Licensed under the [MIT License](LICENSE).
