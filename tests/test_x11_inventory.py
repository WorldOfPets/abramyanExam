"""Window ordering, XRes and XI2 checks run without a display or Xlib."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.desktop_shell.guard import OtherChromiumWindows
from app.desktop_shell.guard.x11 import X11_ATOMS
from app.desktop_shell.guard.x11_input import InputSources
from app.desktop_shell.guard.x11_windows import WindowInventory, above, substantial_overlap

SCREEN = (-1280, -180, 0, 540)


class Vanished(Exception):
    pass


@pytest.fixture
def desktop():
    inv = WindowInventory.__new__(WindowInventory)
    inv.X = SimpleNamespace(IsViewable=2, InputOutput=1)
    inv.types = SimpleNamespace(CARDINAL=6, ATOM=4, WINDOW=33)
    inv.gone = (Vanished,)
    inv.atoms = {k: i for i, k in enumerate(X11_ATOMS, start=1)}
    inv._shape = False
    inv._pid_mask = 0
    inv._compositor = 41
    inv._peers = OtherChromiumWindows()
    inv.root = Mock(id=100)
    inv.display = Mock()
    inv.display.get_selection_owner.return_value = None
    windows = {}

    def add(xid, *, pid=44, x=-1280, y=-180, size=(1280, 720), unmanaged=False):
        win = Mock(id=xid)
        win.properties = {"_NET_WM_PID": [pid]}
        win.attrs = SimpleNamespace(map_state=2, win_class=1, override_redirect=unmanaged)
        win.get_attributes.return_value = win.attrs
        win.get_geometry.return_value = SimpleNamespace(width=size[0], height=size[1])
        win.origin = SimpleNamespace(same_screen=True, x=x, y=y)
        win.query_tree.return_value = SimpleNamespace(parent=inv.root)
        windows[xid] = win
        return win

    exam = add(10, pid=80)
    frame = add(11)
    exam.query_tree.return_value = SimpleNamespace(parent=frame)
    layer = add(12, size=(600, 400), unmanaged=True)
    other = add(13)
    inv.root.query_tree.return_value.children = [frame, layer]
    inv.root.properties = {
        "_NET_CLIENT_LIST": [10, 13],
        "_NET_CLIENT_LIST_STACKING": [13, 10],
    }
    inv.root.translate_coords.side_effect = lambda win, x, y: win.origin
    inv.resource = windows.__getitem__
    inv.property = lambda w, name, *_: tuple(w.properties.get(name, ()))
    return SimpleNamespace(
        inv=inv, root=inv.root, exam=exam, frame=frame, overlay=layer, other=other,
        check=lambda: inv.inspect(exam, 80, {80, 81}, SCREEN),
    )


def test_stacking_is_bottom_to_top_only_if_the_anchor_is_known():
    assert above([3, 5, 6, 9], 5) == [6, 9]
    assert above([3, 5, 6, 9], 4) == []
    assert above([], 4) == []


@pytest.mark.parametrize(("bounds", "normal", "unmanaged"), [
    ((-1280, -180, -1152, 540), True, False),
    ((-1280, -180, -1024, 540), True, True),
    ((-1300, -180, -1153, 540), False, False),
    ((-1280, 540, 0, 1260), False, False),
    ((0, 0, 1920, 1080), False, False),
    ((-1000, -400, -200, 300), True, True),
])
def test_visible_area_on_multiple_monitors(bounds, normal, unmanaged):
    assert substantial_overlap(SCREEN, bounds, unmanaged=False) == normal
    assert substantial_overlap(SCREEN, bounds, unmanaged=True) == unmanaged


def test_frame_ancestry_and_independent_unmanaged_layer(desktop):
    assert desktop.check() == "window_overlay"
    desktop.root.query_tree.return_value.children.reverse()
    assert desktop.check() is None
    desktop.root.query_tree.return_value.children = [desktop.overlay]
    assert desktop.check() is None


def test_mapping_order_is_never_used_for_managed_occlusion(desktop):
    desktop.overlay.attrs.map_state = 0
    assert desktop.check() is None
    desktop.root.properties["_NET_CLIENT_LIST_STACKING"] = [10, 13]
    assert desktop.check() == "window_overlay"
    desktop.other.origin.same_screen = False
    assert desktop.check() is None
    desktop.other.origin.same_screen = True
    del desktop.root.properties["_NET_CLIENT_LIST_STACKING"]
    assert desktop.check() is None


def test_input_only_unmapped_empty_and_disappearing_surfaces_are_not_overlays(desktop):
    layer = desktop.overlay
    layer.attrs.win_class = 2
    assert desktop.check() is None
    layer.attrs.win_class = 1
    layer.attrs.map_state = 0
    assert desktop.check() is None
    layer.attrs.map_state = 2
    desktop.inv._shape = True
    layer.shape_query_extents.return_value = SimpleNamespace(
        bounding_shaped=True, bounding_shape_extents_x=0, bounding_shape_extents_y=0,
        bounding_shape_extents_width=0, bounding_shape_extents_height=0,
    )
    assert desktop.check() is None
    layer.get_geometry.side_effect = Vanished
    assert desktop.check() is None
    layer.get_geometry.side_effect = OSError("display lost")
    with pytest.raises(OSError):
        desktop.check()


def test_only_composited_opacity_is_meaningful(desktop):
    desktop.overlay.properties["_NET_WM_WINDOW_OPACITY"] = [0]
    assert desktop.check() == "window_overlay"
    desktop.inv.display.get_selection_owner.return_value = Mock()
    assert desktop.check() is None
    desktop.frame.properties["_NET_WM_WINDOW_OPACITY"] = [0x10000000]
    assert desktop.check() == "window_overlay"


def test_second_chromium_window_on_another_screen_and_dialog_exceptions(desktop):
    desktop.overlay.attrs.map_state = 0
    desktop.other.origin.x = 100
    assert desktop.inv.find({80}) == desktop.exam
    desktop.other.properties["_NET_WM_PID"] = [81]
    assert desktop.inv.find({80, 81}) is None
    assert desktop.check() == "extra_window"
    desktop.other.properties["WM_TRANSIENT_FOR"] = [10]
    assert desktop.check() is None
    del desktop.other.properties["WM_TRANSIENT_FOR"]
    desktop.other.properties["_NET_WM_WINDOW_TYPE"] = [999]
    assert desktop.check() is None
    desktop.other.properties["_NET_WM_WINDOW_TYPE"] = [
        desktop.inv.atoms["_NET_WM_WINDOW_TYPE_NORMAL"]
    ]
    assert desktop.check() == "extra_window"
    desktop.other.attrs.map_state = 0
    assert desktop.check() is None


def test_xres_owner_takes_precedence_over_client_metadata(desktop):
    desktop.inv._pid_mask = 2
    desktop.inv.display.res_query_client_ids.return_value.ids = [
        SimpleNamespace(spec=SimpleNamespace(mask=2), value=[500]),
    ]
    assert desktop.check() == "window_closed"
    desktop.inv.display.res_query_client_ids.return_value.ids = []
    assert desktop.inv.owner(desktop.exam) == 80


def test_show_desktop_and_disappearing_kiosk(desktop):
    desktop.root.properties["_NET_SHOWING_DESKTOP"] = [1]
    assert desktop.check() == "window_hidden"
    desktop.root.properties["_NET_SHOWING_DESKTOP"] = [0]
    desktop.root.properties["_NET_CLIENT_LIST"] = [13]
    assert desktop.check() == "window_hidden"


def test_xi2_uses_exact_device_type_and_only_the_pinned_window():
    sources = InputSources()
    xi = SimpleNamespace(
        AllDevices=0, SlaveKeyboard=4, SlavePointer=3, KeyPress=2, ButtonPress=4,
        HierarchyChanged=11,
    )
    sources._xi, sources._opcode, sources._display = xi, 131, Mock()
    devices = [
        SimpleNamespace(deviceid=4, use=3, name="Virtual core XTEST pointer"),
        SimpleNamespace(deviceid=5, use=4, name="Virtual core XTEST keyboard"),
        SimpleNamespace(deviceid=6, use=4, name="Virtual keyboard"),
        SimpleNamespace(deviceid=7, use=2, name="Virtual core XTEST keyboard"),
    ]
    sources._display.xinput_query_device.return_value.devices = devices
    assert not sources.synthetic(SimpleNamespace(extension=131, evtype=11), 40)
    event = SimpleNamespace(
        extension=131, evtype=2, data=SimpleNamespace(event=SimpleNamespace(id=40), sourceid=5)
    )
    assert sources.synthetic(event, 40)
    assert not sources.synthetic(event, 41)
    event.evtype, event.data.sourceid = 4, 4
    assert sources.synthetic(event, 40)
    for source in (6, 7, 9):
        event.data.sourceid = source
        assert not sources.synthetic(event, 40)
    event.data.sourceid = 4
    event.send_event = True
    assert not sources.synthetic(event, 40)
    devices.clear()
    assert not sources.synthetic(SimpleNamespace(extension=131, evtype=11), 40)
    event.send_event = False
    assert not sources.synthetic(event, 40)
