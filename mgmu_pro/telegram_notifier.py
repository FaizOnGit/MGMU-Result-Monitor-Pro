"""
telegram_notifier.py

Sends result notifications via the Telegram Bot API.
Bot tokens are treated as sensitive secrets and are never logged or exposed
in error messages.
"""

from __future__ import annotations

from typing import List, Tuple

import requests

from utils import redact_secrets

TELEGRAM_API_BASE = "https://api.telegram.org"


def format_result_alert(results: List[str]) -> str:
    """Format a clean Telegram message for newly detected results."""
    lines = ["🎓 *MGMU Result Alert!*", "", "New result(s) detected on the ERP portal:"]
    for item in results:
        lines.append(f"• {item}")
    lines.extend(["", "🔗 https://erp.mgmu.ac.in/login.htm"])
    return "\n".join(lines)


def send_telegram_message(token: str, chat_id: str, text: str, timeout: int = 10) -> Tuple[bool, str]:
    """
    Send a Telegram message using Bot API.
    Returns (success, status_message) with any token redacted.
    """
    token = (token or "").strip()
    chat_id = (chat_id or "").strip()

    if not token or not chat_id:
        return False, "Telegram Bot Token and Chat ID are both required."

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }

    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        if resp.status_code == 200:
            return True, "Telegram notification sent successfully."
        if resp.status_code == 401:
            return False, "Invalid Telegram Bot Token (401 Unauthorized)."
        if resp.status_code == 400:
            data = {}
            try:
                data = resp.json()
            except Exception:  # noqa: BLE001
                pass
            desc = data.get("description", "Bad Request")
            return False, f"Telegram rejected the request: {redact_secrets(str(desc), [token])}"
        return False, f"Telegram API returned HTTP {resp.status_code}."
    except requests.Timeout:
        return False, "Telegram request timed out. Check your internet connection."
    except requests.ConnectionError:
        return False, "Could not reach Telegram servers. Check your internet connection."
    except Exception as exc:  # noqa: BLE001
        return False, f"Telegram error: {redact_secrets(str(exc), [token])}"
