"""MIDI message generation and output.

Control Change smoothing ("glides")
-----------------------------------
A new CC value doesn't jump: the CC moves linearly from where it is to the new
value. The first step is written immediately, so the effect starts moving right
away. A glide lasts the shortest of:

- ``glide_ms_per_unit`` x the distance (small changes arrive quickly),
- ``glide_ms`` (the cap: even a full-range jump arrives within it),
- the time since that CC's previous update (adaptive): smoothing never makes a
  value lag behind the next one, so fast features (updated every few ms) track
  almost instantly while slow ones (every 25-250 ms) fade between updates.

The old step-based glide moved 3 units per 10 ms: 200 ms for a jump of 60 and
420 ms for a full-range jump. With the defaults (2 ms/unit, 80 ms cap) those
take 80 ms, and no change is slower than before.

All glides are rendered by one asyncio task at ``tick_s`` (2 ms), which sleeps
while nothing is moving. A newer value always takes over from the current
position (latest wins, no backlog), and values the port already holds are never
re-sent. Outside a running event loop (plain scripts) glides block the caller.
"""

import asyncio
import logging
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import mido

from ..types import MIDIEvent
from .ports import get_midi_output_matching_regex

logger = logging.getLogger(__name__)

CCKey = Tuple[int, int]  # (channel, control)

ALL_NOTES_OFF_CC = 123
DEFAULT_GLIDE_MS = 80.0
DEFAULT_GLIDE_MS_PER_UNIT = 2.0


def _clamp_midi(value: float) -> int:
    return max(0, min(127, int(round(value))))


@dataclass
class _Glide:
    start: float
    target: int
    started_at: float
    duration_s: float

    def value_at(self, now: float) -> Tuple[float, bool]:
        """(position, finished) at ``now``."""
        if self.duration_s <= 0:
            return float(self.target), True
        progress = (now - self.started_at) / self.duration_s
        if progress >= 1.0:
            return float(self.target), True
        return self.start + (self.target - self.start) * progress, False


