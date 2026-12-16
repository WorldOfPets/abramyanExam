"""Discover and launch Chromium without changing the system browser."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import psutil

from app.desktop_shell.guard import x11_session


@dataclass(frozen=True)
class BrowserChoice:
    path: Path
    kind: str = "chromium"


def _browser_env() -> dict[str, str]:
    env = os.environ.copy()
    # The frozen application's private libraries are incompatible with some
    # system Chromium builds. Restore the original search path for this child.
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", "")
        if original:
            env["LD_LIBRARY_PATH"] = original
        else:
            env.pop("LD_LIBRARY_PATH", None)
    return env


def _windows_product(path: Path) -> str:
    """Check the executable's product name without launching a GUI process."""
    import ctypes
    from ctypes import wintypes

    version = ctypes.WinDLL("version")
    size = version.GetFileVersionInfoSizeW
    size.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    size.restype = wintypes.DWORD
    read = version.GetFileVersionInfoW
    read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    read.restype = wintypes.BOOL
    query = version.VerQueryValueW
    query.argtypes = [
        ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.UINT),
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
        explicit = Path(override).expanduser()
        found = str(explicit) if explicit.is_file() else shutil.which(override)
        if not found:
            return None
        candidates = (Path(found),)
    else:
        candidates = _candidates()
    for path in candidates:
        # Keep the symlink name so distro wrappers receive the correct argv[0].
        path = path.absolute()
        if _is_chromium(path):
            return BrowserChoice(path)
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
    if choice.kind != "chromium":
        raise ValueError("Для экзамена требуется Chromium")
    profile_dir.mkdir(parents=True, exist_ok=True)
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
        "--disable-background-mode",
        "--disable-session-crashed-bubble",
        "--disable-features=Translate,MediaRouter,OptimizationHints",
        "--noerrdialogs",
        "--disable-pinch",
        "--overscroll-history-navigation=0",
        "--block-new-web-contents",
    ]
    if os.name != "nt":
        args.append("--password-store=basic")
        if x11_session():
            args.append("--ozone-platform=x11")
    if kiosk:
        args.extend(["--kiosk", url])
    else:
        args.extend([f"--app={url}", "--start-fullscreen"])

    return subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_browser_env(),
        close_fds=True,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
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
