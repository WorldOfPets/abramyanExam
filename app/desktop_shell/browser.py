"""Browser discovery and kiosk launch helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import psutil


@dataclass(frozen=True)
class BrowserChoice:
    path: Path
    kind: str  # "chromium" or "firefox"


CHROMIUM_NAMES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "microsoft-edge",
    "microsoft-edge-stable",
    "brave-browser",
)


def _windows_candidates() -> list[Path]:
    roots = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")),
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))),
    ]
    relative = [
        ("Microsoft", "Edge", "Application", "msedge.exe"),
        ("Google", "Chrome", "Application", "chrome.exe"),
        ("BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
        ("Chromium", "Application", "chrome.exe"),
    ]
    result = []
    for root in roots:
        for parts in relative:
            result.append(root.joinpath(*parts))
    result.append(Path(r"C:\Program Files\Mozilla Firefox\firefox.exe"))
    return result


def _is_windows() -> bool:
    return os.name == "nt"


def _is_macos() -> bool:
    return sys.platform == "darwin"


def _mac_candidates() -> list[Path]:
    roots = (Path("/Applications"), Path.home() / "Applications")
    bundles = (
        ("Google Chrome.app", "Google Chrome"),
        ("Chromium.app", "Chromium"),
        ("Microsoft Edge.app", "Microsoft Edge"),
        ("Brave Browser.app", "Brave Browser"),
        ("Firefox.app", "firefox"),
    )
    result = []
    for bundle, executable in bundles:
        for root in roots:
            result.append(root / bundle / "Contents" / "MacOS" / executable)
    return result


def _choice(path: Path) -> BrowserChoice:
    path = path.expanduser().resolve()
    return BrowserChoice(
        path, "firefox" if "firefox" in path.name.lower() else "chromium"
    )


def detect_browser(override: str = "") -> BrowserChoice | None:
    if override:
        path = Path(override).expanduser()
        if path.is_file():
            return _choice(path)
        found = shutil.which(override)
        if found:
            return _choice(Path(found))
        return None

    if _is_windows():
        for path in _windows_candidates():
            if path.is_file():
                return _choice(path)
        return None

    if _is_macos():
        for path in _mac_candidates():
            if path.is_file() and os.access(path, os.X_OK):
                return _choice(path)

    for name in CHROMIUM_NAMES:
        found = shutil.which(name)
        if found:
            return _choice(Path(found))
    found = shutil.which("firefox")
    if found:
        return _choice(Path(found))
    return None


def launch_browser(
    choice: BrowserChoice,
    url: str,
    profile_dir: Path,
    *,
    kiosk: bool = True,
) -> subprocess.Popen[bytes]:
    profile_dir.mkdir(parents=True, exist_ok=True)
    if choice.kind == "firefox":
        args = [
            str(choice.path),
            "--new-instance",
            "--no-remote",
            "--profile",
            str(profile_dir),
            "--kiosk",
            url,
        ]
    else:
        args = [
            str(choice.path),
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--disable-extensions",
            "--disable-default-apps",
            "--disable-component-update",
            "--disable-background-networking",
            "--disable-session-crashed-bubble",
            "--disable-features=Translate,MediaRouter,OptimizationHints",
            "--noerrdialogs",
            "--disable-pinch",
            "--overscroll-history-navigation=0",
            "--block-new-web-contents",
        ]
        if os.name != "nt":
            args.append("--password-store=basic")
        if kiosk:
            args.extend(["--kiosk", url])
        else:
            args.extend([f"--app={url}", "--start-fullscreen"])

    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creationflags,
        cwd=str(profile_dir),
    )


def process_ids(pid: int) -> set[int]:
    ids = {pid}
    try:
        process = psutil.Process(pid)
        ids.update(child.pid for child in process.children(recursive=True))
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return ids


def _identities(pid: int) -> dict[int, float]:
    result: dict[int, float] = {}
    try:
        root = psutil.Process(pid)
        for item in [root, *root.children(recursive=True)]:
            try:
                result[item.pid] = item.create_time()
            except psutil.Error:
                continue
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return result


def terminate_browser(process: subprocess.Popen[bytes], timeout: float = 6.0) -> None:
    if process.poll() is not None:
        return
    identities = _identities(process.pid)
    try:
        process.terminate()
    except OSError:
        pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        time.sleep(0.1)
    identities.update(_identities(process.pid))
    for pid, created in identities.items():
        try:
            proc = psutil.Process(pid)
            if abs(proc.create_time() - created) > 0.01:
                continue
            proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass
