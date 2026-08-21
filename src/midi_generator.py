"""MIDI message generation and output."""

import logging
from typing import Optional, List
import mido

from .types import MIDIEvent

logger = logging.getLogger(__name__)


class MIDIGenerator:
    """Generates and sends MIDI messages."""

    def __init__(self, output_port: Optional[str] = None):
        """
        Initialize MIDI generator.

        Args:
            output_port: MIDI output port name. If None, uses virtual output.
        """
        self.output_port = output_port
        self.port = None
        self.virtual_port_name = "audio-analysis-to-midi"
        self.is_connected = False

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

            if self.output_port and self.output_port in outputs:
                self.port = mido.open_output(self.output_port)
                logger.info(f"Connected to MIDI output: {self.output_port}")
            else:
                # Try to create virtual output
                try:
                    self.port = mido.open_output(self.virtual_port_name, autoraise=True)
                    logger.info(f"Created virtual MIDI output: {self.virtual_port_name}")
                except (OSError, ValueError):
                    # Fallback to first available or create unnamed
                    if outputs:
                        self.port = mido.open_output(outputs[0])
                        logger.info(f"Connected to first available output: {outputs[0]}")
                    else:
                        logger.warning("No MIDI outputs available, creating virtual port")
                        self.port = mido.open_output(autoraise=False)

            self.is_connected = True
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
            logger.debug(f"Note On: note={note}, velocity={velocity}, channel={channel}")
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
            logger.debug(f"Note Off: note={note}, channel={channel}")
        except Exception as e:
            logger.error(f"Error sending Note Off: {e}")

    def send_control_change(self, control: int, value: int, channel: int = 0):
        """
        Send MIDI Control Change (CC) message.

        Args:
            control: CC number (0-119)
            value: CC value (0-127)
            channel: MIDI channel (0-15)
        """
        if not self.is_connected or not self.port:
            logger.warning("MIDI not connected, cannot send CC")
            return

        try:
            msg = mido.Message("control_change", control=control, value=value, channel=channel)
            self.port.send(msg)
            logger.debug(f"CC: control={control}, value={value}, channel={channel}")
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
            logger.debug(f"Program Change: program={program}, channel={channel}")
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
