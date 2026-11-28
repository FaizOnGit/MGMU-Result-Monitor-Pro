"""
monitor.py

The automation engine. Preserves the working MGMU ERP Selenium logic:
    - _login_and_open(): log into ERP, open Student View, open Result page
    - _read_dropdown(): read the #cmbExam dropdown options via regex on outerHTML
    - Tiered recovery: refresh -> retry read -> full re-login (last resort)

Enhancements for desktop reliability:
    - Runs on a background thread (MonitorEngine extends threading.Thread)
    - Emits structured MonitorEvent objects onto a queue.Queue
    - Supports Check Now (interrupts wait immediately), Pause/Resume, and clean Stop
    - Distinguishes invalid credentials from transient network/ERP failures
    - Uses bounded exponential backoff on consecutive failures (no tight infinite loops)
    - Never logs or exposes credentials in errors
    - Provides test_erp_login() for verifying credentials from the UI
"""

from __future__ import annotations

import os
import re
import threading
import time
import webbrowser
from dataclasses import dataclass
from queue import Queue
from typing import Optional, Set, Tuple

from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    UnexpectedAlertPresentException,
    WebDriverException,
)
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

from utils import ERP_LOGIN_URL, get_known_results_path, redact_secrets

RESULT_PAGE_JS = "window.location.href='stu_autonomousStudentResult.htm';"


@dataclass
class MonitorEvent:
    """A single structured event emitted by the engine for the GUI to consume."""

    kind: str  # "log" | "status" | "erp_status" | "new_result" | "results" | "stats" | "next_check" | "error"
    level: str = "info"  # "info" | "success" | "warning" | "error"
    message: str = ""
    payload: object = None


class AutoLoginDisabledStop(Exception):
    """Raised when session expired and Auto Login is disabled."""


class InvalidCredentialsError(Exception):
    """Raised when ERP rejects the username or password."""


def _create_chrome_driver() -> webdriver.Chrome:
    """Create a Chrome WebDriver instance using webdriver-manager."""
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service)


def _perform_erp_login_and_open(
    username: str,
    password: str,
    log_cb=None,
) -> webdriver.Chrome:
    """
    Core ERP login + navigation logic (preserved from original script).
    Raises InvalidCredentialsError if login fails due to bad credentials.
    """
    if log_cb:
        log_cb("info", "Launching Chrome...")
    driver = _create_chrome_driver()

    try:
        driver.get(ERP_LOGIN_URL)
        time.sleep(2)

        driver.find_element(By.ID, "j_username").send_keys(username)
        driver.find_element(By.ID, "password-1").send_keys(password)
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        if log_cb:
            log_cb("success", "Login submitted.")

        time.sleep(5)

        # Check if we are still on the login page (invalid credentials or captcha/error)
        current_url = ""
        page_text = ""
        try:
            current_url = (driver.current_url or "").lower()
            page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
        except UnexpectedAlertPresentException as alert_exc:
            alert_text = (alert_exc.alert_text or "").lower()
            try:
                driver.switch_to.alert.dismiss()
            except Exception:  # noqa: BLE001
                pass
            if any(k in alert_text for k in ("invalid", "incorrect", "password", "username", "failed", "wrong")):
                raise InvalidCredentialsError(
                    "Login Failed — Your ERP username or password appears to be incorrect. "
                    "Please update your credentials and try again."
                ) from alert_exc
            raise RuntimeError(f"ERP portal showed an alert: {alert_exc.alert_text}") from alert_exc
        except Exception:  # noqa: BLE001
            pass

        if "login.htm" in current_url and (
            "invalid" in page_text
            or "incorrect" in page_text
            or "authentication" in page_text
            or "failed" in page_text
            or "wrong" in page_text
        ):
            raise InvalidCredentialsError(
                "Login Failed — Your ERP username or password appears to be incorrect. "
                "Please update your credentials and try again."
            )

        views = driver.find_elements(By.XPATH, "//a[contains(text(),'View')]")
        if len(views) < 3:
            if "login.htm" in current_url:
                raise InvalidCredentialsError(
                    "Login Failed — Your ERP username or password appears to be incorrect. "
                    "Please update your credentials and try again."
                )
            raise RuntimeError(
                f"Expected Student View link not found (found {len(views)} 'View' links)."
            )

        driver.execute_script("arguments[0].click();", views[2])
        if log_cb:
            log_cb("success", "Student View opened.")
        time.sleep(5)

        driver.execute_script(RESULT_PAGE_JS)
        time.sleep(15)
        if log_cb:
            log_cb("success", "Result page loaded.")

        return driver
    except Exception:
        try:
            driver.quit()
        except Exception:  # noqa: BLE001
            pass
        raise


