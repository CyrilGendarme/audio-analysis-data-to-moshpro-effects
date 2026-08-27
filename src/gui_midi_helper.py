"""
GUI helper for configuring and sending MIDI messages to MoshPro.

Effects are loaded dynamically from available_moshpro_effects.py.
Each effect is expected to be defined as a module-level constant containing
a list of MoshProEffect objects.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from typing import Dict, List, Optional
import re

import mido

from src.types import MoshProEffect
from src.effects import get_all_channel_code_pairs
from src.effects import available as available_moshpro_effects


def get_midi_output_matching_regex(regex_pattern: str) -> Optional[str]:
    """
    Find a MIDI output port name matching the given regex pattern.
    """
    output_names = mido.get_output_names()
    pattern = re.compile(regex_pattern, re.IGNORECASE)

    for name in output_names:
        if pattern.search(name):
            return name

    return None


class MIDIHelperGUI:
    """GUI for MIDI message configuration and sending."""

    def __init__(
        self,
        root: tk.Tk,
        midi_port_name: str = "Audio Analysis To Moshpro",
    ):
        self.root = root
        self.root.title("MoshPro MIDI Mapper - Configuration Helper")
        self.root.geometry("600x550")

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

        self.config_combo["values"] = effect_names

        if effect_names:
            self.config_combo.current(0)
            self._on_effect_selected()

    def _setup_ui(self):
        """Create the GUI components."""

        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main_frame.columnconfigure(1, weight=1)

        # ================================================================
        # MoshPro Effect Selection
        # ================================================================

        ttk.Label(
            main_frame,
            text="MoshPro Effect:",
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=5,
        )

        self.config_var = tk.StringVar()

        self.config_combo = ttk.Combobox(
            main_frame,
            textvariable=self.config_var,
            state="readonly",
            width=40,
        )

        self.config_combo.grid(
            row=0,
            column=1,
            sticky="ew",
            pady=5,
        )

        self.config_combo.bind(
            "<<ComboboxSelected>>",
            self._on_effect_selected,
        )

        # ================================================================
        # MIDI Configuration
        # ================================================================

        config_frame = ttk.LabelFrame(
            main_frame,
            text="MIDI Configuration",
            padding="10",
        )

        config_frame.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=10,
        )

        config_frame.columnconfigure(1, weight=1)

        # Channel
        ttk.Label(
            config_frame,
            text="Channel:",
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=5,
        )

        self.channel_var = tk.StringVar(value="0")

        channel_spin = ttk.Spinbox(
            config_frame,
            from_=0,
            to=15,
            textvariable=self.channel_var,
            width=10,
        )

        channel_spin.grid(
            row=0,
            column=1,
            sticky="w",
            pady=5,
        )

        # Type
        ttk.Label(
            config_frame,
            text="Type:",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=5,
        )

        type_frame = ttk.Frame(config_frame)
        type_frame.grid(
            row=1,
            column=1,
            sticky="w",
            pady=5,
        )

        ttk.Radiobutton(
            type_frame,
            text="Note (Trigger)",
            variable=(
                self.type_var
                if hasattr(self, "type_var")
                else (self._create_type_var())
            ),
            value="Note",
            command=self._update_type_display,
        ).pack(
            side="left",
            padx=5,
        )

        ttk.Radiobutton(
            type_frame,
            text="CC (Continuous)",
            variable=self.type_var,
            value="CC",
            command=self._update_type_display,
        ).pack(
            side="left",
            padx=5,
        )

        # MIDI Note / CC
        ttk.Label(
            config_frame,
            text="Note/CC #:",
        ).grid(
            row=2,
            column=0,
            sticky="w",
            pady=5,
        )

        self.note_var = tk.StringVar(value="0")

        note_spin = ttk.Spinbox(
            config_frame,
            from_=0,
            to=127,
            textvariable=self.note_var,
            width=10,
        )

        note_spin.grid(
            row=2,
            column=1,
            sticky="w",
            pady=5,
        )

        self.note_label = ttk.Label(
            config_frame,
            text="(CC# 0-119)",
        )

        self.note_label.grid(
            row=2,
            column=2,
            sticky="w",
            padx=10,
            pady=5,
        )

        # Velocity / Value
        ttk.Label(
            config_frame,
            text="Velocity/Value:",
        ).grid(
            row=3,
            column=0,
            sticky="w",
            pady=5,
        )

        self.velocity_var = tk.StringVar(value="100")

        velocity_spin = ttk.Spinbox(
            config_frame,
            from_=0,
            to=127,
            textvariable=self.velocity_var,
            width=10,
        )

        velocity_spin.grid(
            row=3,
            column=1,
            sticky="w",
            pady=5,
        )

        self.velocity_label = ttk.Label(
            config_frame,
            text="(CC value 0-127)",
        )

        self.velocity_label.grid(
            row=3,
            column=2,
            sticky="w",
            padx=10,
            pady=5,
        )

        # ================================================================
        # Effect Details
        # ================================================================

        info_frame = ttk.LabelFrame(
            main_frame,
            text="Effect Details",
            padding="10",
        )

        info_frame.grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=10,
        )

        info_frame.columnconfigure(1, weight=1)

        ttk.Label(
            info_frame,
            text="Effect Name:",
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=3,
        )

        self.event_name_label = ttk.Label(
            info_frame,
            text="-",
            foreground="blue",
        )

        self.event_name_label.grid(
            row=0,
            column=1,
            sticky="w",
            pady=3,
        )

        ttk.Label(
            info_frame,
            text="MIDI Code:",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=3,
        )

        self.midi_code_label = ttk.Label(
            info_frame,
            text="-",
            foreground="blue",
        )

        self.midi_code_label.grid(
            row=1,
            column=1,
            sticky="w",
            pady=3,
        )

        ttk.Label(
            info_frame,
            text="Channel:",
        ).grid(
            row=2,
            column=0,
            sticky="w",
            pady=3,
        )

        self.effect_channel_label = ttk.Label(
            info_frame,
            text="-",
            foreground="blue",
        )

        self.effect_channel_label.grid(
            row=2,
            column=1,
            sticky="w",
            pady=3,
        )

        # ================================================================
        # Buttons
        # ================================================================

        button_frame = ttk.Frame(main_frame)

        button_frame.grid(
            row=4,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=15,
        )

        ttk.Button(
            button_frame,
            text="Send MIDI Message",
            command=self._send_midi,
        ).pack(
            side="left",
            padx=5,
        )

        ttk.Button(
            button_frame,
            text="Exit",
            command=self.root.quit,
        ).pack(
            side="right",
            padx=5,
        )

        # ================================================================
        # Status Bar
        # ================================================================

        self.status_var = tk.StringVar(value=f"Ready | Port: {self.midi_port_name}")

        status_bar = ttk.Label(
            main_frame,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
        )

        status_bar.grid(
            row=5,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=5,
        )

    def _create_type_var(self):
        """Create the MIDI type variable."""

        self.type_var = tk.StringVar(value="CC")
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
        self.event_name_label.config(text=effect.effect_name)

        self.midi_code_label.config(text=str(effect.midi_code))

        self.effect_channel_label.config(text=str(effect.channel))

        self._update_status(
            f"Selected effect: {effect.effect_name} " f"(CC #{effect.midi_code})"
        )

    def _clear_effect_info(self):
        """Clear effect information displays."""

        self.event_name_label.config(text="-")
        self.midi_code_label.config(text="-")
        self.effect_channel_label.config(text="-")

        self.selected_effect = None

    def _update_type_display(self):
        """Update labels based on MIDI type selection."""

        is_cc = self.type_var.get() == "CC"

        if is_cc:
            self.note_label.config(text="(CC# 0-119)")
            self.velocity_label.config(text="(CC value 0-127)")
        else:
            self.note_label.config(text="(C4 = 60, range 0-127)")
            self.velocity_label.config(text="(Velocity 0-127)")

    def _send_midi(self):
        """Send the configured MIDI message via the loopMIDI port."""

        try:
            channel = int(self.channel_var.get())
            note_cc = int(self.note_var.get())
            velocity = int(self.velocity_var.get())
            msg_type = self.type_var.get()

            # Validate ranges
            if not 0 <= channel <= 15:
                messagebox.showerror(
                    "Error",
                    "Channel must be 0-15",
                )
                return

            if not 0 <= note_cc <= 127:
                messagebox.showerror(
                    "Error",
                    "Note/CC must be 0-127",
                )
                return

            if not 0 <= velocity <= 127:
                messagebox.showerror(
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

                messagebox.showerror(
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
                messagebox.showerror(
                    "MIDI Send Error",
                    f"Failed to send MIDI message:\n{str(e)}",
                )

                self._update_status(f"✗ Failed to send: {str(e)}")

                return

            # # Confirmation
            # msg_desc = (
            #     f"{msg_type} #{note_cc}, " f"value {velocity} " f"on channel {channel}"
            # )

            # messagebox.showinfo(
            #     "MIDI Sent",
            #     f"Message sent to '{self.midi_port_name}':\n"
            #     f"{msg_desc}\n\n"
            #     f"MoshPro can now learn this mapping!",
            # )

        except ValueError:
            messagebox.showerror(
                "Error",
                "Invalid MIDI parameters",
            )

    def _update_status(self, message: str):
        """Update the status bar message."""

        self.status_var.set(message)
        self.root.update_idletasks()


def launch_gui(
    midi_port_name: str = "Audio Analysis To Moshpro",
):
    """
    Launch the MIDI Helper GUI.

    Args:
        midi_port_name:
            Name of the loopMIDI virtual port to send messages to.
    """

    root = tk.Tk()

    app = MIDIHelperGUI(
        root,
        midi_port_name,
    )

    root.mainloop()


if __name__ == "__main__":
    launch_gui()
