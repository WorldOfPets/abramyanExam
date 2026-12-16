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
    query.restype = wintypes.BOOL
    length = size(str(path), None)
    if not length or length > 1024 * 1024:
        return ""
    data = ctypes.create_string_buffer(length)
    if not read(str(path), 0, length, data):
        return ""
    ptr, count = ctypes.c_void_p(), wintypes.UINT()
    if not query(data, r"\VarFileInfo\Translation", ctypes.byref(ptr), ctypes.byref(count)):
        return ""
    words = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD))
    for index in range(0, count.value // 2 - 1, 2):
        language = f"{words[index]:04x}{words[index + 1]:04x}"
        field = rf"\StringFileInfo\{language}\ProductName"
        value = ctypes.c_void_p()
        chars = wintypes.UINT()
        if query(data, field, ctypes.byref(value), ctypes.byref(chars)) and value.value:
            return ctypes.wstring_at(value, chars.value).rstrip("\0")
    return ""


def _is_chromium(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        if os.name == "nt":
            return (
                path.name.lower() in {"chrome.exe", "chromium.exe"}
                and _windows_product(path) == "Chromium"
            )
        if path.name not in {"chromium", "chromium-browser", "chrome"}:
            return False
        probe = subprocess.run(
            [str(path), "--version"], env=_browser_env(), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5,
        )
        return probe.returncode == 0 and probe.stdout.startswith(b"Chromium ")
    except (OSError, subprocess.SubprocessError):
        return False


def _candidates() -> Iterator[Path]:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parents[2] / "release"
    if os.name == "nt":
        yield base / "chromium" / "chrome.exe"
        yield base / "chromium" / "chromium.exe"
        for variable in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
            root = os.environ.get(variable)
            if root:
                yield Path(root, "Chromium", "Application", "chrome.exe")
        names = ("chromium.exe",)
    else:
        yield base / "chromium" / "chrome"
        yield base / "chromium" / "chromium"
        names = ("chromium", "chromium-browser")
    for name in names:
        found = shutil.which(name)
        if found:
            yield Path(found)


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


def open_web_browser(url: str, override: str = "") -> None:
    """Open the optional web UI in Chromium. A headless server remains usable."""
    browser = detect_browser(override)
    if browser is None:
        print("Chromium не найден. Адрес экзамена доступен в консоли.")
        return
    try:
        subprocess.Popen(
            [str(browser.path), "--new-window", url], env=_browser_env(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError:
        print("Не удалось открыть Chromium. Адрес экзамена доступен в консоли.")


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
        if os.environ.get("DISPLAY") and os.environ.get("XDG_SESSION_TYPE") == "x11":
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
