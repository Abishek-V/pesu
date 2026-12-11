import sys
import types

import pytest

from pesu.hotkey import (
    LEFT_OPTION,
    M_KEY,
    RIGHT_OPTION,
    RIGHT_OPTION_FLAG,
    Action,
    HotkeyState,
    HotkeyTap,
    check_permissions,
)

A_KEY = 0
OPTION_FLAGS = 0x80000  # kCGEventFlagMaskAlternate, set for either Option key


def held_state():
    state = HotkeyState()
    assert state.flags_changed(RIGHT_OPTION, OPTION_FLAGS | RIGHT_OPTION_FLAG) is Action.PRESS
    return state


def test_right_option_press_and_release():
    state = HotkeyState()
    assert state.flags_changed(RIGHT_OPTION, OPTION_FLAGS | RIGHT_OPTION_FLAG) is Action.PRESS
    assert state.flags_changed(RIGHT_OPTION, OPTION_FLAGS | RIGHT_OPTION_FLAG) is None
    assert state.flags_changed(RIGHT_OPTION, 0) is Action.RELEASE
    assert state.flags_changed(RIGHT_OPTION, 0) is None


def test_left_option_is_ignored():
    state = HotkeyState()
    assert state.flags_changed(LEFT_OPTION, OPTION_FLAGS) is None
    assert not state.held
    # Right Option released while Left Option is still down: Option flag stays, device flag goes.
    state = held_state()
    assert state.flags_changed(RIGHT_OPTION, OPTION_FLAGS) is Action.RELEASE


def test_m_while_held_cycles_and_is_swallowed():
    state = held_state()
    assert state.key_down(M_KEY, autorepeat=False) == (Action.CYCLE, True)
    assert state.key_down(M_KEY, autorepeat=True) == (None, True)
    assert state.key_up(M_KEY) is True


def test_keys_pass_through_when_not_held():
    state = HotkeyState()
    assert state.key_down(M_KEY, autorepeat=False) == (None, False)
    assert state.key_down(A_KEY, autorepeat=False) == (None, False)
    assert state.key_up(M_KEY) is False


def test_other_key_while_held_is_a_chord_and_passes_through():
    state = held_state()
    assert state.key_down(A_KEY, autorepeat=False) == (Action.CHORD, False)
    assert state.key_up(A_KEY) is False


@pytest.fixture
def fake_quartz(monkeypatch):
    calls = types.SimpleNamespace(
        enabled=[], requests=[], post_access=True, listen_access=True, tap=object()
    )
    mod = types.ModuleType("Quartz")
    mod.kCGEventFlagsChanged, mod.kCGEventKeyDown, mod.kCGEventKeyUp = 12, 10, 11
    mod.kCGEventTapDisabledByTimeout, mod.kCGEventTapDisabledByUserInput = -2, -1
    mod.kCGKeyboardEventKeycode, mod.kCGKeyboardEventAutorepeat = 9, 8
    mod.CGEventGetIntegerValueField = lambda event, field: event[field]
    mod.CGEventGetFlags = lambda event: event["flags"]
    mod.CGEventTapEnable = lambda tap, on: calls.enabled.append((tap, on))
    mod.CGPreflightPostEventAccess = lambda: calls.post_access
    mod.CGPreflightListenEventAccess = lambda: calls.listen_access
    mod.CGRequestPostEventAccess = lambda: calls.requests.append("post")
    mod.CGRequestListenEventAccess = lambda: calls.requests.append("listen")
    monkeypatch.setitem(sys.modules, "Quartz", mod)
    return calls


def event(keycode, flags=0, autorepeat=0):
    return {9: keycode, 8: autorepeat, "flags": flags}


def test_tap_swallows_m_and_passes_other_events(fake_quartz):
    actions = []
    tap = HotkeyTap(actions.append)
    press = event(RIGHT_OPTION, OPTION_FLAGS | RIGHT_OPTION_FLAG)
    m_down, m_up, a_down = event(M_KEY), event(M_KEY), event(A_KEY)
    release = event(RIGHT_OPTION, 0)

    assert tap._callback(None, 12, press, None) is press
    assert tap._callback(None, 10, m_down, None) is None
    assert tap._callback(None, 11, m_up, None) is None
    assert tap._callback(None, 10, a_down, None) is a_down
    assert tap._callback(None, 12, release, None) is release
    assert tap._callback(None, 10, m_down, None) is m_down
    assert actions == [Action.PRESS, Action.CYCLE, Action.CHORD, Action.RELEASE]


def test_tap_reenables_itself_when_disabled(fake_quartz):
    tap = HotkeyTap(lambda action: None)
    tap._tap = fake_quartz.tap
    marker = object()
    assert tap._callback(None, -2, marker, None) is marker
    assert tap._callback(None, -1, marker, None) is marker
    assert fake_quartz.enabled == [(fake_quartz.tap, True)] * 2


def test_tap_passes_key_on_if_handler_fails(fake_quartz):
    def boom(action):
        raise RuntimeError("bug")

    tap = HotkeyTap(boom)
    tap.state.held = True
    m_down = event(M_KEY)
    assert tap._callback(None, 10, m_down, None) is m_down


def test_check_permissions_passes_when_granted(fake_quartz):
    check_permissions()
    assert fake_quartz.requests == []


@pytest.mark.parametrize(
    ("post", "listen", "panes", "requests"),
    [
        (False, True, ["Accessibility"], ["post"]),
        (True, False, ["Input Monitoring"], ["listen"]),
        (False, False, ["Accessibility", "Input Monitoring"], ["post", "listen"]),
    ],
)
def test_check_permissions_names_missing_panes(fake_quartz, post, listen, panes, requests):
    fake_quartz.post_access, fake_quartz.listen_access = post, listen
    with pytest.raises(PermissionError) as e:
        check_permissions()
    for pane in panes:
        assert pane in str(e.value)
    assert fake_quartz.requests == requests