class MIDIGenerator:
    """Generates and sends MIDI messages."""

    def __init__(
        self,
        output_port: Optional[str] = None,
        glide_ms: float = DEFAULT_GLIDE_MS,
        glide_ms_per_unit: float = DEFAULT_GLIDE_MS_PER_UNIT,
        adaptive_glide: bool = True,
        tick_s: float = 0.002,
    ):
        """
        Initialize MIDI generator.

        Args:
            output_port: MIDI output port name. If None, uses virtual output.
            glide_ms: Longest time a CC takes to reach a new value (0 = jump instantly).
            glide_ms_per_unit: Glide time per MIDI unit of distance.
            adaptive_glide: Shorten a glide to the time since that CC's previous
                update, so smoothing never makes a value lag behind the next one.
            tick_s: Glide render period.
        """
        self.output_port = output_port
        self.port = None
        self.virtual_port_name = output_port or "Audio Analysis To Moshpro"
        self.is_connected = False
        self.glide_s = max(0.0, glide_ms) / 1000.0
        self.glide_ms_per_unit = max(0.0, glide_ms_per_unit)
        self.adaptive_glide = adaptive_glide
        self.tick_s = max(0.0005, tick_s)
        # Last CC value actually written to the port: (channel, control) -> value
        self.previous_cc_values: Dict[CCKey, int] = {}
        self._glides: Dict[CCKey, _Glide] = {}
        self._last_update_at: Dict[CCKey, float] = {}
        self._wake: Optional[asyncio.Event] = None
        self._render_task: Optional[asyncio.Task] = None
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
                    logger.info(f"Connected to MIDI port: {port_to_open}")
                except (OSError, ValueError) as e:
                    logger.warning(f"Failed to open port '{port_to_open}': {e}, trying fallback...")
                    port_to_open = None

            if not port_to_open:
                try:
                    logger.info(f"Attempting to create new virtual port: {self.virtual_port_name}")
                    self.port = mido.open_output(self.virtual_port_name, autoraise=True)
                    logger.info(f"Created new virtual MIDI port: {self.virtual_port_name}")
                except (OSError, ValueError):
                    if outputs:
                        self.port = mido.open_output(outputs[0])
                        logger.warning(f"Fallback: connected to first available output: {outputs[0]}")
                    else:
                        logger.warning("No MIDI outputs available, creating unnamed virtual port")
                        self.port = mido.open_output(autoraise=False)

            self.is_connected = True
            return True

        except Exception as e:
            logger.error(f"Failed to connect to MIDI output: {e}")
            self.is_connected = False
            return False

    def disconnect(self):
        """Close MIDI connection (stops glides)."""
        self._stop_render_task()
        self._glides.clear()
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
        self._last_update_at.clear()

    async def aclose(self):
        """disconnect(), then wait for the glide task to finish cancelling."""
        task = self._render_task
        self.disconnect()
        if task is not None:
            try:
                await task
            except asyncio.CancelledError:
                pass

    def _ready(self) -> bool:
        return self.is_connected and self.port is not None

    def _send(self, msg: mido.Message):
        self.port.send(msg)
        self.messages_sent += 1

    # ------------------------------------------------------------------ notes / programs

    def send_note_on(self, note: int, velocity: int = 64, channel: int = 0):
        """Send MIDI Note On message."""
        if self._ready():
            try:
                self._send(mido.Message("note_on", note=note, velocity=velocity, channel=channel))
            except Exception as e:
                logger.error(f"Error sending Note On: {e}")

    def send_note_off(self, note: int, channel: int = 0):
        """Send MIDI Note Off message."""
        if self._ready():
            try:
                self._send(mido.Message("note_off", note=note, channel=channel))
            except Exception as e:
                logger.error(f"Error sending Note Off: {e}")

    def send_program_change(self, program: int, channel: int = 0):
        """Send MIDI Program Change message."""
        if self._ready():
            try:
                self._send(mido.Message("program_change", program=program, channel=channel))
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
        Send a MIDI Control Change, gliding from the current value when smoothing is on.

        Args:
            control: CC number (0-119)
            value: CC value (0-127, clamped)
            channel: MIDI channel (0-15)
            smooth: Glide to the value (ignored when glide_ms is 0).
            force: Send immediately even if the port already holds this value.
        """
        if not self._ready():
            return
        value = _clamp_midi(value)
        key = (channel, control)
        try:
            now = time.perf_counter()
            previous_update = self._last_update_at.get(key)
            self._last_update_at[key] = now

            current = self.previous_cc_values.get(key)
            if force or not smooth or self.glide_s <= 0 or current is None:
                self._glides.pop(key, None)
                self._write_cc(key, value, force=force)
                return

            glide = self._glides.get(key)
            if glide is None and current == value:
                return
            if glide is not None and glide.target == value:
                return  # Already heading there

            # Start from the current (fractional) position for a continuous motion
            start = glide.value_at(now)[0] if glide is not None else float(current)
            duration = min(self.glide_s, abs(value - start) * self.glide_ms_per_unit / 1000.0)
            if self.adaptive_glide and previous_update is not None:
                duration = min(duration, now - previous_update)
            glide = _Glide(start=start, target=value, started_at=now, duration_s=duration)

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                self._blocking_glide(key, glide)
                return

            self._glides[key] = glide
            # First step right away: the effect starts moving with no extra tick of delay
            self._render_glide(key, glide, now + self.tick_s)
            self._ensure_render_task(loop)
        except Exception as e:
            logger.error(f"Error sending CC: {e}")

    def _write_cc(self, key: CCKey, value: int, force: bool = False):
        """Write one CC message, skipping it when the port already holds that value."""
        if not force and self.previous_cc_values.get(key) == value:
            return
        channel, control = key
        self._send(mido.Message("control_change", control=control, value=value, channel=channel))
        self.previous_cc_values[key] = value
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("MIDI CC | ch %d | cc %d | value %d", channel, control, value)

    def _render_glide(self, key: CCKey, glide: _Glide, now: float) -> bool:
        """Write the glide's value at ``now``; True when it has arrived."""
        position, finished = glide.value_at(now)
        self._write_cc(key, _clamp_midi(position))
        if finished and self._glides.get(key) is glide:
            del self._glides[key]
        return finished

    def _ensure_render_task(self, loop: asyncio.AbstractEventLoop):
        if self._render_task is None or self._render_task.done() or self._wake is None:
            self._wake = asyncio.Event()
            self._render_task = loop.create_task(self._render_loop(self._wake), name="cc-glides")
        self._wake.set()

    async def _render_loop(self, wake: asyncio.Event):
        try:
            while True:
                if not self._glides:
                    wake.clear()
                    await wake.wait()
                    continue
                await asyncio.sleep(self.tick_s)
                if not self._ready():
                    self._glides.clear()
                    continue
                now = time.perf_counter()
                for key, glide in list(self._glides.items()):
                    self._render_glide(key, glide, now)
        except asyncio.CancelledError:
            pass

    def _stop_render_task(self):
        if self._render_task is not None:
            self._render_task.cancel()
            self._render_task = None

    def _blocking_glide(self, key: CCKey, glide: _Glide):
        """Synchronous glide for use outside an event loop (blocks the caller)."""
        while True:
            if self._render_glide(key, glide, time.perf_counter()):
                return
            time.sleep(self.tick_s)

    @property
    def active_glides(self) -> int:
        """Number of CCs currently gliding."""
        return len(self._glides)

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
        if not self._ready():
            return
        self._glides.clear()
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

    def set_glide(
        self,
        glide_ms: float = DEFAULT_GLIDE_MS,
        ms_per_unit: Optional[float] = None,
        adaptive: Optional[bool] = None,
    ):
        """Change the glide cap (0 = no smoothing), speed and adaptive mode."""
        self.glide_s = max(0.0, glide_ms) / 1000.0
        if ms_per_unit is not None:
            self.glide_ms_per_unit = max(0.0, ms_per_unit)
        if adaptive is not None:
            self.adaptive_glide = adaptive

    def reset_cc_values(self):
        """Forget the tracked CC values (the next value per CC is sent without a glide)."""
        self._glides.clear()
        self.previous_cc_values.clear()
        self._last_update_at.clear()
