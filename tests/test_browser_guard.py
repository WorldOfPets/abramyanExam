"""Run the actual exam script in V8 with deterministic page lifecycle events."""

from pathlib import Path

import pytest
from py_mini_racer import MiniRacer

EXAM_JS = (Path(__file__).parents[1] / "app/static/exam.js").read_text(encoding="utf-8")

PAGE = """
const events = {}, captures = {}, reports = [], timers = [], destinations = [];
const classes = new Set();
let heartbeats = 0, delivered = false;
const config = {
  desktopMode: true, tasks: [], remainingSeconds: 1800, pageKey: "page-key",
  stateUrl: "/state", violationUrl: "/violation", bannedUrl: "/banned"
};
const window = globalThis;
const performance = {now: () => 5000};
const screen = {width: 1280, height: 720};
const navigator = {sendBeacon: () => false};
const Blob = class {};
window.outerWidth = window.innerWidth = screen.width;
window.outerHeight = window.innerHeight = screen.height;
window.location = {replace: path => destinations.push(path)};
window.addEventListener = (name, fn, capture) => {(capture ? captures : events)[name] = fn;};
const document = {
  documentElement: {classList: {add: name => classes.add(name), remove: name => classes.delete(name)}},
  hidden: false, visibilityState: "visible", hasFocus: () => true,
  addEventListener: window.addEventListener,
  getElementById: () => ({textContent: JSON.stringify(config), remove() {}}),
  querySelectorAll: () => [],
  querySelector: id => id.startsWith("#timer") ? {classList: {toggle() {}}} : null
};
function setInterval() {}
function setTimeout(fn, delay) {timers.push({fn, delay});}
async function fetch(url, opts) {
  if (url === config.stateUrl) {
    heartbeats++;
    return {ok: true, json: async () => ({status: "active", remaining_seconds: 1799, tasks: []})};
  }
  if (url !== config.violationUrl) throw Error(url);
  reports.push(JSON.parse(opts.body));
  if (!delivered) throw Error("offline");
  return {ok: true};
}
"""


@pytest.fixture
def page():
    with MiniRacer() as context:
        context.eval(PAGE)
        context.eval(EXAM_JS)
        assert context.eval("heartbeats") == 1
        yield context


@pytest.mark.parametrize("event", ["resume", "online", "pageshow"])
def test_frozen_page_retries_first_notice_without_renewing_heartbeat(page, event) -> None:
    page.eval("events.freeze(); events.focus(); events.blur();")
    assert page.eval("heartbeats") == 1
    expected = {"reason": "page_closed", "page_key": "page-key"}
    assert page.execute("reports") == [expected]
    page.eval(f"delivered = true; events.{event}({{persisted: true}});")
    assert page.execute("reports") == [expected, expected]
    assert page.execute("destinations") == ["/banned"]
    page.eval("events.online(); events.focus(); timers.forEach(t => t.fn());")
    assert page.eval("heartbeats") == 1
    assert page.eval("reports.length") == 2
    assert page.execute("destinations") == ["/banned"]


def test_page_hide_retries_even_without_a_resume_event(page) -> None:
    page.eval("events.pagehide(); delivered = true; timers.sort((a,b) => a.delay - b.delay)[0].fn();")
    assert page.execute("reports.map(item => item.reason)") == ["page_closed", "page_closed"]
    assert page.execute("destinations") == ["/banned"]


def test_hidden_page_keeps_original_reason_when_frozen_and_restored(page) -> None:
    page.eval("document.hidden = true; events.visibilitychange(); events.freeze();")
    page.eval("document.hidden = false; delivered = true; events.resume(); events.focus();")
    assert page.execute("reports.map(item => item.reason)") == ["tab_switch", "tab_switch"]
    assert page.eval("heartbeats") == 1
    assert page.execute("destinations") == ["/banned"]


def test_undelivered_notice_cannot_leave_the_page_active(page) -> None:
    page.eval("events.freeze(); timers.forEach(t => t.fn()); events.focus();")
    assert page.eval("heartbeats") == 1
    assert page.execute("destinations") == ["/banned"]