def _read_exam_dropdown(driver: webdriver.Chrome) -> Set[str]:
    """Read the #cmbExam dropdown options via regex on outerHTML (original logic)."""
    dropdown = driver.find_element(By.ID, "cmbExam")
    html = dropdown.get_attribute("outerHTML") or ""
    options = re.findall(r">([^<>]+)</option>", html)
    return {item.strip() for item in options if item.strip() and item.strip() != "Select"}


def test_erp_login(username: str, password: str) -> Tuple[bool, str]:
    """
    One-shot credential verification for the Onboarding / Settings UI.
    Never exposes credentials in the returned message.
    """
    if not username.strip() or not password:
        return False, "Please enter both ERP username and password."

    driver: Optional[webdriver.Chrome] = None
    try:
        driver = _perform_erp_login_and_open(username.strip(), password)
        results = _read_exam_dropdown(driver)
        return True, f"Login successful! Connected to ERP ({len(results)} exam entries found)."
    except InvalidCredentialsError as exc:
        return False, str(exc)
    except NoSuchElementException:
        return False, "Logged in, but the Result dropdown could not be located. The ERP layout may have changed."
    except WebDriverException as exc:
        msg = redact_secrets(str(exc), [password, username])
        if "net::err" in msg.lower() or "err_internet" in msg.lower() or "err_name_not_resolved" in msg.lower():
            return False, "Unable to reach the MGMU ERP portal. Check your internet connection."
        return False, "Browser error while connecting to ERP. Ensure Google Chrome is installed."
    except Exception as exc:  # noqa: BLE001
        safe = redact_secrets(str(exc), [password, username])
        return False, f"Connection test failed: {safe}"
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:  # noqa: BLE001
                pass


