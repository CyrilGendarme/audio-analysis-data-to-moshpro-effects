"""MIDI message generation and output.

Control Change smoothing ("glides") runs as asyncio tasks, one per (channel, CC):
a new value only moves that CC's target, and the running glide steps towards the
latest target. Nothing ever sleeps on the event loop, so a large CC jump no longer
stalls the WebSocket receiver, and a newer value always overrides an older,
still-ramping one (latest wins, no backlog).

Called outside a running event loop (plain scripts), smoothing falls back to the
original blocking behaviour.
"""

import asyncio
import logging
import math
import re
import time
from typing import Dict, List, Optional, Tuple

import mido

from ..types import MIDIEvent
from .ports import get_midi_output_matching_regex

logger = logging.getLogger(__name__)

CCKey = Tuple[int, int]  # (channel, control)

ALL_NOTES_OFF_CC = 123


def _clamp_midi(value: int) -> int:
    return max(0, min(127, int(value)))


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
            smoothing_steps: Maximum number of interpolation steps per glide (0 = smoothing disabled).
            smoothing_delay: Delay in seconds between interpolation steps.
            smoothing_value_per_step: MIDI units moved per step (smaller = smoother, slower).
                Steps for a jump = min(smoothing_steps, ceil(delta / smoothing_value_per_step)).
        """
        self.output_port = output_port
        self.port = None
        self.virtual_port_name = output_port or "Audio Analysis To Moshpro"
        self.is_connected = False
        self.smoothing_steps = max(0, smoothing_steps)
        self.smoothing_delay = max(0.0, smoothing_delay)
        self.smoothing_value_per_step = max(1, smoothing_value_per_step)
        # Last CC value actually written to the port: (channel, control) -> value
        self.previous_cc_values: Dict[CCKey, int] = {}
        # Glide targets and their running tasks
        self._targets: Dict[CCKey, int] = {}
        self._glides: Dict[CCKey, asyncio.Task] = {}
        self.messages_sent = 0

    # ------------------------------------------------------------------ connection

    def connect(self) -> bool:
        """
        Connect to MIDI output.

        Returns:
            True if connection successful
        """
        try:
            outputs = mido.get_output_names()
            logger.info(f"Available MIDI outputs: {outputs}")
            logger.info(f"Target MIDI port: {self.virtual_port_name}")

            port_to_open = None
            if self.output_port and self.output_port in outputs:
                port_to_open = self.output_port
            elif self.virtual_port_name in outputs:
                port_to_open = self.virtual_port_name
            else:
                # Handles auto-numbered ports like "Audio Analysis To Moshpro 4"
                regex_pattern = re.escape(self.virtual_port_name).replace("\\ ", "\\s*")
                port_to_open = get_midi_output_matching_regex(regex_pattern)

            if port_to_open:
                try:
                    self.port = mido.open_output(port_to_open, autoraise=True)
                    logger.info(f"✅ Connected to MIDI port: {port_to_open}")
                except (OSError, ValueError) as e:
                    logger.warning(f"Failed to open port '{port_to_open}': {e}, trying fallback...")
                    port_to_open = None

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
        """Close MIDI connection (cancels running glides)."""
        self._cancel_glides()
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

    def _ready(self, what: str) -> bool:
        if not self.is_connected or not self.port:
            logger.debug(f"MIDI not connected, cannot send {what}")
            return False
        return True

    def _send(self, msg: mido.Message):
        self.port.send(msg)
        self.messages_sent += 1

    # ------------------------------------------------------------------ notes / programs

    def send_note_on(self, note: int, velocity: int = 64, channel: int = 0):
        """Send MIDI Note On message."""
        if not self._ready("Note On"):
            return
        try:
            self._send(mido.Message("note_on", note=note, velocity=velocity, channel=channel))
            logger.debug(f"MIDI Note On | ch {channel} | note {note} | vel {velocity}")
        except Exception as e:
            logger.error(f"Error sending Note On: {e}")

    def send_note_off(self, note: int, channel: int = 0):
        """Send MIDI Note Off message."""
        if not self._ready("Note Off"):
            return
        try:
            self._send(mido.Message("note_off", note=note, channel=channel))
            logger.debug(f"MIDI Note Off | ch {channel} | note {note}")
        except Exception as e:
            logger.error(f"Error sending Note Off: {e}")

    def send_program_change(self, program: int, channel: int = 0):
        """Send MIDI Program Change message."""
        if not self._ready("Program Change"):
            return
        try:
            self._send(mido.Message("program_change", program=program, channel=channel))
            logger.debug(f"MIDI Program Change | ch {channel} | program {program}")
        except Exception as e:
            logger.error(f"Error sending Program Change: {e}")

    # ------------------------------------------------------------------ control change

    def send_control_change(
        self,
        control: int,
        value: int,
        channel: int = 0,
        smooth: bool = True,
        force: bool = False,
    ):
        """
        Send a MIDI Control Change, gliding from the previous value when smoothing is on.

        Args:
            control: CC number (0-119)
            value: CC value (0-127, clamped)
            channel: MIDI channel (0-15)
            smooth: Glide from the previous value (ignored when smoothing is disabled).
            force: Send immediately even if the value equals the last one sent
                   (cancels any running glide on this CC).
        """
        if not self._ready("CC"):
            return
        value = _clamp_midi(value)
        key = (channel, control)

        try:
            if force:
                self._cancel_glide(key)
                self._write_cc(key, value, force=True)
                return

            previous = self.previous_cc_values.get(key)
            if not smooth or self.smoothing_steps <= 0 or previous is None:
                self._cancel_glide(key)
                self._write_cc(key, value)
                return

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop is None:
                self._blocking_glide(key, previous, value)
                return

            self._targets[key] = value
            glide = self._glides.get(key)
            if glide is not None and not glide.done():
                return  # The running glide picks up the new target

            if abs(value - previous) <= self.smoothing_value_per_step:
                self._write_cc(key, value)  # A single step anyway
                return

            self._glides[key] = loop.create_task(self._glide(key))
        except Exception as e:
            logger.error(f"Error sending CC: {e}")

    def _write_cc(self, key: CCKey, value: int, force: bool = False):
        """Write one CC message, skipping it when the port already holds that value."""
        if not force and self.previous_cc_values.get(key) == value:
            return
        channel, control = key
        self._send(mido.Message("control_change", control=control, value=value, channel=channel))
        self.previous_cc_values[key] = value
        logger.debug(f"MIDI CC | ch {channel} | cc {control} | value {value}")

    def _step_size(self, remaining: int) -> int:
        return max(self.smoothing_value_per_step, math.ceil(remaining / max(1, self.smoothing_steps)))

    async def _glide(self, key: CCKey):
        """Step the CC towards its (possibly moving) target until it gets there."""
        task = asyncio.current_task()
        try:
            while self.is_connected and self.port:
                current = self.previous_cc_values.get(key, 0)
                remaining = self._targets[key] - current
                if remaining == 0:
                    break
                step = min(self._step_size(abs(remaining)), abs(remaining))
                self._write_cc(key, current + (step if remaining > 0 else -step))
                if self.previous_cc_values[key] != self._targets[key]:
                    await asyncio.sleep(self.smoothing_delay)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error during CC glide {key}: {e}")
        finally:
            if self._glides.get(key) is task:
                del self._glides[key]

    def _blocking_glide(self, key: CCKey, previous: int, value: int):
        """Synchronous glide for use outside an event loop (blocks the caller)."""
        delta = abs(value - previous)
        if delta <= 1:
            self._write_cc(key, value)
            return
        steps = min(self.smoothing_steps, math.ceil(delta / self.smoothing_value_per_step))
        for step in range(1, steps + 1):
            self._write_cc(key, _clamp_midi(previous + (value - previous) * step / steps))
            if step < steps and self.smoothing_delay > 0:
                time.sleep(self.smoothing_delay)
        self._write_cc(key, value)

    def _cancel_glide(self, key: CCKey):
        glide = self._glides.pop(key, None)
        if glide is not None:
            glide.cancel()
        self._targets.pop(key, None)

    def _cancel_glides(self):
        for key in list(self._glides):
            self._cancel_glide(key)

    @property
    def active_glides(self) -> int:
        """Number of CCs currently gliding."""
        return sum(1 for task in self._glides.values() if not task.done())

    # ------------------------------------------------------------------ events

    def send_event(self, event: MIDIEvent):
        """Send a MIDI event."""
        if event.note is not None:
            self.send_note_on(event.note, event.velocity, event.channel)
        elif event.control is not None:
            self.send_control_change(event.control, event.control_value, event.channel)

    def send_events(self, events: List[MIDIEvent]):
        """Send multiple MIDI events."""
        for event in events:
            self.send_event(event)

    def panic(self, channels: Optional[List[int]] = None):
        """Send All Notes Off (CC 123) on the given channels (default: all 16)."""
        if not self.is_connected or not self.port:
            return
        self._cancel_glides()
        if channels is None:
            channels = list(range(16))
        try:
            for channel in channels:
                self._send(mido.Message("control_change", control=ALL_NOTES_OFF_CC, value=0, channel=channel))
            logger.info(f"Panic sent on channels: {channels}")
        except Exception as e:
            logger.error(f"Error sending panic: {e}")

    def list_outputs(self) -> List[str]:
        """Get list of available MIDI outputs."""
        return mido.get_output_names()

    def set_smoothing(self, smoothing_steps: int = 100, smoothing_delay: float = 0.01, smoothing_value_per_step: int = 3):
        """Configure smooth CC transitions (see __init__)."""
        self.smoothing_steps = max(0, smoothing_steps)
        self.smoothing_delay = max(0.0, smoothing_delay)
        self.smoothing_value_per_step = max(1, smoothing_value_per_step)
        logger.info(
            f"MIDI smoothing configured: max {self.smoothing_steps} steps, "
            f"{self.smoothing_delay}s delay, {self.smoothing_value_per_step} MIDI units per step"
        )

    def reset_cc_values(self):
        """Forget the tracked CC values (the next value per CC is sent without a glide)."""
        self._cancel_glides()
        self.previous_cc_values.clear()
        logger.info("Previous CC values cleared")
