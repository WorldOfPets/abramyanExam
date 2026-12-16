"""Exercise Chromium selection without opening a browser on the developer's desktop."""

from __future__ import annotations

import os
import subprocess
import sys
from unittest.mock import Mock

import pytest

from app.desktop_shell import browser, launcher

BINARY = "chrome.exe" if os.name == "nt" else "chrome"


def _product(monkeypatch, name: str) -> Mock:
    if os.name == "nt":
        check = Mock(return_value=name)
        monkeypatch.setattr(browser, "_windows_product", check)
    else:
        check = Mock(return_value=subprocess.CompletedProcess([], 0, f"{name} 140.0\n".encode()))
        monkeypatch.setattr(subprocess, "run", check)
    return check


def test_portable_chromium_takes_priority_in_frozen_build(tmp_path, monkeypatch):
    folder = tmp_path / "exam application"
    portable = folder / "chromium" / BINARY
    portable.parent.mkdir(parents=True)
    portable.touch()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "exam"))
    monkeypatch.setattr(browser.shutil, "which", Mock(side_effect=AssertionError))
    _product(monkeypatch, "Chromium")
    assert browser.detect_browser() == browser.BrowserChoice(portable)


@pytest.mark.parametrize("name", ["Google Chrome", "Firefox", "Microsoft Edge", "Brave", ""])
def test_name_alone_does_not_make_an_executable_chromium(tmp_path, monkeypatch, name):
    candidate = tmp_path / BINARY
    candidate.touch()
    _product(monkeypatch, name)
    monkeypatch.setattr(browser, "_candidates", Mock(side_effect=AssertionError))
    assert browser.detect_browser(str(candidate)) is None


def test_explicit_choice_must_be_valid_even_if_chromium_is_available(tmp_path, monkeypatch):
    name = "firefox.exe" if os.name == "nt" else "firefox"
    other = tmp_path / name
    other.touch()
    candidate = tmp_path / BINARY
    candidate.touch()
    monkeypatch.setattr(browser, "_candidates", lambda: iter([candidate]))
    check = _product(monkeypatch, "Chromium")
    assert browser.detect_browser(str(other)) is None
    assert browser.detect_browser(str(tmp_path / "missing")) is None
    check.assert_not_called()
    assert browser.detect_browser(str(candidate)) == browser.BrowserChoice(candidate)


def test_discovery_skips_invalid_candidates(tmp_path, monkeypatch):
    unknown = tmp_path / BINARY
    unknown.touch()
    valid = tmp_path / "valid" / BINARY
    valid.parent.mkdir()
    valid.touch()
    monkeypatch.setattr(browser, "_candidates", lambda: iter((unknown, valid)))
    check = _product(monkeypatch, "Chromium")
    check.side_effect = [OSError(), check.return_value]
    assert browser.detect_browser() == browser.BrowserChoice(valid)


@pytest.mark.skipif(os.name == "nt", reason="Linux distribution wrappers")
def test_linux_wrapper_retains_symlink_name_and_restores_library_path(tmp_path, monkeypatch):
    target = tmp_path / "wrapper"
    target.touch()
    link = tmp_path / "chromium"
    link.symlink_to(target)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "system-libs")
    monkeypatch.setenv("LD_LIBRARY_PATH", "exam-libs")
    probe = _product(monkeypatch, "Chromium")
    assert browser.detect_browser(str(link)) == browser.BrowserChoice(link)
    assert probe.call_args.args[0] == [str(link), "--version"]
    assert probe.call_args.kwargs["env"]["LD_LIBRARY_PATH"] == "system-libs"
    assert os.environ["LD_LIBRARY_PATH"] == "exam-libs"
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG")
    assert "LD_LIBRARY_PATH" not in browser._browser_env()
    probe.side_effect = subprocess.TimeoutExpired("chromium", 5)
    assert browser.detect_browser(str(link)) is None


@pytest.mark.skipif(os.name != "nt", reason="Windows executable metadata")
def test_malformed_executable_is_rejected_without_running_it(tmp_path, monkeypatch):
    candidate = tmp_path / "chrome.exe"
    candidate.write_bytes(b"fixture")
    monkeypatch.setattr(subprocess, "Popen", Mock(side_effect=AssertionError))
    assert browser.detect_browser(str(candidate)) is None


