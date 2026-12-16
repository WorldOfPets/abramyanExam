"""Report kiosk events directly to the local server with an HTTP fallback."""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

LOGGER = logging.getLogger(__name__)


class Reporter:
    def __init__(self, base_url: str, token: str, timeout: float = 3.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.local_report: Callable[[str], None] | None = None
        self.local_conceal: Callable[[], None] | None = None
        self._lock = threading.Lock()
        self._last: dict[str, float] = {}
        # A localhost guard must never be routed through an HTTP proxy from
        # the exam machine's environment.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Desktop-Token": self.token,
        }

    def conceal(self) -> None:
        """Ask the local page to cover its contents without invalidating the exam."""
        if self.local_conceal is not None:
            self.local_conceal()

    def report(self, reason: str, debounce: float = 1.5) -> None:
        if self.local_report is not None:
            self.local_report(reason)
            return
        now = time.monotonic()
        with self._lock:
            previous = self._last.get(reason, 0.0)
            if now - previous < debounce:
                return
            self._last[reason] = now
        thread = threading.Thread(
            target=self._post_violation, args=(reason,), daemon=True
        )
        thread.start()

    def report_now(self, reason: str) -> bool:
        """Synchronous report for shutdown paths that must not be cut off."""
        with self._lock:
            self._last[reason] = time.monotonic()
        return self._post_violation(reason)

    def _post_violation(self, reason: str) -> bool:
        payload = json.dumps({"reason": reason}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/desktop/violation",
            data=payload,
            headers=self._headers(),
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                response.read()
                return 200 <= response.status < 300
        except urllib.error.HTTPError as exc:
            LOGGER.warning("exam server rejected violation %s: HTTP %s", reason, exc.code)
        except (urllib.error.URLError, OSError):
            LOGGER.warning("could not report %s to the exam server", reason)
        with self._lock:
            self._last.pop(reason, None)
        return False

    def status(self) -> dict[str, Any] | None:
        request = urllib.request.Request(
            f"{self.base_url}/api/desktop/status",
            headers=self._headers(),
            method="GET",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError):
            return None
