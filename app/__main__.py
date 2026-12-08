"""``python -m app`` entry point for the desktop kiosk shell."""

from __future__ import annotations

import multiprocessing

from app.desktop_shell.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
