"""Command line entry point for the desktop kiosk shell."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from dataclasses import replace
from pathlib import Path

from app.config import Settings
from app.desktop_shell.platform_ui import show_error

LOGGER = logging.getLogger("abramyan_exam")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abramyan-exam",
        description="Экзамен по программированию в защищённом настольном окне.",
    )
    parser.add_argument("--web", action="store_true", help="запустить обычную веб-версию")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="не открывать браузер в веб-режиме",
    )
    parser.add_argument(
        "--no-guard",
        action="store_true",
        help="отключить нативную блокировку клавиатуры (отладка)",
    )
    parser.add_argument("--browser", default="", help="путь к исполняемому файлу Chromium")
    parser.add_argument("--port", type=int, default=None, help="порт локального сервера")
    parser.add_argument("--data-dir", type=Path, default=None, help="каталог данных")
    parser.add_argument("--self-test", action="store_true", help="проверить окружение")
    parser.add_argument("--version", action="store_true", help="показать версию")
    return parser


class _NullWriter:
    encoding = "utf-8"

    def write(self, text: str) -> int:
        return len(text)

    def flush(self) -> None:
        return

    def isatty(self) -> bool:
        return False


def _ensure_streams() -> None:
    """PyInstaller --windowed can leave stdout/stderr as None."""
    if sys.stdout is None:
        sys.stdout = _NullWriter()  # type: ignore[assignment]
    if sys.stderr is None:
        sys.stderr = _NullWriter()  # type: ignore[assignment]


def _setup_logging(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    file_handler = logging.FileHandler(data_dir / "desktop.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root.addHandler(stream_handler)


def _settings(args: argparse.Namespace) -> Settings:
    if args.data_dir is not None:
        data_dir = args.data_dir.expanduser().resolve()
        data_dir.mkdir(parents=True, exist_ok=True)
        # Settings.from_env reads the data directory before it derives the
        # teacher token, so pass the override through the environment.
        os.environ["EXAM_DATA_DIR"] = str(data_dir)
    settings = Settings.from_env()
    updates: dict[str, object] = {}
    if args.port is not None:
        updates["port"] = args.port
    elif not args.web:
        updates["port"] = 0
    if args.browser:
        updates["browser"] = args.browser
    return replace(settings, **updates)


def self_test(settings: Settings) -> int:
    from app.desktop_shell.browser import detect_browser
    from app.desktop_shell.guard import capability
    from app.tasks import exam_catalog

    print("abramyan-exam self-test")
    print(f"  data:      {settings.data_dir}")
    print(f"  python:    {sys.version.split()[0]}")
    print(f"  guard:     {capability()}")
    browser = detect_browser(settings.browser)
    print(f"  Chromium:  {browser.path if browser else 'NOT FOUND'}")
    for exam in exam_catalog():
        counts = ", ".join(
            f"{section['title']}={section['task_count']}" for section in exam["sections"]
        )
        print(f"  exam {exam['id']}: {exam['task_count']} tasks ({counts})")
    return 0 if browser else 1


def main(argv: list[str] | None = None) -> int:
    _ensure_streams()
    parser = _parser()
    args = parser.parse_args(argv)
    if args.version:
        print("abramyan-exam 1.7.2")
        return 0
    settings = _settings(args)
    _setup_logging(settings.data_dir)

    if args.self_test:
        return self_test(settings)

    from app.desktop_shell.launcher import run_desktop, run_web

    try:
        if args.web:
            return run_web(settings, open_browser=not args.no_browser)
        return run_desktop(settings, guard_enabled=not args.no_guard)
    except Exception as exc:
        LOGGER.exception("desktop startup failed")
        show_error(
            "Экзамен не запустился",
            f"{exc}\n\nПодробности: {settings.data_dir / 'desktop.log'}",
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
