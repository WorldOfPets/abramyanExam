"""Desktop shell: local server + kiosk browser + native proctoring guard."""

from __future__ import annotations

import logging
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

import uvicorn

from app.config import Settings
from app.db import now
from app.desktop_shell.browser import (
    detect_browser,
    launch_browser,
    open_web_browser,
    terminate_browser,
)
from app.desktop_shell.guard import (
    BaseGuard,
    capability,
    create_guard,
)
from app.desktop_shell.guard.reporter import Reporter
from app.desktop_shell.platform_ui import show_error
from app.desktop_shell.win_job import attach_kill_job, close_job
from app.main import create_app

LOGGER = logging.getLogger(__name__)


@dataclass
class ServerHandle:
    server: uvicorn.Server
    thread: threading.Thread
    application: object


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_health(base_url: str, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while time.monotonic() < deadline:
        try:
            with opener.open(f"{base_url}/health", timeout=1.0) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.15)
    return False


def _wait_for_kiosk_launch(
    handle: ServerHandle, browser: subprocess.Popen[bytes], timeout: float = 25.0,
) -> bool:
    # A Chromium process can show an empty window if its network service fails.
    # Never capture input until the server has accepted the one-use launch URL.
    deadline = time.monotonic() + timeout
    while browser.poll() is None and handle.thread.is_alive():
        if handle.application.state.kiosk_launch is None:
            return True
        if time.monotonic() >= deadline:
            break
        time.sleep(0.1)
    return False


def start_server(settings: Settings) -> ServerHandle:
    application = create_app(settings)
    config = uvicorn.Config(
        application,
        host="127.0.0.1",
        port=settings.port,
        log_level="warning",
        access_log=False,
        loop="asyncio",
        http="h11",
        ws="none",
        log_config=None,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="exam-server", daemon=True)
    thread.start()
    if not wait_for_health(f"http://127.0.0.1:{settings.port}", timeout=25):
        server.should_exit = True
        server.force_exit = True
        thread.join(timeout=3)
        raise RuntimeError("Exam server did not start")
    return ServerHandle(server=server, thread=thread, application=application)


def stop_server(handle: ServerHandle) -> None:
    handle.server.should_exit = True
    handle.thread.join(timeout=8)
    if handle.thread.is_alive():
        handle.server.force_exit = True
        handle.thread.join(timeout=3)


@contextmanager
def single_instance(data_dir: Path) -> Iterator[None]:
    """Hold an OS-level lock for the lifetime of this process.

    The lock file is never removed: flock/msvcrt releases it automatically when
    the process exits, so a stale file cannot block the next launch.
    """
    lock_path = data_dir / ".desktop.lock"
    handle = open(lock_path, "a+", encoding="ascii")  # noqa: SIM115
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write("lock\n")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise RuntimeError(
            "Приложение уже запущено. Закройте защищённое окно экзамена."
        ) from None
    try:
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        handle.close()


def _make_profile(data_dir: Path) -> Path:
    try:
        return Path(tempfile.mkdtemp(prefix="kiosk-", dir=str(data_dir)))
    except OSError:
        return Path(tempfile.mkdtemp(prefix="exam-kiosk-"))


