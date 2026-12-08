"""Cross-platform proctoring rules.

The numeric constants are Windows virtual-key codes.  The X11 guard does not
need per-key rules because it forwards the whole keyboard to the kiosk window,
but keeping the policy in one place makes the behaviour auditable and testable.
"""

from __future__ import annotations

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_F4 = 0x73
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_SNAPSHOT = 0x2C
VK_INSERT = 0x2D
VK_DELETE = 0x2E
VK_0 = 0x30
VK_1 = 0x31
VK_9 = 0x39
VK_A = 0x41
VK_C = 0x43
VK_F = 0x46
VK_G = 0x47
VK_I = 0x49
VK_W = 0x57
VK_X = 0x58
VK_Y = 0x59
VK_Z = 0x5A
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_APPS = 0x5D
VK_F1 = 0x70
VK_F5 = 0x74
VK_F11 = 0x7A
VK_F24 = 0x87
VK_OEM_PLUS = 0xBB
VK_OEM_MINUS = 0xBD
VK_OEM_PERIOD = 0xBE
VK_OEM_2 = 0xBF

ALLOWED_CTRL_KEYS = {
    VK_A,
    VK_Z,
    0x43,  # C
    0x56,  # V
    0x58,  # X
    0x59,  # Y
    0x46,  # F
    0x47,  # G
    VK_SPACE,
    VK_RETURN,
    VK_BACK,
    VK_DELETE,
    VK_LEFT,
    VK_RIGHT,
    VK_HOME,
    VK_END,
    VK_OEM_2,
    VK_OEM_PERIOD,
}
ALLOWED_CTRL_SHIFT_KEYS = {
    VK_Z,
    0x47,  # G
    VK_LEFT,
    VK_RIGHT,
    VK_HOME,
    VK_END,
}


def is_blocked_vk(vk: int, ctrl: bool, alt: bool, shift: bool, win: bool) -> bool:
    """Return True when a global keyboard shortcut must be swallowed."""
    if win:
        return True
    if vk in {VK_LWIN, VK_RWIN, VK_APPS}:
        return True
    if VK_F1 <= vk <= VK_F24:
        return True
    if vk == VK_SNAPSHOT:
        return True
    if (
        alt
        and not ctrl
        and not win
        and vk in {
            VK_TAB,
            VK_ESCAPE,
            VK_F4,
            VK_SPACE,
            VK_RETURN,
            VK_LEFT,
            VK_RIGHT,
            VK_HOME,
            VK_PRIOR,
            VK_NEXT,
        }
    ):
        return True
    if ctrl and alt:
        # AltGr is reported as Ctrl+Alt on many layouts. Keep letters, digits
        # and punctuation usable, but never let task-switching combos through.
        return vk in {
            VK_TAB,
            VK_ESCAPE,
            VK_F4,
            VK_SPACE,
            VK_RETURN,
            VK_LEFT,
            VK_RIGHT,
            VK_DELETE,
        }
    if ctrl and not alt:
        if vk == VK_ESCAPE:
            return True
        if shift:
            if vk in ALLOWED_CTRL_SHIFT_KEYS:
                return False
            return (
                VK_A <= vk <= VK_Z
                or VK_1 <= vk <= VK_9
                or vk == VK_0
                or vk
                in {
                    VK_TAB,
                    VK_DELETE,
                    VK_BACK,
                    VK_OEM_PLUS,
                    VK_OEM_MINUS,
                    VK_PRIOR,
                    VK_NEXT,
                }
            )
        if VK_1 <= vk <= VK_9 or vk == VK_0:
            return True
        if vk in {VK_OEM_PLUS, VK_OEM_MINUS}:
            return True
        return vk not in ALLOWED_CTRL_KEYS
    return False


def is_blocked_mouse(button: int) -> bool:
    """XBUTTON1/XBUTTON2 are browser back/forward buttons."""
    return button in {0x0001, 0x0002}
