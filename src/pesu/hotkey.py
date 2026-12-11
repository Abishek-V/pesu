"""Global hotkey: hold Right Option to dictate, Right Option+M to switch mode.

A Quartz event tap on the main thread reads raw key codes (no keyboard-layout lookups, which
crash off the main thread on macOS 14+). Quartz is imported lazily so tests never touch the OS.
"""

from __future__ import annotations

import enum
import sys
from collections.abc import Callable

RIGHT_OPTION = 61  # kVK_RightOption
LEFT_OPTION = 58  # kVK_Option
M_KEY = 46  # kVK_ANSI_M
RIGHT_OPTION_FLAG = 0x40  # NX_DEVICERALTKEYMASK: set only while Right Option is down

PANES = {
    "accessibility": "Accessibility",
    "input_monitoring": "Input Monitoring",
}


class Action(enum.Enum):
    PRESS = "press"  # Right Option went down
    RELEASE = "release"  # Right Option went up
    CYCLE = "cycle"  # Right Option+M
    CHORD = "chord"  # another key while Right Option is held


class HotkeyState:
    """Turns raw key events into actions. Pure logic, no OS calls."""

    def __init__(self) -> None:
        self.held = False

    def flags_changed(self, keycode: int, flags: int) -> Action | None:
        if keycode != RIGHT_OPTION:
            return None
        down = bool(flags & RIGHT_OPTION_FLAG)
        if down == self.held:
            return None
        self.held = down
        return Action.PRESS if down else Action.RELEASE

    def key_down(self, keycode: int, autorepeat: bool) -> tuple[Action | None, bool]:
        """Return (action, swallow). A swallowed key never reaches the focused app."""
        if not self.held:
            return None, False
        if keycode == M_KEY:
            return (None if autorepeat else Action.CYCLE), True
        return Action.CHORD, False

    def key_up(self, keycode: int) -> bool:
        """Return whether to swallow this key-up."""
        return self.held and keycode == M_KEY


def check_permissions() -> None:
    """Raise PermissionError naming every missing privacy pane, after asking macOS to prompt."""
    import Quartz

    missing = []
    if not Quartz.CGPreflightPostEventAccess():
        Quartz.CGRequestPostEventAccess()
        missing.append(PANES["accessibility"])
    if not Quartz.CGPreflightListenEventAccess():
        Quartz.CGRequestListenEventAccess()
        missing.append(PANES["input_monitoring"])
    if missing:
        raise PermissionError(_permission_message(missing))


def _permission_message(panes: list[str]) -> str:
    names = " and ".join(panes)
    return (
        f"Pesu needs {names} permission. In System Settings > Privacy & Security > {names}, "
        "enable the app running Pesu (your terminal), then quit and reopen the terminal."
    )


class HotkeyTap:
    """A Quartz event tap that reports actions and swallows Right Option+M."""

    def __init__(self, on_action: Callable[[Action], None]) -> None:
        self.on_action = on_action
        self.state = HotkeyState()
        self._tap = None

    def run(self) -> None:
        """Listen until interrupted (Ctrl+C raises KeyboardInterrupt). Call on the main thread."""
        import Quartz

        mask = (
            Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged)
            | Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
            | Quartz.CGEventMaskBit(Quartz.kCGEventKeyUp)
        )
        self._tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionDefault,
            mask,
            self._callback,
            None,
        )
        if self._tap is None:
            raise PermissionError(_permission_message(list(PANES.values())))
        source = Quartz.CFMachPortCreateRunLoopSource(None, self._tap, 0)
        Quartz.CFRunLoopAddSource(
            Quartz.CFRunLoopGetCurrent(), source, Quartz.kCFRunLoopCommonModes
        )
        Quartz.CGEventTapEnable(self._tap, True)
        while True:
            # Short slices give Python a chance to deliver Ctrl+C.
            Quartz.CFRunLoopRunInMode(Quartz.kCFRunLoopDefaultMode, 0.5, False)

    def _callback(self, proxy, event_type, event, refcon):
        try:
            return self._handle(event_type, event)
        except Exception as e:  # never eat the user's typing because of a bug
            print(f"hotkey error: {e}", file=sys.stderr)
            return event

    def _handle(self, event_type, event):
        import Quartz

        if event_type in (
            Quartz.kCGEventTapDisabledByTimeout,
            Quartz.kCGEventTapDisabledByUserInput,
        ):
            Quartz.CGEventTapEnable(self._tap, True)
            return event

        keycode = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
        swallow = False
        action = None
        if event_type == Quartz.kCGEventFlagsChanged:
            action = self.state.flags_changed(keycode, Quartz.CGEventGetFlags(event))
        elif event_type == Quartz.kCGEventKeyDown:
            autorepeat = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGKeyboardEventAutorepeat
            )
            action, swallow = self.state.key_down(keycode, bool(autorepeat))
        elif event_type == Quartz.kCGEventKeyUp:
            swallow = self.state.key_up(keycode)

        if action is not None:
            self.on_action(action)
        return None if swallow else event
