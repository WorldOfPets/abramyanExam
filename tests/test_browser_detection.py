from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.desktop_shell import browser


@pytest.fixture
def macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(browser, "_is_windows", lambda: False)
    monkeypatch.setattr(browser, "_is_macos", lambda: True)
    monkeypatch.setattr(browser.shutil, "which", lambda _name: None)


def _executable(tmp_path: Path, name: str) -> Path:
    path = tmp_path / name
    path.write_text("", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_mac_candidates_layout() -> None:
    home = Path.home()
    expected = [
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        home / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        home / "Applications/Chromium.app/Contents/MacOS/Chromium",
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        home / "Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
        home / "Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        Path("/Applications/Firefox.app/Contents/MacOS/firefox"),
        home / "Applications/Firefox.app/Contents/MacOS/firefox",
    ]

    candidates = browser._mac_candidates()

    assert len(candidates) == 10
    assert candidates == expected


def test_macos_prefers_first_existing_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, macos: None
) -> None:
    chrome = _executable(tmp_path, "Google Chrome")
    firefox = _executable(tmp_path, "firefox")
    monkeypatch.setattr(
        browser, "_mac_candidates", lambda: [tmp_path / "missing", chrome, firefox]
    )

    choice = browser.detect_browser()

    assert choice is not None
    assert choice.path == chrome.resolve()
    assert choice.kind == "chromium"


def test_macos_detects_firefox_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, macos: None
) -> None:
    firefox = _executable(tmp_path, "firefox")
    monkeypatch.setattr(
        browser, "_mac_candidates", lambda: [tmp_path / "missing", firefox]
    )

    choice = browser.detect_browser()

    assert choice is not None
    assert choice.path == firefox.resolve()
    assert choice.kind == "firefox"


def test_macos_skips_non_executable_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, macos: None
) -> None:
    broken = _executable(tmp_path, "Google Chrome")
    firefox = _executable(tmp_path, "firefox")
    broken.chmod(0o644)
    real_access = os.access
    # Windows does not enforce execute bits in os.access; deny explicitly so
    # this test behaves the same on every host.
    monkeypatch.setattr(
        browser.os,
        "access",
        lambda path, mode: Path(path) != broken and real_access(path, mode),
    )
    monkeypatch.setattr(browser, "_mac_candidates", lambda: [broken, firefox])

    choice = browser.detect_browser()

    assert choice is not None
    assert choice.path == firefox.resolve()
    assert choice.kind == "firefox"


def test_macos_returns_none_without_candidates(
    monkeypatch: pytest.MonkeyPatch, macos: None
) -> None:
    monkeypatch.setattr(browser, "_mac_candidates", list)

    assert browser.detect_browser() is None


def test_override_returns_existing_file(tmp_path: Path) -> None:
    executable = _executable(tmp_path, "custom-browser")

    choice = browser.detect_browser(str(executable))

    assert choice is not None
    assert choice.path == executable.resolve()
    assert choice.kind == "chromium"


def test_windows_candidates_are_still_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    edge = _executable(tmp_path, "msedge.exe")
    monkeypatch.setattr(browser, "_is_windows", lambda: True)
    monkeypatch.setattr(browser, "_is_macos", lambda: False)
    monkeypatch.setattr(
        browser, "_windows_candidates", lambda: [tmp_path / "missing", edge]
    )

    choice = browser.detect_browser()

    assert choice is not None
    assert choice.path == edge.resolve()
    assert choice.kind == "chromium"
