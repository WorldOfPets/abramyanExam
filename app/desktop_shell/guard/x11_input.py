"""Recognize XTEST device events addressed to the pinned Chromium window."""

from __future__ import annotations

import logging

LOGGER = logging.getLogger(__name__)


class InputSources:
    def __init__(self) -> None:
        self._opcode = None
        self._devices: set[int] = set()

    def attach(self, display, window) -> bool:
        # Never request raw keyboard events on the root. Only source IDs
        # matter, not key values, mouse coordinates or the text the user types.
        from Xlib import error
        from Xlib.ext import xinput

        self._opcode = None
        if not hasattr(window, "xinput_select_events"):
            return False
        try:
            if display.xinput_query_version().major_version < 2:
                return False
            opcode = display.query_extension(xinput.extname).major_opcode
            window.xinput_select_events([
                (xinput.AllMasterDevices, xinput.KeyPressMask | xinput.ButtonPressMask),
            ])
            display.screen().root.xinput_select_events([
                (xinput.AllDevices, xinput.HierarchyChangedMask),
            ])
            self._xi = xinput
            self._display = display
            self._refresh()
            self._opcode = opcode
            return True
        except (AttributeError, error.XError):
            LOGGER.debug("XI2 device sources unavailable", exc_info=True)
            return False

    def _refresh(self) -> None:
        xi = self._xi
        devices = self._display.xinput_query_device(xi.AllDevices).devices
        self._devices = {
            device.deviceid for device in devices
            if (device.use == xi.SlaveKeyboard and device.name.endswith(" XTEST keyboard"))
            or (device.use == xi.SlavePointer and device.name.endswith(" XTEST pointer"))
        }

    def synthetic(self, event, window_id: int) -> bool:
        if self._opcode is None or getattr(event, "extension", None) != self._opcode:
            return False
        if getattr(event, "send_event", False):
            return False
        if event.evtype == self._xi.HierarchyChanged:
            self._refresh()
            return False
        return bool(
            event.evtype in (self._xi.KeyPress, self._xi.ButtonPress)
            and getattr(event.data.event, "id", None) == window_id
            and event.data.sourceid in self._devices
        )
