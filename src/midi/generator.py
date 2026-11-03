"""MIDI message generation and output."""

import logging
import math
import re
import time
from typing import List, Optional

import mido

from ..gui.midi_utils import get_midi_output_matching_regex
from ..types import MIDIEvent

logger = logging.getLogger(__name__)


class MIDIGenerator:
    """Generates and sends MIDI messages."""

    def __init__(
        self,
        output_port: Optional[str] = None,
        smoothing_steps: int = 100,
        smoothing_delay: float = 0.01,
        smoothing_value_per_step: int = 3,
    ):
        """
        Initialize MIDI generator.

        Args:
            output_port: MIDI output port name. If None, uses virtual output.
            smoothing_steps: Maximum number of interpolation steps (0 = disabled). Default 100.
                            Actual steps calculated dynamically based on delta using the formula:
                            actual_steps = min(smoothing_steps, ceil(delta / smoothing_value_per_step))
            smoothing_delay: Delay in seconds between interpolation steps. Default 0.01 = 10ms.
            smoothing_value_per_step: Target MIDI value change per step. Primary driver of step count.
                                     Default 3 means: delta 3 → 1 step, delta 6 → 2 steps, delta 9 → 3 steps, etc.
                                     (one MIDI message per 3 notes of difference)
                                     Smaller values = more steps for same delta (smoother).
                                     Actual steps = min(smoothing_steps, ceil(delta / smoothing_value_per_step))
        """
        self.output_port = output_port
        self.port = None
        self.virtual_port_name = output_port or "Audio Analysis To Moshpro"
        self.is_connected = False
        self.smoothing_steps = smoothing_steps
        self.smoothing_delay = smoothing_delay
        self.smoothing_value_per_step = max(1, smoothing_value_per_step)  # Prevent division by zero
        # Track previous CC values for smooth transitions: (channel, control) -> value
        self.previous_cc_values = {}

    def connect(self) -> bool:
        """
        Connect to MIDI output.

        Returns:
            True if connection successful
        """
        try:
            # List available outputs
            outputs = mido.get_output_names()
            logger.info(f"Available MIDI outputs: {outputs}")
            logger.info(f"Target MIDI port: {self.virtual_port_name}")

            port_to_open = None

            # Try exact match first
            if self.output_port and self.output_port in outputs:
                port_to_open = self.output_port
                logger.info(f"Found exact port match: {port_to_open}")
            elif self.virtual_port_name in outputs:
                port_to_open = self.virtual_port_name
                logger.info(f"Found exact port match: {port_to_open}")
            else:
                # Try regex match (handles mido's auto-numbered ports like "Audio Analysis To Moshpro 4")
                regex_pattern = re.escape(self.virtual_port_name).replace("\\ ", "\\s*")
                port_to_open = get_midi_output_matching_regex(regex_pattern)
                if port_to_open:
                    logger.info(f"Found port via regex match: {port_to_open} (pattern: {regex_pattern})")

            # Try to open the found port
            if port_to_open:
                try:
                    self.port = mido.open_output(port_to_open, autoraise=True)
                    logger.info(f"✅ Connected to MIDI port: {port_to_open}")
                except (OSError, ValueError) as e:
                    logger.warning(f"Failed to open port '{port_to_open}': {e}, trying fallback...")
                    port_to_open = None

            # Fallback: try to create new port or use first available
            if not port_to_open:
                try:
                    logger.info(f"Attempting to create new virtual port: {self.virtual_port_name}")
                    self.port = mido.open_output(self.virtual_port_name, autoraise=True)
                    logger.info(f"✅ Created new virtual MIDI port: {self.virtual_port_name}")
                except (OSError, ValueError):
                    if outputs:
                        self.port = mido.open_output(outputs[0])
                        logger.warning(f"⚠️  Fallback: Connected to first available output: {outputs[0]}")
                    else:
                        logger.warning("⚠️  No MIDI outputs available, creating unnamed virtual port")
                        self.port = mido.open_output(autoraise=False)

            self.is_connected = True
            logger.info(f"MIDI connection established: {self.port}")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to MIDI output: {e}")
            self.is_connected = False
            return False

    def disconnect(self):
        """Close MIDI connection."""
        if self.port:
            try:
                self.port.close()
                logger.info("MIDI output closed")
            except Exception as e:
                logger.error(f"Error closing MIDI port: {e}")
            finally:
                self.port = None
                self.is_connected = False
        self.previous_cc_values.clear()

    def send_note_on(self, note: int, velocity: int = 64, channel: int = 0):
        """
        Send MIDI Note On message.

        Args:
            note: MIDI note number (0-127)
            velocity: Velocity (0-127)
            channel: MIDI channel (0-15)
        """
        if not self.is_connected or not self.port:
            logger.warning("MIDI not connected, cannot send Note On")
            return

        try:
            msg = mido.Message("note_on", note=note, velocity=velocity, channel=channel)
            self.port.send(msg)
            logger.info(f"📤 MIDI SENT: Note On | Channel: {channel} | Note: {note} | Velocity: {velocity}")
        except Exception as e:
            logger.error(f"Error sending Note On: {e}")

    def send_note_off(self, note: int, channel: int = 0):
        """
        Send MIDI Note Off message.

        Args:
            note: MIDI note number (0-127)
            channel: MIDI channel (0-15)
        """
        if not self.is_connected or not self.port:
            logger.warning("MIDI not connected, cannot send Note Off")
            return

        try:
            msg = mido.Message("note_off", note=note, channel=channel)
            self.port.send(msg)
            logger.info(f"📤 MIDI SENT: Note Off | Channel: {channel} | Note: {note}")
        except Exception as e:
            logger.error(f"Error sending Note Off: {e}")

    def send_control_change(self, control: int, value: int, channel: int = 0):
        """
        Send MIDI Control Change (CC) message with dynamic smooth transitions.

        When smoothing_steps > 0, gradually transitions from the previous value to the new value.
        The number of interpolation steps is calculated dynamically based on the value delta:
        - Small deltas (≤1) → sent directly, no smoothing
        - Larger deltas → ceil(delta / smoothing_value_per_step) steps, up to smoothing_steps max

        Args:
            control: CC number (0-119)
            value: CC value (0-127)
            channel: MIDI channel (0-15)
        """
        if not self.is_connected or not self.port:
            logger.warning("MIDI not connected, cannot send CC")
            return

        try:
            cc_key = (channel, control)
            previous_value = self.previous_cc_values.get(cc_key, value)
            delta = abs(value - previous_value)
            
            # If smoothing is disabled or value hasn't changed, send directly
            if self.smoothing_steps <= 0 or delta <= 1:
                msg = mido.Message("control_change", control=control, value=value, channel=channel)
                self.port.send(msg)
                logger.info(f"📤 MIDI SENT: Control Change | Channel: {channel} | CC: {control} | Value: {value}")
                self.previous_cc_values[cc_key] = value
                return
            
            # Calculate actual steps based on delta
            # Formula: min(max_steps, ceil(delta / value_per_step))
            calculated_steps = math.ceil(delta / self.smoothing_value_per_step)
            actual_steps = min(self.smoothing_steps, calculated_steps)
            
            # Generate interpolated values for smooth transition
            interpolated_values = []
            for step in range(1, actual_steps + 1):
                # Linear interpolation between previous and new value
                progress = step / actual_steps
                interpolated = int(previous_value + (value - previous_value) * progress)
                interpolated = max(0, min(127, interpolated))  # Clamp to MIDI range
                interpolated_values.append(interpolated)
            
            # Send all interpolated values with delays
            logger.info(
                f"📤 MIDI SMOOTH: Control Change | Channel: {channel} | CC: {control} | {previous_value} → {value} "
                f"(delta={delta}, steps={actual_steps})"
            )
            for step_value in interpolated_values:
                msg = mido.Message("control_change", control=control, value=step_value, channel=channel)
                self.port.send(msg)
                if self.smoothing_delay > 0 and step_value != interpolated_values[-1]:
                    time.sleep(self.smoothing_delay)
            
            logger.debug(f"    Values sent: {interpolated_values}")
            self.previous_cc_values[cc_key] = value
            
        except Exception as e:
            logger.error(f"Error sending CC: {e}")

    def send_program_change(self, program: int, channel: int = 0):
        """
        Send MIDI Program Change message.

        Args:
            program: Program number (0-127)
            channel: MIDI channel (0-15)
        """
        if not self.is_connected or not self.port:
            logger.warning("MIDI not connected, cannot send Program Change")
            return

        try:
            msg = mido.Message("program_change", program=program, channel=channel)
            self.port.send(msg)
            logger.info(f"📤 MIDI SENT: Program Change | Channel: {channel} | Program: {program}")
        except Exception as e:
            logger.error(f"Error sending Program Change: {e}")

    def send_event(self, event: MIDIEvent):
        """
        Send a MIDI event.

        Args:
            event: MIDIEvent to send
        """
        if event.note is not None:
            self.send_note_on(event.note, event.velocity, event.channel)
        elif event.control is not None:
            self.send_control_change(event.control, event.control_value, event.channel)

    def send_events(self, events: List[MIDIEvent]):
        """
        Send multiple MIDI events.

        Args:
            events: List of MIDIEvent to send
        """
        if events:
            logger.info(f"📤 MIDI BATCH: Sending {len(events)} event(s)")
        for event in events:
            self.send_event(event)

    def panic(self, channels: Optional[List[int]] = None):
        """
        Send Note Off for all notes (panic button).

        Args:
            channels: Channels to send panic to. If None, all channels.
        """
        if not self.is_connected or not self.port:
            return

        if channels is None:
            channels = list(range(16))

        try:
            for channel in channels:
                for note in range(128):
                    msg = mido.Message("note_off", note=note, channel=channel)
                    self.port.send(msg)
            logger.info(f"Panic sent on channels: {channels}")
        except Exception as e:
            logger.error(f"Error sending panic: {e}")

    def list_outputs(self) -> List[str]:
        """Get list of available MIDI outputs."""
        return mido.get_output_names()

    def set_smoothing(self, smoothing_steps: int = 100, smoothing_delay: float = 0.01, smoothing_value_per_step: int = 3):
        """
        Configure smooth CC transitions.

        Args:
            smoothing_steps: Maximum number of interpolation steps (0 = disabled). Default 100.
                            Set higher to allow more steps for large deltas, or lower to limit steps.
                            Actual steps = min(smoothing_steps, ceil(delta / smoothing_value_per_step))
            smoothing_delay: Delay in seconds between steps. Default 0.01 = 10ms.
            smoothing_value_per_step: Target MIDI value change per step (default 3 = one message per 3 notes).
                                     This is the primary driver of step count for normal deltas.
                                     Actual steps = min(smoothing_steps, ceil(delta / smoothing_value_per_step))
        """
        self.smoothing_steps = max(0, smoothing_steps)
        self.smoothing_delay = max(0.0, smoothing_delay)
        self.smoothing_value_per_step = max(1, smoothing_value_per_step)
        logger.info(
            f"MIDI smoothing configured: max {self.smoothing_steps} steps, "
            f"{self.smoothing_delay}s delay, {self.smoothing_value_per_step} MIDI units per step"
        )

    def reset_cc_values(self):
        """Clear all tracked previous CC values (for panic or reset scenarios)."""
        self.previous_cc_values.clear()
        logger.info("Previous CC values cleared")
