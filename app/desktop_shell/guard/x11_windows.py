"""X11 window ownership and stacking. Read window metadata, never pixels."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from app.desktop_shell.guard import OtherChromiumWindows

LOGGER = logging.getLogger(__name__)
OVERLAY_GRACE = 0.7
SCAN_INTERVAL = 0.3
WINDOW_ATOMS = (
    "_NET_CLIENT_LIST_STACKING", "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_NORMAL",
    "_NET_WM_WINDOW_OPACITY", "WM_TRANSIENT_FOR", "_NET_SHOWING_DESKTOP",
)
Bounds = tuple[int, int, int, int]


def substantial_overlap(exam: Bounds, other: Bounds, *, unmanaged: bool) -> bool:
    left, top, right, bottom = exam
    width = min(right, other[2]) - max(left, other[0])
    height = min(bottom, other[3]) - max(top, other[1])
    if width <= 0 or height <= 0:
        return False
    # Compare visible area, including layouts with a negative screen origin.
    # Require more evidence for unmanaged menus, popovers and tooltips.
    return width * height * (5 if unmanaged else 10) >= (right - left) * (bottom - top)


def above(stack: Iterable[int], anchor: int) -> list[int]:
    """Only bottom-to-top stacking lists have an order usable for occlusion."""
    values = list(stack)
    return values[values.index(anchor) + 1:] if anchor in values else []


class WindowInventory:
    def __init__(self, display, root, atoms) -> None:
        from Xlib import X, Xatom, error

        self.display, self.root, self.atoms = display, root, atoms
        self.X, self.types = X, Xatom
        self.gone = (error.BadWindow, error.BadDrawable)
        self._peers = OtherChromiumWindows()
        self._shape = display.has_extension("SHAPE")
        self._compositor = display.intern_atom(
            f"_NET_WM_CM_S{display.get_default_screen()}"
        )
        self._pid_mask = 0
        if hasattr(display, "res_query_client_ids"):
            try:
                from Xlib.ext import res

                version = display.res_query_version()
                if (version.server_major, version.server_minor) >= (1, 2):
                    self._pid_mask = res.LocalClientPIDMask
            except (AttributeError, error.XError):
                LOGGER.debug("XRes PID lookup unavailable", exc_info=True)

    def property(self, window, name: str, kind: int, limit: int = 1) -> tuple[int, ...]:
        prop = window.get_property(self.atoms[name], kind, 0, limit)
        if prop is None or prop.format != 32 or prop.property_type != kind:
            return ()
        if prop.bytes_after and limit > 1:
            raise RuntimeError("Incomplete X11 client list")
        return tuple(prop.value)

    def resource(self, xid: int):
        return self.display.create_resource_object("window", xid)

    def owner(self, window) -> int:
        # XRes binds an XID to its client connection even if the client sets
        # an inaccurate _NET_WM_PID. Remote servers may not know a local PID.
        if self._pid_mask:
            reply = self.display.res_query_client_ids([
                {"client": window.id, "mask": self._pid_mask}
            ])
            for row in reply.ids:
                if row.spec.mask == self._pid_mask and row.value and row.value[0]:
                    return int(row.value[0])
        value = self.property(window, "_NET_WM_PID", self.types.CARDINAL)
        return int(value[0]) if value else 0

    def _normal(self, window, attrs) -> bool:
        if attrs.override_redirect or self.property(window, "WM_TRANSIENT_FOR", self.types.WINDOW):
            return False
        kind = self.property(window, "_NET_WM_WINDOW_TYPE", self.types.ATOM)
        return not kind or kind[0] == self.atoms["_NET_WM_WINDOW_TYPE_NORMAL"]

    def _visible(self, attrs) -> bool:
        return attrs.map_state == self.X.IsViewable and attrs.win_class == self.X.InputOutput

    def clients(self) -> tuple[int, ...]:
        return self.property(self.root, "_NET_CLIENT_LIST", self.types.WINDOW, 4096)

    def browser_window(
        self, window, pids: set[int], peers: set[tuple[int, int]] | None = None,
    ) -> bool:
        try:
            owner = self.owner(window)
            if not owner or (owner not in pids and peers is None):
                return False
            attrs = window.get_attributes()
            if not self._visible(attrs) or not self._normal(window, attrs):
                return False
            if owner in pids:
                return True
            if peers is not None:
                peers.add((window.id, owner))
            return False
        except self.gone:
            return False

    def find(self, pids: set[int]):
        # A second launch surface is ambiguous. Wait for one normal window
        # before pinning instead of adopting whichever happened to map last.
        matches = []
        for xid in self.clients():
            window = self.resource(xid)
            if self.browser_window(window, pids):
                matches.append(window)
                if len(matches) > 1:
                    return None
        return matches[0] if matches else None

    def frame(self, window):
        # A reparenting WM places a frame, not the client XID, in the root tree.
        for _ in range(32):
            parent = window.query_tree().parent
            if parent == self.root:
                return window
            if not parent:
                break
            window = parent
        raise RuntimeError("The kiosk is no longer attached to this X root")

    def _opacity(self, window) -> int:
        value = self.property(window, "_NET_WM_WINDOW_OPACITY", self.types.CARDINAL)
        return value[0] if value else 0xFFFFFFFF

    def _overlaps(self, window, bounds: Bounds, *, unmanaged: bool, composited: bool) -> bool:
        try:
            attrs = window.get_attributes()
            if not self._visible(attrs) or bool(attrs.override_redirect) != unmanaged:
                return False
            if not unmanaged and not self._normal(window, attrs):
                # Native dialogs and menus are still checked if unusually large.
                unmanaged = True
            if composited and self._opacity(window) == 0:
                return False
            rect = window.get_geometry()
            pos = self.root.translate_coords(window, 0, 0)
            if not pos.same_screen:
                return False
            x, y, w, h = pos.x, pos.y, rect.width, rect.height
            if self._shape:
                shape = window.shape_query_extents()
                if shape.bounding_shaped:
                    x += shape.bounding_shape_extents_x
                    y += shape.bounding_shape_extents_y
                    w = shape.bounding_shape_extents_width
                    h = shape.bounding_shape_extents_height
            return substantial_overlap(bounds, (x, y, x + w, y + h), unmanaged=unmanaged)
        except self.gone:
            # Menus and notifications can disappear between X requests.
            return False

    def inspect(self, window, pid: int, pids: set[int], bounds: Bounds) -> str | None:
        if self.owner(window) != pid or pid not in pids:
            return "window_closed"
        if self.property(self.root, "_NET_SHOWING_DESKTOP", self.types.CARDINAL) == (1,):
            return "window_hidden"
        clients = self.clients()
        if window.id not in clients:
            return "window_hidden"
        stacking = self.property(self.root, "_NET_CLIENT_LIST_STACKING", self.types.WINDOW, 4096)
        peers: set[tuple[int, int]] = set()
        for xid in set(clients).union(stacking) - {window.id}:
            if self.browser_window(self.resource(xid), pids, peers):
                return "extra_window"
        if self._peers.opened(pid, peers):
            return "extra_window"

        frame = self.frame(window)
        composited = bool(self.display.get_selection_owner(self._compositor))
        if composited and min(self._opacity(window), self._opacity(frame)) < 0x80000000:
            return "window_overlay"
        for xid in above(stacking, window.id):
            if self._overlaps(self.resource(xid), bounds, unmanaged=False, composited=composited):
                return "window_overlay"

        # Override-redirect windows do not appear in _NET_CLIENT_LIST_STACKING.
        # Look only above the outer kiosk frame, never at its children.
        children = self.root.query_tree().children
        for xid in above((child.id for child in children), frame.id):
            if self._overlaps(self.resource(xid), bounds, unmanaged=True, composited=composited):
                return "window_overlay"
        return None
