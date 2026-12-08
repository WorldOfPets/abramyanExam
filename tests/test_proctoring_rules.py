from __future__ import annotations

import os

import pytest

from app.desktop_shell.guard import capability
from app.desktop_shell.guard.rules import (
    VK_A,
    VK_ESCAPE,
    VK_F4,
    VK_F5,
    VK_F11,
    VK_LWIN,
    VK_OEM_PLUS,
    VK_TAB,
    VK_W,
    is_blocked_mouse,
    is_blocked_vk,
)


@pytest.mark.parametrize(
    ("vk", "ctrl", "alt", "shift", "win"),
    [
        (VK_TAB, False, True, False, False),
        (VK_F4, False, True, False, False),
        (VK_F11, False, False, False, False),
        (VK_F5, True, False, False, False),
        (VK_W, True, False, False, False),
        (VK_ESCAPE, True, False, False, False),
        (VK_ESCAPE, False, False, True, True),
        (VK_LWIN, False, False, False, False),
        (0x49, True, False, True, False),  # Ctrl+Shift+I
        (VK_OEM_PLUS, True, False, False, False),  # Ctrl+Plus (zoom)
        (VK_TAB, True, True, False, False),  # Ctrl+Alt+Tab
        (VK_ESCAPE, True, True, False, False),  # Ctrl+Alt+Esc
        (VK_ESCAPE, False, True, False, False),  # Alt+Esc
        (VK_TAB, True, False, True, False),  # Ctrl+Shift+Tab
        (0x2E, True, False, True, False),  # Ctrl+Shift+Delete
        (0x24, False, True, False, False),  # Alt+Home
        (0x21, True, False, True, False),  # Ctrl+Shift+PageUp
    ],
)
def test_blocked_shortcuts(vk, ctrl, alt, shift, win) -> None:
    assert is_blocked_vk(vk, ctrl, alt, shift, win)


@pytest.mark.parametrize(
    ("vk", "ctrl", "alt", "shift", "win"),
    [
        (VK_A, True, False, False, False),
        (0x43, True, False, False, False),  # Ctrl+C
        (0x46, True, False, False, False),  # Ctrl+F (CodeMirror search)
        (0x47, True, False, False, False),  # Ctrl+G
        (VK_W, True, True, False, False),  # AltGr-like Ctrl+Alt+W is allowed
        (0x5A, True, False, True, False),  # Ctrl+Shift+Z (redo)
        (0x47, True, False, True, False),  # Ctrl+Shift+G (find previous)
    ],
)
def test_allowed_editing_shortcuts(vk, ctrl, alt, shift, win) -> None:
    assert not is_blocked_vk(vk, ctrl, alt, shift, win)


def test_altgr_is_not_blocked() -> None:
    assert not is_blocked_vk(VK_W, True, True, False, False)


def test_mouse_side_buttons_are_blocked() -> None:
    assert is_blocked_mouse(0x0001)
    assert is_blocked_mouse(0x0002)
    assert not is_blocked_mouse(0x0004)


def test_capability_returns_hard_on_windows() -> None:
    if os.name == "nt":
        assert capability() == "hard"