class MonitorEngine(threading.Thread):
    """
    Background thread running the ERP monitoring loop.
    """

    def __init__(
        self,
        username: str,
        password: str,
        check_interval: int,
        event_queue: Queue,
        auto_login: bool = True,
    ) -> None:
        super().__init__(daemon=True, name="MonitorEngine")
        self.username = username
        self.password = password
        self.check_interval = max(15, int(check_interval))
        self.events = event_queue
        self.auto_login = auto_login

        self._driver: Optional[webdriver.Chrome] = None
        self._stop_flag = threading.Event()
        self._pause_flag = threading.Event()
        self._check_now_flag = threading.Event()

        self.total_checks = 0
        self.recovery_count = 0
        self.start_time = time.time()

    # ------------------------------------------------------------------
    # Public controls (called from the GUI thread)
    # ------------------------------------------------------------------

    def pause(self) -> None:
        self._pause_flag.set()
        self._emit("log", "info", "Monitoring paused.")
        self._emit("status", "info", "paused")

    def resume(self) -> None:
        self._pause_flag.clear()
        self._emit("log", "info", "Monitoring resumed.")
        self._emit("status", "info", "running")

    def check_now(self) -> None:
        """Wake up the sleep loop immediately to run a check."""
        self._check_now_flag.set()
        self._emit("log", "info", "Immediate check requested by user.")

    def update_interval(self, seconds: int) -> None:
        self.check_interval = max(15, int(seconds))

    def stop(self) -> None:
        self._stop_flag.set()
        self._check_now_flag.set()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _emit(self, kind: str, level: str, message: str, payload: object = None) -> None:
        safe_msg = redact_secrets(message, [self.password])
        self.events.put(MonitorEvent(kind=kind, level=level, message=safe_msg, payload=payload))

    def _known_results_path(self) -> str:
        return get_known_results_path(self.username)

    def _load_known(self) -> Set[str]:
        path = self._known_results_path()
        if not path or not os.path.exists(path):
            return set()
        with open(path, "r", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}

    def _save_known(self, results: Set[str]) -> None:
        path = self._known_results_path()
        if not path or not results:
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for item in sorted(results):
                f.write(item + "\n")

    def _login_and_open(self) -> webdriver.Chrome:
        return _perform_erp_login_and_open(
            self.username,
            self.password,
            log_cb=lambda lvl, msg: self._emit("log", lvl, msg),
        )

    def _read_dropdown(self, driver: webdriver.Chrome) -> Set[str]:
        return _read_exam_dropdown(driver)

    # ------------------------------------------------------------------
    # Tiered recovery: refresh -> retry read -> full re-login (last resort)
    # ------------------------------------------------------------------

    def _get_results_with_recovery(self) -> Set[str]:
        if self._driver is None:
            self._driver = self._login_and_open()

        # Tier 1: normal refresh + read.
        try:
            self._driver.refresh()
            # Wait 5 seconds for page render after refresh
            for _ in range(10):
                if self._stop_flag.is_set():
                    return set()
                time.sleep(0.5)
            return self._read_dropdown(self._driver)
        except Exception as e:  # noqa: BLE001
            self._emit("log", "warning", f"Refresh/read failed, retrying: {e}")

        # Tier 2: one retry without a full page reload.
        try:
            time.sleep(3)
            return self._read_dropdown(self._driver)
        except Exception as e:  # noqa: BLE001
            self._emit("log", "warning", f"Retry failed, falling back to full re-login: {e}")

        # Tier 3 (last resort): full teardown and re-login.
        if not self.auto_login:
            self._emit(
                "error",
                "error",
                "ERP session appears to have expired and Auto Login is disabled in Settings. "
                "Stopping monitoring.",
            )
            self._stop_flag.set()
            raise AutoLoginDisabledStop()

        self.recovery_count += 1
        self._emit("stats", "info", "recovery_count", payload=self.recovery_count)
        self._safe_quit()

        self._driver = self._login_and_open()
        self._emit("log", "success", "Recovered after re-login.")
        return self._read_dropdown(self._driver)

    # ------------------------------------------------------------------
    # Thread entry point
    # ------------------------------------------------------------------

    def run(self) -> None:  # noqa: C901
        self.start_time = time.time()
        self._emit("status", "info", "starting")
        self._emit("erp_status", "info", "Connecting...")

        # Startup with bounded retry for transient network/ERP unavailability
        max_startup_attempts = 3
        current_results: Set[str] = set()
        for attempt in range(1, max_startup_attempts + 1):
            if self._stop_flag.is_set():
                self._safe_quit()
                self._emit("status", "info", "stopped")
                self._emit("erp_status", "info", "Disconnected")
                return
            try:
                self._driver = self._login_and_open()
                current_results = self._read_dropdown(self._driver)
                break
            except InvalidCredentialsError as e:
                self._emit("erp_status", "error", "Auth Failed")
                self._emit("auth_error", "error", str(e))
                self._emit("status", "error", "auth_error")
                self._safe_quit()
                return
            except Exception as e:  # noqa: BLE001
                self._safe_quit()
                if attempt >= max_startup_attempts:
                    friendly = self._friendly_error(e)
                    self._emit("erp_status", "error", "Offline / Error")
                    self._emit("error", "error", f"Initial scan failed: {friendly}")
                    self._emit("status", "error", "error")
                    return
                wait_s = 10 * attempt
                self._emit("erp_status", "warning", "Retrying...")
                self._emit("log", "warning", f"Initial scan attempt {attempt} failed, retrying in {wait_s}s: {e}")
                for _ in range(wait_s * 2):
                    if self._stop_flag.is_set():
                        break
                    time.sleep(0.5)

        if self._stop_flag.is_set():
            self._safe_quit()
            self._emit("status", "info", "stopped")
            self._emit("erp_status", "info", "Disconnected")
            return

        self._emit("erp_status", "success", "Connected")
        self._emit("results", "info", "Initial results read.", payload=sorted(current_results))

        known_results = self._load_known()
        if not known_results:
            if current_results:
                self._save_known(current_results)
                known_results = set(current_results)
                self._emit("log", "info", f"Baseline saved ({len(known_results)} existing exam entries).")
            else:
                self._emit("log", "warning", "Initial scan returned 0 exam entries; baseline not saved yet.")
        else:
            # Also check if any new result appeared while the app was closed
            new_on_start = current_results - known_results
            if new_on_start:
                known_results.update(new_on_start)
                self._save_known(known_results)
                self._emit("new_result", "success", "New result(s) detected!", payload=sorted(new_on_start))
                self._emit("results", "info", "Results updated.", payload=sorted(known_results))

        self._emit("status", "success", "running")
        self._emit("log", "success", "Monitoring started.")

        consecutive_errors = 0
        auth_failed = False

        while not self._stop_flag.is_set():
            if self._pause_flag.is_set():
                time.sleep(0.5)
                continue

            next_ts = time.time() + self.check_interval
            self._emit("next_check", "info", "", payload=next_ts)

            # Wait for interval or immediate Check Now / Stop
            self._check_now_flag.clear()
            slept = 0.0
            while slept < self.check_interval and not self._stop_flag.is_set() and not self._check_now_flag.is_set():
                if self._pause_flag.is_set():
                    break
                time.sleep(0.5)
                slept += 0.5

            if self._stop_flag.is_set():
                break
            if self._pause_flag.is_set():
                continue

            try:
                current_results = self._get_results_with_recovery()
                if self._stop_flag.is_set():
                    break

                consecutive_errors = 0
                self._emit("erp_status", "success", "Connected")

                new_results = current_results - known_results
                if new_results:
                    known_results.update(new_results)
                    self._save_known(known_results)
                    self._emit("new_result", "success", "New result(s) detected!", payload=sorted(new_results))
                    self._emit("results", "info", "Results updated.", payload=sorted(known_results))

                self.total_checks += 1
                self._emit("stats", "info", "total_checks", payload=self.total_checks)
                self._emit("log", "info", f"Checked ({len(current_results)} exam entries).")

            except AutoLoginDisabledStop:
                self._emit("erp_status", "warning", "Session Expired")
                break

            except InvalidCredentialsError as e:
                auth_failed = True
                self._emit("erp_status", "error", "Auth Failed")
                self._emit("auth_error", "error", str(e))
                break

            except Exception as e:  # noqa: BLE001
                consecutive_errors += 1
                self._emit("erp_status", "warning", "Retrying...")
                backoff = min(60, 10 * consecutive_errors)
                friendly = self._friendly_error(e)
                self._emit(
                    "log",
                    "warning",
                    f"Check failed (attempt {consecutive_errors}), retrying in {backoff}s: {friendly}",
                )
                for _ in range(backoff * 2):
                    if self._stop_flag.is_set() or self._check_now_flag.is_set():
                        break
                    time.sleep(0.5)

        self._safe_quit()
        if auth_failed:
            self._emit("erp_status", "error", "Auth Failed")
            self._emit("status", "error", "auth_error")
        else:
            self._emit("erp_status", "info", "Disconnected")
            self._emit("status", "info", "stopped")
        self._emit("log", "info", "Monitoring stopped.")

    def _friendly_error(self, exc: Exception) -> str:
        msg = redact_secrets(str(exc), [self.password, self.username])
        low = msg.lower()
        if any(k in low for k in ("err_internet_disconnected", "err_name_not_resolved", "connectionerror", "failed to establish a new connection")):
            return "No internet connection or MGMU ERP server is unreachable."
        if isinstance(exc, TimeoutException) or "timeout" in low:
            return "MGMU ERP portal timed out. Will retry when available."
        if isinstance(exc, WebDriverException):
            return "Unable to connect to MGMU ERP via Chrome. Ensure Google Chrome is installed and online."
        return msg or "Unexpected monitoring error."

    def _safe_quit(self) -> None:
        if self._driver is not None:
            try:
                self._driver.quit()
            except Exception:  # noqa: BLE001
                pass
            self._driver = None

    def open_erp_in_browser(self) -> None:
        webbrowser.open(ERP_LOGIN_URL)

    def elapsed_seconds(self) -> float:
        return time.time() - self.start_time
