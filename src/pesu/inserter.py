"""Inserter: paste a string at the current cursor position.

Puts the text on the clipboard, presses Cmd+V, then puts the previous clipboard back.
pyobjc is imported lazily so tests never touch the clipboard or post key events.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

PASTE_KEYCODE = 9  # kVK_ANSI_V
RESTORE_DELAY = 0.5  # seconds to let the focused app read the clipboard before restoring it
TRANSIENT_TYPE = "org.nspasteboard.TransientType"  # asks clipboard managers not to record it

ACCESS_MESSAGE = (
    "Pesu can't send keystrokes. Allow the app running Pesu (for now, your terminal) in "
    "System Settings > Privacy & Security > Accessibility, then run Pesu again."
)


class Clipboard(Protocol):
    def save(self) -> object: ...

    def set_text(self, text: str) -> int:
        """Replace the clipboard with `text`. Returns the change count after the write."""
        ...

    def change_count(self) -> int: ...

    def restore(self, saved: object) -> None: ...


class Keyboard(Protocol):
    def paste(self) -> None:
        """Press Cmd+V in the focused app. Raises PermissionError without Accessibility access."""
        ...


class MacClipboard:
    """The macOS general pasteboard (NSPasteboard)."""

    def _pasteboard(self):
        from AppKit import NSPasteboard

        return NSPasteboard.generalPasteboard()

    def save(self) -> list[dict[str, bytes]]:
        """Snapshot every item and type (text, rich text, images), so restore is exact."""
        items = self._pasteboard().pasteboardItems() or []
        saved = []
        for item in items:
            data = {t: item.dataForType_(t) for t in item.types()}
            saved.append({t: bytes(d) for t, d in data.items() if d is not None})
        return saved

    def set_text(self, text: str) -> int:
        from AppKit import NSData, NSPasteboardItem, NSPasteboardTypeString

        item = NSPasteboardItem.alloc().init()
        item.setString_forType_(text, NSPasteboardTypeString)
        item.setData_forType_(NSData.data(), TRANSIENT_TYPE)
        pasteboard = self._pasteboard()
        pasteboard.clearContents()
        pasteboard.writeObjects_([item])
        return pasteboard.changeCount()

    def change_count(self) -> int:
        return self._pasteboard().changeCount()

    def restore(self, saved: list[dict[str, bytes]]) -> None:
        from AppKit import NSData, NSPasteboardItem

        items = []
        for snapshot in saved:
            item = NSPasteboardItem.alloc().init()
            for t, data in snapshot.items():
                item.setData_forType_(NSData.dataWithBytes_length_(data, len(data)), t)
            items.append(item)
        pasteboard = self._pasteboard()
        pasteboard.clearContents()
        if items:
            pasteboard.writeObjects_(items)


class MacKeyboard:
    """Posts Cmd+V through Quartz. Needs Accessibility permission for the host app."""

    def paste(self) -> None:
        import Quartz

        if not Quartz.CGPreflightPostEventAccess():
            Quartz.CGRequestPostEventAccess()  # shows the system prompt once
            raise PermissionError(ACCESS_MESSAGE)
        for key_down in (True, False):
            event = Quartz.CGEventCreateKeyboardEvent(None, PASTE_KEYCODE, key_down)
            # Set the flags outright so a still-held modifier (e.g. Option) can't leak in.
            Quartz.CGEventSetFlags(event, Quartz.kCGEventFlagMaskCommand)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)


class Inserter:
    """Pastes text at the current cursor position, then restores the previous clipboard."""

    def __init__(
        self,
        clipboard: Clipboard | None = None,
        keyboard: Keyboard | None = None,
        restore: bool = True,
        restore_delay: float = RESTORE_DELAY,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.clipboard = clipboard if clipboard is not None else MacClipboard()
        self.keyboard = keyboard if keyboard is not None else MacKeyboard()
        self.restore = restore
        self.restore_delay = restore_delay
        self.sleep = sleep

    def insert(self, text: str) -> None:
        """Paste `text` at the cursor. Does nothing for empty text.

        On PermissionError the text is left on the clipboard so it can be pasted by hand.
        The previous clipboard is not restored if something else changed it in the meantime.
        """
        if not text:
            return
        saved = self.clipboard.save()
        ours = self.clipboard.set_text(text)
        try:
            self.keyboard.paste()
        except PermissionError as e:
            raise PermissionError(f"{e} The text is on the clipboard: press Cmd+V.") from e
        if self.restore:
            self.sleep(self.restore_delay)
            if self.clipboard.change_count() == ours:
                self.clipboard.restore(saved)