def test_reconnection_alone_does_not_invalidate_an_exam(page) -> None:
    page.eval("events.online(); events.resume(); events.pageshow({persisted: false}); events.focus();")
    assert page.eval("heartbeats") == 2
    assert page.execute("reports") == []
    assert page.execute("destinations") == []


def test_escape_rechecks_visibility_without_cancelling_editor_events(page) -> None:
    page.eval("""
        let prevented = 0;
        const key = {key: "Escape", preventDefault() { prevented++; }};
        events.keydown(key);
        events.keydown({...key, repeat: true});
        events.keydown({...key, key: "Enter"});
    """)
    assert page.eval("prevented") == 2
    assert page.eval("heartbeats") == 2
    assert page.execute("reports") == []
    assert page.execute("destinations") == []


def test_escape_cannot_acknowledge_a_hidden_page(page) -> None:
    page.eval("""
        document.hidden = true;
        events.keydown({key: "Escape", preventDefault() {}});
        document.hidden = false;
        events.focus();
    """)
    assert page.execute("reports.map(item => item.reason)") == ["tab_switch"]
    assert page.eval("heartbeats") == 1


@pytest.mark.parametrize("event", ["keydown", "keyup"])
def test_screenshot_mask_is_temporary_and_does_not_change_focus(page, event) -> None:
    page.eval("""
        const key = {key: "PrintScreen", isTrusted: true,
                     preventDefault() {}, stopImmediatePropagation() {}};
    """)
    page.eval(f"captures.{event}(key)")
    assert page.eval("classes.has('exam-masked')")
    page.eval("captures.keyup(key); timers[0].fn();")
    assert page.eval("classes.has('exam-masked')")
    page.eval("timers[1].fn();")
    assert not page.eval("classes.has('exam-masked')")
    assert page.execute("reports") == []
    assert page.eval("heartbeats") == 1


def test_older_mask_timer_never_reveals_a_page_after_focus_loss(page) -> None:
    page.eval("""
        captures.keydown({metaKey:true, shiftKey:true, code:"KeyS", isTrusted:true,
                        preventDefault() {}, stopImmediatePropagation() {}});
        events.blur();
        events.focus();
        timers[0].fn();
    """)
    assert page.eval("classes.has('exam-masked')")
    assert page.execute("reports.map(item => item.reason)") == ["focus_lost"]


@pytest.mark.parametrize("name", [
    "keydown", "keyup", "keypress", "pointerdown", "mousedown", "click", "input",
    "beforeinput", "copy", "cut", "paste",
])
def test_synthetic_events_do_not_reach_editor_or_send_reports(page, name) -> None:
    page.eval("""
        let prevented = 0, stopped = 0;
        const forged = {isTrusted:false, key:"v", code:"KeyV", ctrlKey:true,
          preventDefault() { prevented++; }, stopImmediatePropagation() { stopped++; }};
    """)
    page.eval(f"captures.{name}(forged)")
    assert page.execute("[prevented, stopped, heartbeats]") == [1, 1, 1]
    assert page.execute("reports") == []


def test_synthetic_clipboard_cannot_poison_or_consume_the_exam_clipboard(page) -> None:
    page.eval("""
        class HTMLTextAreaElement {
          value = "abc";
          dataset = {};
          selectionStart = 0;
          selectionEnd = 3;
          setRangeText(value) { this.value = value; }
        }
        const field = document.activeElement = new HTMLTextAreaElement();
        const real = {isTrusted:true, preventDefault() {}, stopImmediatePropagation() {}};
        const fake = {...real, isTrusted:false};
        captures.copy(real);
        field.value = "xyz";
        captures.cut(fake);
        captures.copy(fake);
        captures.paste(fake);
    """)
    assert page.eval("field.value") == "xyz"
    page.eval("captures.paste(real)")
    assert page.eval("field.value") == "abc"
    assert page.execute("reports") == []
