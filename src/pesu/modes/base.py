"""Formatter interface: (text, mode) -> str. One subclass per mode."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar


class Formatter(ABC):
    """Turns raw transcriber text into the text to paste for one mode."""

    name: ClassVar[str]

    def load(self) -> None:
        """Load any model the mode needs, so the first `format()` is fast. Default: nothing."""
        return None

    @abstractmethod
    def format(self, text: str) -> str: ...
