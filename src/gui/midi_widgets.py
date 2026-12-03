"""
Widget builders for MIDI GUI helper.

Builders for UI components and parameter input widgets.
"""

from typing import Any, Callable, Dict

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QSlider, QSpinBox, QVBoxLayout, QWidget)
from qt_ui_kit import TextEditor, font
from qt_ui_kit.theme import (ACCENT_TEXT, FONT_MONO_SM, FONT_UI, SPACE_LG, SPACE_MD,
                             SPACE_SM, SPACE_XS)

from .qt_support import WidgetVar, set_char_width, set_text_colour

_CENTER = Qt.AlignmentFlag.AlignHCenter
_LEFT = Qt.AlignmentFlag.AlignLeft


def _section(parent: QWidget, title: str) -> QVBoxLayout:
    """LabelFrame equivalent added to `parent`'s layout; returns the section's layout."""
    box = QGroupBox(title)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACE_XS)
    if parent is not None and parent.layout() is not None:
        parent.layout().addWidget(box)
    return layout


def _text_area(height_lines: int, mono: bool) -> TextEditor:
    """Editable text area in the kit colours (the kit's LogView is read-only)."""
    editor = TextEditor()
    editor.setFont(font(FONT_MONO_SM if mono else FONT_UI))
    editor.setFixedHeight(editor.fontMetrics().lineSpacing() * height_lines + 2 * SPACE_SM + 8)
    set_char_width(editor, 60, fixed=False)
    return editor


def _spinbox(value: int) -> tuple:
    spin = QSpinBox()
    spin.setRange(0, 127)
    spin.setValue(value)
    set_char_width(spin, 10)
    return spin, WidgetVar(spin.value, lambda v: spin.setValue(int(v)))


class EffectInfoBuilder:
    """Builds UI components for displaying and editing effect information."""

    @staticmethod
    def build_info_section(parent: QWidget, command_callback: Callable = None) -> Dict[str, Any]:
        """
        Build the effect information display section.

        Returns:
            Dictionary with widget references
        """
        widgets = {}

        # Info frame
        info = _section(parent, "Effect Information")

        info.addWidget(QLabel("Name:"), 0, _LEFT)
        name_label = QLabel("(No effect selected)")
        set_text_colour(name_label, ACCENT_TEXT)
        name_label.setContentsMargins(SPACE_LG, 0, 0, 0)
        info.addWidget(name_label, 0, _LEFT)
        widgets['name_label'] = name_label

        info.addWidget(QLabel("MIDI CC:"), 0, _LEFT)
        cc_label = QLabel("")
        cc_label.setContentsMargins(SPACE_LG, 0, 0, 0)
        info.addWidget(cc_label, 0, _LEFT)
        widgets['cc_label'] = cc_label

        info.addSpacing(SPACE_MD)
        info.addWidget(QLabel("Description:"), 0, _LEFT)
        desc_text = _text_area(4, mono=False)
        desc_text.setLineWrapMode(TextEditor.LineWrapMode.WidgetWidth)
        info.addWidget(desc_text, 1)
        widgets['desc_text'] = desc_text

        return widgets

    @staticmethod
    def build_value_input_section(parent: QWidget) -> Dict[str, Any]:
        """
        Build the value input section for sending MIDI values.

        Returns:
            Dictionary with widget references
        """
        widgets = {}

        section = _section(parent, "Send MIDI Value")

        section.addWidget(QLabel("Value (0-127):"), 0, _LEFT)

        slider_row = QHBoxLayout()
        slider_row.setSpacing(SPACE_XS)
        section.addLayout(slider_row)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 127)
        slider.setValue(0)
        slider_row.addWidget(slider, 1)
        widgets['value_var'] = WidgetVar(slider.value, lambda v: slider.setValue(int(v)))
        widgets['slider'] = slider

        value_label = QLabel("0")
        # The Tk version passed width=5 to pack(), which raised TclError; here the
        # label simply gets the intended 5-character width.
        value_label.setFixedWidth(value_label.fontMetrics().averageCharWidth() * 5)
        slider_row.addWidget(value_label)
        widgets['value_label'] = value_label

        def update_label(val):
            value_label.setText(str(val))

        slider.valueChanged.connect(update_label)

        entry_row = QHBoxLayout()
        entry_row.setSpacing(SPACE_XS)
        section.addLayout(entry_row)
        entry_row.addWidget(QLabel("Or enter value:"))
        entry = QLineEdit()
        set_char_width(entry, 10)
        entry_row.addWidget(entry)
        entry_row.addStretch(1)
        widgets['value_entry'] = entry

        section.addSpacing(SPACE_SM)
        send_btn = QPushButton("Send MIDI CC")
        section.addWidget(send_btn, 0, _CENTER)
        widgets['send_btn'] = send_btn

        return widgets

    @staticmethod
    def build_note_input_section(parent: QWidget) -> Dict[str, Any]:
        """
        Build the note input section for MIDI note messages.

        Returns:
            Dictionary with widget references
        """
        widgets = {}

        section = _section(parent, "Send MIDI Note")

        section.addWidget(QLabel("Note Number (0-127):"), 0, _LEFT)
        note_spin, note_var = _spinbox(60)
        section.addWidget(note_spin, 0, _LEFT)
        widgets['note_var'] = note_var

        section.addWidget(QLabel("Velocity (0-127):"), 0, _LEFT)
        velocity_spin, velocity_var = _spinbox(100)
        section.addWidget(velocity_spin, 0, _LEFT)
        widgets['velocity_var'] = velocity_var

        send_note_btn = QPushButton("Send Note")
        section.addWidget(send_note_btn, 0, _CENTER)
        widgets['send_note_btn'] = send_note_btn

        return widgets

    @staticmethod
    def build_status_section(parent: QWidget) -> Dict[str, Any]:
        """
        Build the status display section.

        Returns:
            Dictionary with widget references
        """
        widgets = {}

        section = _section(parent, "Status")

        status_text = _text_area(5, mono=True)
        section.addWidget(status_text, 1)
        widgets['status_text'] = status_text

        clear_btn = QPushButton("Clear Status")
        section.addWidget(clear_btn, 0, _CENTER)
        widgets['clear_btn'] = clear_btn

        return widgets
