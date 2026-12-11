import sys
import types

import pytest
from typer.testing import CliRunner

from pesu.cli import app
from pesu.inserter import PASTE_KEYCODE, RESTORE_DELAY, Inserter, MacKeyboard


class FakeClipboard:
    def __init__(self, content="old"):
        self.content = content
        self.count = 0
        self.calls = []

    def save(self):
        self.calls.append("save")
        return self.content

    def set_text(self, text):
        self.calls.append("set_text")
        self.content = text
        self.count += 1
        return self.count

    def change_count(self):
        return self.count

    def restore(self, saved):
        self.calls.append("restore")
        self.content = saved
        self.count += 1

    def copy_elsewhere(self, text):
        """Another app (or the user) copies something."""
        self.content = text
        self.count += 1


class FakeKeyboard:
    def __init__(self, clipboard, on_paste=None):
        self.clipboard = clipboard
        self.on_paste = on_paste
        self.pasted = []

    def paste(self):
        self.pasted.append(self.clipboard.content)
        if self.on_paste:
            self.on_paste()


def make(restore=True, on_paste=None):
    clipboard = FakeClipboard()
    keyboard = FakeKeyboard(clipboard, on_paste)
    sleeps = []
    inserter = Inserter(clipboard, keyboard, restore=restore, sleep=sleeps.append)
    return inserter, clipboard, keyboard, sleeps


def test_insert_pastes_then_restores_clipboard():
    inserter, clipboard, keyboard, sleeps = make()
    inserter.insert("வணக்கம் Priya")
    assert keyboard.pasted == ["வணக்கம் Priya"]
    assert sleeps == [RESTORE_DELAY]
    assert clipboard.content == "old"
    assert clipboard.calls == ["save", "set_text", "restore"]


def test_insert_empty_text_does_nothing():
    inserter, clipboard, keyboard, sleeps = make()
    inserter.insert("")
    assert clipboard.calls == [] and keyboard.pasted == [] and sleeps == []


def test_insert_keeps_clipboard_changed_after_paste():
    inserter, clipboard, keyboard, _ = make(on_paste=lambda: clipboard.copy_elsewhere("new"))
    inserter.insert("வணக்கம்")
    assert keyboard.pasted == ["வணக்கம்"]
    assert clipboard.content == "new"
    assert "restore" not in clipboard.calls


def test_insert_without_restore_leaves_text():
    inserter, clipboard, keyboard, sleeps = make(restore=False)
    inserter.insert("வணக்கம்")
    assert keyboard.pasted == ["வணக்கம்"]
    assert clipboard.content == "வணக்கம்"
    assert sleeps == []


def test_insert_without_permission_leaves_text_on_clipboard():
    def deny():
        raise PermissionError("no access.")

    inserter, clipboard, _, sleeps = make(on_paste=deny)
    with pytest.raises(PermissionError, match="clipboard"):
        inserter.insert("வணக்கம்")
    assert clipboard.content == "வணக்கம்"
    assert "restore" not in clipboard.calls and sleeps == []


@pytest.fixture
def fake_quartz(monkeypatch):
    calls = types.SimpleNamespace(events=[], posted=[], requests=0, access=True)

    def create(source, keycode, key_down):
        event = {"source": source, "keycode": keycode, "down": key_down, "flags": None}
        calls.events.append(event)
        return event

    def set_flags(event, flags):
        event["flags"] = flags

    def post(tap, event):
        calls.posted.append((tap, event))

    def request():
        calls.requests += 1
        return False

    mod = types.ModuleType("Quartz")
    mod.CGPreflightPostEventAccess = lambda: calls.access
    mod.CGRequestPostEventAccess = request
    mod.CGEventCreateKeyboardEvent = create
    mod.CGEventSetFlags = set_flags
    mod.CGEventPost = post
    mod.kCGEventFlagMaskCommand = 1 << 20
    mod.kCGHIDEventTap = 0
    monkeypatch.setitem(sys.modules, "Quartz", mod)
    return calls


def test_mac_keyboard_posts_cmd_v(fake_quartz):
    MacKeyboard().paste()
    assert [(e["keycode"], e["down"]) for e in fake_quartz.events] == [
        (PASTE_KEYCODE, True),
        (PASTE_KEYCODE, False),
    ]
    # Command only: a held Option key must not turn this into Cmd+Opt+V.
    assert all(e["flags"] == 1 << 20 for e in fake_quartz.events)
    assert [tap for tap, _ in fake_quartz.posted] == [0, 0]
    assert fake_quartz.requests == 0


def test_mac_keyboard_without_access_asks_and_raises(fake_quartz):
    fake_quartz.access = False
    with pytest.raises(PermissionError, match="Accessibility"):
        MacKeyboard().paste()
    assert fake_quartz.requests == 1
    assert fake_quartz.events == [] and fake_quartz.posted == []


@pytest.fixture
def fake_cli_inserter(monkeypatch):
    calls = types.SimpleNamespace(made=[], inserted=[], sleeps=[], error=None)

    class FakeInserter:
        def __init__(self, restore=True):
            calls.made.append(restore)

        def insert(self, text):
            if calls.error:
                raise calls.error
            calls.inserted.append(text)

    monkeypatch.setattr("pesu.inserter.Inserter", FakeInserter)
    monkeypatch.setattr("time.sleep", calls.sleeps.append)
    return calls


def test_cli_paste(fake_cli_inserter):
    result = CliRunner().invoke(app, ["paste", "வணக்கம்"])
    assert result.exit_code == 0, result.output
    assert "Pasted." in result.output
    assert fake_cli_inserter.sleeps == [3.0]
    assert fake_cli_inserter.inserted == ["வணக்கம்"]
    assert fake_cli_inserter.made == [True]

    result = CliRunner().invoke(app, ["paste", "x", "--delay", "0", "--no-restore"])
    assert result.exit_code == 0, result.output
    assert fake_cli_inserter.made[-1] is False


def test_cli_paste_without_permission_exits_1(fake_cli_inserter):
    fake_cli_inserter.error = PermissionError("Allow it in Accessibility.")
    result = CliRunner().invoke(app, ["paste", "x", "--delay", "0"])
    assert result.exit_code == 1
    assert "Accessibility" in result.output
    assert "Pasted." not in result.output