def _cleanup_profile(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _report_exit(handle: ServerHandle, reporter: Reporter, reason: str) -> None:
    # Persist a monitor failure even when the HTTP thread itself has stopped.
    state = handle.application.state
    try:
        state.repo.report_window_violation(reason)
        state.repo.sweep(now(), state.settings.heartbeat_grace_seconds)
    except Exception:
        LOGGER.exception("could not save local proctoring event during shutdown")
        reporter.report_now(reason)


def run_desktop(settings: Settings, *, guard_enabled: bool = True) -> int:
    data_dir = settings.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    level = capability() if guard_enabled else "off"
    token = settings.desktop_token or os.urandom(24).hex()
    port = settings.port or free_port()
    desktop_settings = replace(
        settings,
        host="127.0.0.1",
        port=port,
        open_browser=False,
        desktop_mode=True,
        desktop_token=token,
        guard_enabled=guard_enabled,
        guard_level=level,
    )

    with single_instance(data_dir):
        for stale in data_dir.glob("kiosk-*"):
            if stale.is_dir():
                shutil.rmtree(stale, ignore_errors=True)
        handle: ServerHandle | None = None
        browser_process = None
        browser_job: int | None = None
        guard: BaseGuard | None = None
        profile_dir: Path | None = None
        reporter = Reporter(f"http://127.0.0.1:{port}", token)
        exit_reason = "requested"
        try:
            handle = start_server(desktop_settings)
            handle.application.state.repo.close_interrupted_kiosks()
            reporter.local_report = handle.application.state.report_window_violation
            reporter.local_conceal = handle.application.state.conceal_exam
            if reporter.status() is None:
                LOGGER.warning("desktop token check failed; bans may be rejected")
            choice = detect_browser(desktop_settings.browser)
            if choice is None:
                show_error(
                    "Не найден браузер",
                    "Установите Google Chrome, Microsoft Edge, Chromium или Firefox. "
                    "На Windows Edge уже установлен; на Linux используйте пакет "
                    "chromium или google-chrome; на macOS установите Chrome, "
                    "Chromium, Edge, Brave или Firefox в /Applications.",
                )
                return 1

            profile_dir = _make_profile(data_dir)
            url = f"http://127.0.0.1:{port}/"
            LOGGER.info("launching %s in kiosk mode: %s", choice.path, url)
            browser_process = launch_browser(
                choice, f"{url}kiosk/{handle.application.state.kiosk_launch}",
                profile_dir, kiosk=desktop_settings.kiosk,
            )
            browser_job = attach_kill_job(browser_process.pid)
            if not _wait_for_kiosk_launch(handle, browser_process):
                show_error(
                    "Chromium не открыл экзамен",
                    "Сервер не получил запрос на запуск киоска. Проверьте "
                    "установку Chromium и доступ к файлам браузера. "
                    "Попытка не начата.",
                )
                return 1

            guard = create_guard(
                browser_process.pid,
                reporter,
                enabled=guard_enabled,
                logger=LOGGER,
            )
            # A failed native guard must never silently downgrade an exam.
            if level == "hard" and guard.level != "hard":
                raise RuntimeError("Не удалось включить контроль окна экзамена")
            guard.start()

            if not guard.wait_for_window(20):
                guard.stop()
                guard = None
                show_error(
                    "Окно экзамена не появилось",
                    "Браузер запущен, но защищённое окно не найдено. "
                    "Проверьте лог приложения.",
                )
                return 1

            LOGGER.info("desktop guard level: %s", guard.level)
            handle.application.state.guard_level = guard.level
            handle.application.state.confirm_window = guard.confirm_window
            handle.application.state.guard_ready.set()
            while True:
                if handle.application.state.desktop_exit.is_set():
                    exit_reason = "requested"
                    break
                if browser_process.poll() is not None:
                    exit_reason = "browser_closed"
                    break
                if not handle.thread.is_alive():
                    exit_reason = "server_stopped"
                    break
                if guard is not None and not guard.window_alive():
                    exit_reason = "window_lost"
                    break
                time.sleep(0.25)
        except KeyboardInterrupt:
            exit_reason = "interrupted"
        except Exception:
            LOGGER.exception("desktop shell crashed")
            exit_reason = "crash"
            if guard is not None:
                guard.stop()
                guard = None
            show_error(
                "Ошибка приложения",
                "Не удалось запустить защищённое окно экзамена. "
                "Подробности записаны в desktop.log рядом с данными экзамена.",
            )
        finally:
            if handle is not None:
                handle.application.state.guard_ready.clear()
            if guard is not None:
                try:
                    guard.stop()
                except Exception:
                    LOGGER.exception("guard stop failed")
            if handle is not None and exit_reason != "requested":
                reason = {
                    "window_lost": "window_closed",
                    "browser_closed": "browser_closed",
                    "server_stopped": "guard_lost",
                }.get(exit_reason, "kiosk_exit")
                _report_exit(handle, reporter, reason)
            if browser_process is not None:
                terminate_browser(browser_process)
            close_job(browser_job)
            if handle is not None:
                stop_server(handle)
            if profile_dir is not None:
                _cleanup_profile(profile_dir)
        return 0 if exit_reason in {"requested", "browser_closed", "interrupted"} else 1


def run_web(settings: Settings, *, open_browser: bool = True) -> int:
    port = settings.port or free_port()
    web_settings = replace(
        settings,
        host="127.0.0.1",
        port=port,
        open_browser=False,
        desktop_mode=False,
    )
    handle = start_server(web_settings)
    url = f"http://127.0.0.1:{port}/"
    print(f"Экзамен:       {url}")
    print(
        "Преподаватель: "
        f"{url}teacher?token={web_settings.teacher_token}"
    )
    print(f"Данные:        {web_settings.data_dir}")
    if open_browser:
        open_web_browser(url, settings.browser)
    try:
        while handle.thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop_server(handle)
    return 0


__all__ = [
    "ServerHandle",
    "free_port",
    "run_desktop",
    "run_web",
    "single_instance",
    "start_server",
    "stop_server",
]
