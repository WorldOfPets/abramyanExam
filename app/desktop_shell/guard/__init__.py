"""Native proctoring guards for the desktop kiosk shell."""

from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Callable
from concurrent.futures import Future
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.desktop_shell.guard.reporter import Reporter

LOGGER = logging.getLogger(__name__)

# A stalled native monitor can remain alive while the browser is responsive.
GUARD_TIMEOUT = 5.0


def covers_monitor(
    window: tuple[int, int, int, int], monitor: tuple[int, int, int, int],
) -> bool:
    """Compare left/top/right/bottom in one coordinate system, including negative origins."""
    x, y, right, bottom = window
    mx, my, mr, mb = monitor
    # Allow for invisible borders. A large window displaced off screen must
    # still actually cover the monitor, not just match its width and height.
    return (
        x < right and y < bottom and mx < mr and my < mb
        and x <= mx + 12 and y <= my + 12 and right >= mr - 12 and bottom >= mb - 12
    )


class WindowChecks:
    """Request a fresh observation from the thread that owns the OS event queue."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: dict[int, Future[str | None]] = {}
        self._sequence = 0
        self._closed = False

    def request(self, wake: Callable[[int], bool] | None = None) -> str | None:
        with self._lock:
            if self._closed:
                return "guard_lost"
            self._sequence += 1
            number = self._sequence
            answer: Future[str | None] = Future()
            self._pending[number] = answer
        try:
            if wake is not None and not wake(number):
                return "guard_lost"
            return answer.result(timeout=GUARD_TIMEOUT)
        except TimeoutError:
            return "guard_lost"
        finally:
            with self._lock:
                self._pending.pop(number, None)

    def pending(self) -> int:
        with self._lock:
            return self._sequence if self._pending else 0

    def complete(self, number: int, reason: str | None) -> None:
        # A request made while a sample was in progress needs a later sample.
        with self._lock:
            for key in tuple(self._pending):
                if key <= number:
                    self._pending.pop(key).set_result("guard_lost" if self._closed else reason)

    def close(self) -> None:
        with self._lock:
            self._closed = True
        self.complete(self._sequence, "guard_lost")


def capability() -> str:
    """Return ``hard``, ``focus`` or ``off`` for the current session."""
    if os.name == "nt":
        return "hard"
    if sys.platform.startswith("linux"):
        if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or os.environ.get(
            "WAYLAND_DISPLAY"
        ):
            return "focus"
        try:
            import Xlib.display  # noqa: F401
        except Exception:  # noqa: BLE001
            return "focus"
        if not os.environ.get("DISPLAY"):
            return "focus"
        return "hard"
    return "focus"


def notice(level: str) -> str:
    if level == "hard":
        return "Аппаратная блокировка клавиатуры и указателя активна."
    if level == "off":
        return "Аппаратная защита отключена в режиме отладки."
    return (
        "Аппаратная блокировка клавиш недоступна в этой сессии (Wayland или нет X11). "
        "Alt+Tab и потеря фокуса приводят к бану, но не блокируются на уровне ОС."
    )


class BaseGuard:
    level = "focus"

    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def wait_for_window(self, timeout: float = 20.0) -> bool:
        return True

    def window_alive(self) -> bool:
        return True

    def confirm_window(self) -> str | None:
        return "guard_lost" if self.level == "hard" else None


class NullGuard(BaseGuard):
    level = "off"

    def start(self) -> None:
        LOGGER.warning("native guard disabled (--no-guard)")

    def stop(self) -> None:
        return


class FallbackGuard(BaseGuard):
    level = "focus"

    def __init__(self, browser_pid: int) -> None:
        self.browser_pid = browser_pid

    def start(self) -> None:
        LOGGER.warning(
            "native keyboard/pointer grab unavailable; relying on focus-loss bans"
        )

    def stop(self) -> None:
        return


def create_guard(
    browser_pid: int,
    reporter: Reporter,
    *,
    enabled: bool = True,
    logger: logging.Logger | None = None,
) -> BaseGuard:
    logger = logger or LOGGER
    if not enabled:
        return NullGuard()
    level = capability()
    if os.name == "nt":
        from app.desktop_shell.guard.windows import WindowsGuard

        return WindowsGuard(browser_pid, reporter, logger=logger)
    if sys.platform.startswith("linux") and level == "hard":
        from app.desktop_shell.guard.x11 import X11Guard

        return X11Guard(browser_pid, reporter, logger=logger)
    return FallbackGuard(browser_pid)


__all__ = [
    "BaseGuard",
    "FallbackGuard",
    "NullGuard",
    "WindowChecks",
    "capability",
    "covers_monitor",
    "create_guard",
    "notice",
]
