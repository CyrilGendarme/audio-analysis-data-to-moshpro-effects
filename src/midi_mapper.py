"""MIDI value mapping and interpolation."""

import random
import logging
from typing import Dict, Any
from .types import AudioAnalysisFrame, EventTrigger, MIDIEvent

logger = logging.getLogger(__name__)


class MIDIMapper:
    """Maps audio features to MIDI values using rule of three interpolation."""

    @staticmethod
    def get_nested_value(obj: Any, path: str) -> Any:
        """
        Get nested value from object using dot notation.

        Args:
            obj: Object to traverse
            path: Dot notation path (e.g., "fast.onset_strength")

        Returns:
            Value at path or None if not found
        """
        parts = path.split(".")
        current = obj

        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif hasattr(current, part):
                current = getattr(current, part)
            else:
                return None

            if current is None:
                return None

        return current

    @staticmethod
    def interpolate(
        value: float, from_min: float, from_max: float, to_min: float, to_max: float
    ) -> float:
        """
        Interpolate value using rule of three (linear interpolation).

        Maps value from [from_min, from_max] range to [to_min, to_max] range.

        Args:
            value: Value to interpolate
            from_min: Minimum of source range
            from_max: Maximum of source range
            to_min: Minimum of target range
            to_max: Maximum of target range

        Returns:
            Interpolated value clamped to [to_min, to_max]
        """
        if from_max == from_min:
            # If source range is zero, return midpoint of target
            return (to_min + to_max) / 2

        # Normalize to 0-1
        normalized = (value - from_min) / (from_max - from_min)
        # Clamp to 0-1
        normalized = max(0.0, min(1.0, normalized))
        # Scale to target range
        result = to_min + normalized * (to_max - to_min)

        return result

    @staticmethod
    def apply_randomness(value: float, randomness: float, min_val: float, max_val: float) -> float:
        """
        Apply randomness to a value.

        Args:
            value: Base value
            randomness: Randomness factor (0-1)
            min_val: Minimum boundary
            max_val: Maximum boundary

        Returns:
            Value with randomness applied
        """
        if randomness <= 0:
            return value

        # Calculate randomness range as percentage of (max - min)
        range_size = max_val - min_val
        variance = range_size * randomness

        # Add random offset
        offset = random.uniform(-variance / 2, variance / 2)
        result = value + offset

        # Clamp to boundaries
        return max(min_val, min(max_val, result))

    @staticmethod
    def evaluate_trigger(frame: AudioAnalysisFrame, trigger: EventTrigger) -> bool:
        """
        Check if a trigger condition is met.

        Args:
            frame: Current audio analysis frame
            trigger: Trigger configuration

        Returns:
            True if trigger should fire
        """
        value = MIDIMapper.get_nested_value(frame, trigger.analysis_field)

        if value is None:
            return False

        # Boolean check
        if trigger.threshold is not None:
            return bool(value >= trigger.threshold)

        # Otherwise assume it should fire if value exists
        return True

    @staticmethod
    def map_to_midi_value(frame: AudioAnalysisFrame, trigger: EventTrigger) -> int:
        """
        Map audio feature to MIDI value (0-127).

        Args:
            frame: Current audio analysis frame
            trigger: Trigger configuration

        Returns:
            MIDI value (0-127)
        """
        value = MIDIMapper.get_nested_value(frame, trigger.analysis_field)

        if value is None:
            return 0

        # Handle string values (like keys)
        if isinstance(value, str):
            # For keys, use hash to generate consistent but varied values
            hash_val = abs(hash(value)) % 128
            return hash_val

        # Convert to float for interpolation
        value = float(value)

        # Interpolate using rule of three
        midi_value = MIDIMapper.interpolate(
            value,
            trigger.min_value,
            trigger.max_value,
            0,
            127,
        )

        # Apply randomness
        midi_value = MIDIMapper.apply_randomness(midi_value, trigger.randomness, 0, 127)

        # Clamp and convert to int
        return int(max(0, min(127, midi_value)))

    @staticmethod
    def create_midi_events(
        frame: AudioAnalysisFrame, triggers: list[EventTrigger]
    ) -> list[MIDIEvent]:
        """
        Create MIDI events for all triggered conditions.

        Args:
            frame: Current audio analysis frame
            triggers: List of trigger configurations

        Returns:
            List of MIDI events to send
        """
        events = []

        for trigger in triggers:
            if MIDIMapper.evaluate_trigger(frame, trigger):
                midi_value = MIDIMapper.map_to_midi_value(frame, trigger)

                # Determine if control change or note
                event = MIDIEvent(
                    channel=trigger.channel,
                    note=trigger.midi_code if trigger.midi_code < 128 else None,
                    velocity=midi_value,
                    control=trigger.midi_code if trigger.midi_code >= 128 else None,
                    control_value=midi_value,
                )

                events.append(event)
                logger.debug(
                    f"Trigger '{trigger.event_name}' -> MIDI "
                    f"(note={event.note}, cc={event.control}, value={midi_value})"
                )

        return events
