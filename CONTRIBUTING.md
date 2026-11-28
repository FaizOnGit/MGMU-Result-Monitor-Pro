# Contributing to MGMU Result Monitor Pro

Thank you for your interest in contributing!

## Security & Privacy Rules
- **Never** commit personal ERP credentials, Telegram bot tokens, chat IDs, or personal log files.
- **Never** add plaintext credential storage; use `credentials.py` (Windows Credential Manager via `keyring`).
- **Never** log passwords, tokens, or authentication headers.

## Development Setup
1. Clone the repository.
2. Create a virtual environment and install dependencies:
   ```bash
   cd mgmu_pro
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python app.py
   ```

## Pull Request Checklist
- Keep functions modular and well-documented.
- Test both Dark and Light themes if modifying UI files.
- Ensure `python build.py` succeeds without missing imports.
