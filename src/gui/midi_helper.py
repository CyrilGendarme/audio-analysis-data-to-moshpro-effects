"""
GUI helper for configuring and sending MIDI messages to MoshPro.

Effects are loaded dynamically from available_moshpro_effects.py.
Each effect is expected to be defined as a module-level constant containing
a list of MoshProEffect objects.
"""

import re
from pathlib import Path
from typing import Dict, List, Optional

import mido
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QGridLayout,
                             QGroupBox, QHBoxLayout, QLabel, QMainWindow,
                             QMessageBox, QPushButton, QRadioButton, QSpinBox,
                             QWidget)
from qt_ui_kit import accent_button, dim_label
from qt_ui_kit.theme import ACCENT_TEXT, SPACE_LG, SPACE_MD, SPACE_SM

from ..effects import available as available_moshpro_effects
from ..effects import get_all_channel_code_pairs
from ..midi.ports import get_midi_output_matching_regex  # noqa: F401 (re-exported)
from ..types import MoshProEffect
from .qt_support import (WidgetVar, ensure_app, install_excepthook,
                         set_char_width, set_text_colour)




class MIDIHelperGUI(QMainWindow):
    """GUI for MIDI message configuration and sending."""

    def __init__(
        self,
        midi_port_name: str = "Audio Analysis To Moshpro",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.root = self  # the main window (was the Tk root)
        self.setWindowTitle("MoshPro MIDI Mapper - Configuration Helper")
        self.resize(600, 600)

        self.midi_port_name = midi_port_name

        # Load effects directly from available_moshpro_effects.py
        self.moshpro_effects: Dict[str, MoshProEffect] = self._load_moshpro_effects()

        self.selected_effect: Optional[MoshProEffect] = None

        self._setup_ui()
        self._populate_effect_combo()

    def _load_moshpro_effects(self) -> Dict[str, MoshProEffect]:
        """
        Discover all MoshProEffect definitions from available_moshpro_effects.py.

        Example:

            HUE_CYCLE = [
                MoshProEffect(
                    effect_name="hue cycle",
                    channel=0,
                    midi_code=1,
                ),
            ]

        Returns:
            Dictionary mapping the Python constant name to MoshProEffect.
        """
        effects: Dict[str, MoshProEffect] = {}

        for name in dir(available_moshpro_effects):
            # Only inspect uppercase constants.
            if not name.isupper():
                continue

            value = getattr(available_moshpro_effects, name)

            # Effects are defined as lists of MoshProEffect objects.
            if not isinstance(value, list):
                continue

            for effect in value:
                if isinstance(effect, MoshProEffect):
                    effects[name] = effect
                    break

        return effects

    def _populate_effect_combo(self):
        """Populate the combobox with effect_name values."""

        effect_names = [effect.effect_name for effect in self.moshpro_effects.values()]

        self.config_combo.clear()
        self.config_combo.addItems(effect_names)

        if effect_names:
            self.config_combo.setCurrentIndex(0)
            self._on_effect_selected()

    @staticmethod
    def _spinbox(low: int, high: int, value: int) -> tuple:
        """Spin box and its get()/set() accessor (string values, as before the Qt port)."""
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        set_char_width(spin, 10)
        return spin, WidgetVar(lambda: str(spin.value()), lambda v: spin.setValue(int(v)))

    @staticmethod
    def _value_label() -> QLabel:
        label = QLabel("-")
        set_text_colour(label, ACCENT_TEXT)
        return label

    def _setup_ui(self):
        """Create the GUI components."""

        # Main frame
        main_frame = QWidget()
        self.setCentralWidget(main_frame)
        main = QGridLayout(main_frame)
        main.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        main.setHorizontalSpacing(SPACE_SM)
        main.setVerticalSpacing(SPACE_MD)
        main.setColumnStretch(1, 1)

        # ================================================================
        # MoshPro Effect Selection
        # ================================================================

        main.addWidget(QLabel("MoshPro Effect:"), 0, 0)

        self.config_combo = QComboBox()
        set_char_width(self.config_combo, 40, fixed=False)
        main.addWidget(self.config_combo, 0, 1)
        self.config_var = WidgetVar(self.config_combo.currentText, self.config_combo.setCurrentText)

        self.config_combo.activated.connect(lambda _index: self._on_effect_selected())

        # ================================================================
        # MIDI Configuration
        # ================================================================

        config_frame = QGroupBox("MIDI Configuration")
        main.addWidget(config_frame, 2, 0, 1, 2)
        config = QGridLayout(config_frame)
        config.setContentsMargins(0, 0, 0, 0)
        config.setHorizontalSpacing(SPACE_MD)
        config.setVerticalSpacing(SPACE_SM)
        config.setColumnStretch(3, 1)

        # Channel
        config.addWidget(QLabel("Channel:"), 0, 0)
        channel_spin, self.channel_var = self._spinbox(0, 15, 0)
        config.addWidget(channel_spin, 0, 1)

        # Type
        config.addWidget(QLabel("Type:"), 1, 0)
        type_row = QHBoxLayout()
        type_row.setSpacing(SPACE_SM)
        self._type_group = QButtonGroup(config_frame)
        self._type_buttons = {}
        for value, text in (("Note", "Note (Trigger)"), ("CC", "CC (Continuous)")):
            button = QRadioButton(text)
            self._type_group.addButton(button)
            self._type_buttons[value] = button
            type_row.addWidget(button)
        type_row.addStretch(1)
        config.addLayout(type_row, 1, 1, 1, 3)
        self._create_type_var()
        self._type_group.buttonClicked.connect(lambda _button: self._update_type_display())

        # MIDI Note / CC
        config.addWidget(QLabel("Note/CC #:"), 2, 0)
        note_spin, self.note_var = self._spinbox(0, 127, 0)
        config.addWidget(note_spin, 2, 1)
        self.note_label = QLabel("(CC# 0-119)")
        config.addWidget(self.note_label, 2, 2)

        # Velocity / Value
        config.addWidget(QLabel("Velocity/Value:"), 3, 0)
        velocity_spin, self.velocity_var = self._spinbox(0, 127, 100)
        config.addWidget(velocity_spin, 3, 1)
        self.velocity_label = QLabel("(CC value 0-127)")
        config.addWidget(self.velocity_label, 3, 2)

        # ================================================================
        # Effect Details
        # ================================================================

        info_frame = QGroupBox("Effect Details")
        main.addWidget(info_frame, 3, 0, 1, 2)
        info = QGridLayout(info_frame)
        info.setContentsMargins(0, 0, 0, 0)
        info.setHorizontalSpacing(SPACE_MD)
        info.setVerticalSpacing(SPACE_SM)
        info.setColumnStretch(1, 1)

        info.addWidget(QLabel("Effect Name:"), 0, 0)
        self.event_name_label = self._value_label()
        info.addWidget(self.event_name_label, 0, 1)

        info.addWidget(QLabel("MIDI Code:"), 1, 0)
        self.midi_code_label = self._value_label()
        info.addWidget(self.midi_code_label, 1, 1)

        info.addWidget(QLabel("Channel:"), 2, 0)
        self.effect_channel_label = self._value_label()
        info.addWidget(self.effect_channel_label, 2, 1)

        # ================================================================
        # Buttons
        # ================================================================

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, SPACE_LG - SPACE_MD, 0, 0)
        buttons.addWidget(accent_button("Send MIDI Message", on_click=self._send_midi))
        buttons.addStretch(1)
        exit_btn = QPushButton("Exit")
        exit_btn.clicked.connect(lambda _checked=False: QApplication.quit())
        buttons.addWidget(exit_btn)
        main.addLayout(buttons, 4, 0, 1, 2)

        # ================================================================
        # Status Bar
        # ================================================================

        self.status_label = dim_label(f"Ready | Port: {self.midi_port_name}")
        main.addWidget(self.status_label, 5, 0, 1, 2)
        main.setRowStretch(6, 1)

    def _create_type_var(self):
        """Create the MIDI type variable (radio buttons Note / CC, CC by default)."""

        def get():
            return next((v for v, b in self._type_buttons.items() if b.isChecked()), "")

        def set_(value):
            if value in self._type_buttons:
                self._type_buttons[value].setChecked(True)

        self.type_var = WidgetVar(get, set_)
        self.type_var.set("CC")
        return self.type_var

    def _on_effect_selected(self, event=None):
        """
        Handle effect selection.

        Looks up the selected effect_name in the dynamically loaded
        MoshProEffect definitions.
        """

        effect_name = self.config_var.get()

        if not effect_name:
            self._clear_effect_info()
            return

        for effect in self.moshpro_effects.values():
            if effect.effect_name == effect_name:
                self.selected_effect = effect
                self._populate_from_effect(effect)
                return

        self._clear_effect_info()

    def _populate_from_effect(self, effect: MoshProEffect):
        """Populate MIDI fields from the selected MoshProEffect."""

        # Channel
        self.channel_var.set(str(effect.channel))

        # MIDI code
        if effect.midi_code is not None:
            self.note_var.set(str(effect.midi_code))

        # All effects in available_moshpro_effects.py currently use
        # continuous CC messages.
        self.type_var.set("CC")
        self._update_type_display()

        # Default CC value
        self.velocity_var.set("127")

        # Effect details
        self.event_name_label.setText(effect.effect_name)

        self.midi_code_label.setText(str(effect.midi_code))

        self.effect_channel_label.setText(str(effect.channel))

        self._update_status(
            f"Selected effect: {effect.effect_name} " f"(CC #{effect.midi_code})"
        )

    def _clear_effect_info(self):
        """Clear effect information displays."""

        self.event_name_label.setText("-")
        self.midi_code_label.setText("-")
        self.effect_channel_label.setText("-")

        self.selected_effect = None

    def _update_type_display(self):
        """Update labels based on MIDI type selection."""

        is_cc = self.type_var.get() == "CC"

        if is_cc:
            self.note_label.setText("(CC# 0-119)")
            self.velocity_label.setText("(CC value 0-127)")
        else:
            self.note_label.setText("(C4 = 60, range 0-127)")
            self.velocity_label.setText("(Velocity 0-127)")

    def _send_midi(self):
        """Send the configured MIDI message via the loopMIDI port."""

        try:
            channel = int(self.channel_var.get())
            note_cc = int(self.note_var.get())
            velocity = int(self.velocity_var.get())
            msg_type = self.type_var.get()

            # Validate ranges
            if not 0 <= channel <= 15:
                QMessageBox.critical(
                    self,
                    "Error",
                    "Channel must be 0-15",
                )
                return

            if not 0 <= note_cc <= 127:
                QMessageBox.critical(
                    self,
                    "Error",
                    "Note/CC must be 0-127",
                )
                return

            if not 0 <= velocity <= 127:
                QMessageBox.critical(
                    self,
                    "Error",
                    "Velocity/Value must be 0-127",
                )
                return

            # Create MIDI message
            if msg_type == "Note":
                msg = mido.Message(
                    "note_on",
                    note=note_cc,
                    velocity=velocity,
                    channel=channel,
                )
            else:
                msg = mido.Message(
                    "control_change",
                    control=note_cc,
                    value=velocity,
                    channel=channel,
                )

            # Find MIDI output port
            actual_port_name = None
            available_outputs = mido.get_output_names()

            # Exact match first
            if self.midi_port_name in available_outputs:
                actual_port_name = self.midi_port_name
            else:
                # Regex fallback
                actual_port_name = get_midi_output_matching_regex(
                    re.escape(self.midi_port_name).replace(
                        "\\ ",
                        "\\s*",
                    )
                )

            if not actual_port_name:
                error_msg = f"Cannot connect to '{self.midi_port_name}'"

                if available_outputs:
                    error_msg += "\n\nAvailable ports:\n" + "\n".join(
                        f"  • {name}" for name in available_outputs
                    )
                    error_msg += (
                        "\n\nEnsure loopMIDI is running " "and the port is created."
                    )
                else:
                    error_msg += (
                        "\n\nNo MIDI ports found. " "Is loopMIDI installed and running?"
                    )

                QMessageBox.critical(
                    self,
                    "MIDI Connection Error",
                    error_msg,
                )

                self._update_status("✗ Failed to find MIDI port")

                return

            # Send MIDI
            try:
                with mido.open_output(actual_port_name) as port:
                    port.send(msg)

                self._update_status(
                    f"✓ Sent {msg_type} #{note_cc} "
                    f"on channel {channel} "
                    f"via {actual_port_name}"
                )

            except (IOError, OSError) as e:
                QMessageBox.critical(
                    self,
                    "MIDI Send Error",
                    f"Failed to send MIDI message:\n{str(e)}",
                )

                self._update_status(f"✗ Failed to send: {str(e)}")

                return

            # # Confirmation
            # msg_desc = (
            #     f"{msg_type} #{note_cc}, " f"value {velocity} " f"on channel {channel}"
            # )

            # QMessageBox.information(
            #     "MIDI Sent",
            #     f"Message sent to '{self.midi_port_name}':\n"
            #     f"{msg_desc}\n\n"
            #     f"MoshPro can now learn this mapping!",
            # )

        except ValueError:
            QMessageBox.critical(
                self,
                "Error",
                "Invalid MIDI parameters",
            )

    def _update_status(self, message: str):
        """Update the status bar message."""

        self.status_label.setText(message)
        self.status_label.repaint()


def launch_gui(
    midi_port_name: str = "Audio Analysis To Moshpro",
):
    """
    Launch the MIDI Helper GUI.

    Args:
        midi_port_name:
            Name of the loopMIDI virtual port to send messages to.
    """

    app = ensure_app()
    install_excepthook()

    gui = MIDIHelperGUI(
        midi_port_name,
    )
    # Free the window on close, while the QApplication still exists
    gui.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    gui.show()

    app.exec()


if __name__ == "__main__":
    launch_gui()