@pytest.mark.parametrize("kiosk", [True, False])
def test_chromium_launch_uses_own_profile_and_keeps_sandbox(tmp_path, monkeypatch, kiosk):
    choice = browser.BrowserChoice(tmp_path / BINARY)
    profile = tmp_path / "test profile"
    url = "http://127.0.0.1:8000/kiosk/test"
    start = Mock()
    monkeypatch.setattr(subprocess, "Popen", start)
    monkeypatch.setenv("DISPLAY", ":50")
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    assert browser.launch_browser(choice, url, profile, kiosk=kiosk) == start.return_value
    args = start.call_args.args[0]
    assert args[0] == str(choice.path)
    assert profile.is_dir() and f"--user-data-dir={profile}" in args
    assert "--disable-extensions" in args
    assert "--no-sandbox" not in args
    assert "--disable-web-security" not in args
    if os.name != "nt":
        assert "--ozone-platform=x11" in args
    if kiosk:
        assert args[-2:] == ["--kiosk", url]
    else:
        assert args[-2:] == [f"--app={url}", "--start-fullscreen"]


def test_web_launcher_never_opens_system_default(tmp_path, monkeypatch):
    choose, start = Mock(return_value=None), Mock()
    monkeypatch.setattr(browser, "detect_browser", choose)
    monkeypatch.setattr(subprocess, "Popen", start)
    url = "http://127.0.0.1:8000/"
    browser.open_web_browser(url, "invalid")
    choose.assert_called_once_with("invalid")
    start.assert_not_called()
    chromium = tmp_path / BINARY
    choose.return_value = browser.BrowserChoice(chromium)
    browser.open_web_browser(url, str(chromium))
    assert start.call_args.args[0] == [str(chromium), "--new-window", url]
    start.side_effect = OSError()
    browser.open_web_browser(url)


def test_kiosk_waits_for_one_use_link_before_capturing_input(monkeypatch):
    handle, process = Mock(), Mock()
    process.poll.return_value = None
    handle.thread.is_alive.return_value = True
    state = handle.application.state
    state.kiosk_launch = "unused"
    assert launcher._wait_for_kiosk_launch(handle, process, timeout=0) is False

    def accept_link(_):
        state.kiosk_launch = None

    monkeypatch.setattr(launcher.time, "sleep", accept_link)
    assert launcher._wait_for_kiosk_launch(handle, process)
    handle.thread.is_alive.return_value = False
    assert not launcher._wait_for_kiosk_launch(handle, process)
    handle.thread.is_alive.return_value = True
    process.poll.return_value = 1
    assert not launcher._wait_for_kiosk_launch(handle, process)


def test_empty_window_cannot_arm_guard_or_start_attempt(tmp_path, monkeypatch):
    from app.config import Settings

    handle, process = Mock(), Mock(pid=999)
    handle.application.state.kiosk_launch = "unused"
    process.poll.return_value = 1
    stop, cleanup, guard, error = Mock(), Mock(), Mock(), Mock()
    monkeypatch.setattr(launcher, "start_server", Mock(return_value=handle))
    monkeypatch.setattr(launcher, "stop_server", stop)
    monkeypatch.setattr(launcher, "Reporter", Mock())
    monkeypatch.setattr(launcher, "detect_browser", Mock(return_value=browser.BrowserChoice(tmp_path / BINARY)))
    monkeypatch.setattr(launcher, "launch_browser", Mock(return_value=process))
    monkeypatch.setattr(launcher, "terminate_browser", cleanup)
    monkeypatch.setattr(launcher, "attach_kill_job", Mock(return_value=None))
    monkeypatch.setattr(launcher, "create_guard", guard)
    monkeypatch.setattr(launcher, "show_error", error)
    assert launcher.run_desktop(Settings(data_dir=tmp_path, teacher_token="test")) == 1
    error.assert_called_once()
    guard.assert_not_called()
    handle.application.state.guard_ready.set.assert_not_called()
    cleanup.assert_called_once_with(process)
    stop.assert_called_once_with(handle)
    assert not list(tmp_path.glob("kiosk-*"))
