"""
Small PyQt6 helpers shared by the GUI modules (on top of the qt_ui_kit theme).

- `ensure_app()`: the QApplication (created and themed on first use).
- `install_excepthook()`: log exceptions raised in slots instead of aborting
  (PyQt aborts on an unhandled slot exception unless sys.excepthook is replaced).
- `WidgetVar`: get()/set() access to a widget's value, the shape the callers
  used with the former Tk variables.
- `set_text_colour()`: colour-only label tone (kit roles also change the font).
- `set_char_width()`: width in characters, like the Tk `width=` option.
"""

import logging
import sys
from typing import Any, Callable

from PyQt6.QtWidgets import QApplication, QWidget
from qt_ui_kit import apply_theme

logger = logging.getLogger(__name__)


# Keeps a QApplication created here alive even when the caller drops the return value
# (e.g. the connection error dialog shown from the headless runtime).
_app = None


def ensure_app() -> QApplication:
    """The running QApplication; created and given the kit theme if there is none."""
    global _app
    app = QApplication.instance()
    if app is None:
        app = _app = QApplication(sys.argv[:1])
        apply_theme(app)
    return app


def install_excepthook() -> None:
    """Log uncaught exceptions (e.g. in a button handler) and keep the window running."""

    def hook(exc_type, exc, tb):
        logger.error("Unhandled exception in the GUI", exc_info=(exc_type, exc, tb))

    sys.excepthook = hook


class WidgetVar:
    """get()/set() bound to a widget's value (stands in for a Tk variable)."""

    def __init__(self, getter: Callable[[], Any], setter: Callable[[Any], None]):
        self._getter = getter
        self._setter = setter

    def get(self) -> Any:
        return self._getter()

    def set(self, value: Any) -> None:
        self._setter(value)


def set_text_colour(widget: QWidget, colour: str) -> None:
    """Text colour only (a theme token such as theme.SUCCESS), keeping the font."""
    widget.setStyleSheet(f"color: {colour};")


def set_char_width(widget: QWidget, chars: int, fixed: bool = True) -> None:
    """Width for `chars` average characters plus the input padding."""
    width = widget.fontMetrics().averageCharWidth() * chars + 32
    if fixed:
        widget.setFixedWidth(width)
    else:
        widget.setMinimumWidth(width)
