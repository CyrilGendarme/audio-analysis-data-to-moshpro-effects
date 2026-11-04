"""MIDI value mapping and interpolation."""

import logging
import random
import zlib
from typing import Any, Dict, Union

from ..types import (AudioAnalysisFrame, AudioDataMapping, ControlEvent,
                     ControlTarget, EffectMapping, EventTrigger, MIDIEvent)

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
        Values outside the range are extrapolated using the same linear relationship.

        Args:
            value: Value to interpolate
            from_min: Minimum of source range (defines start of linear mapping)
            from_max: Maximum of source range (defines end of linear mapping)
            to_min: Minimum of target range
            to_max: Maximum of target range

        Returns:
            Interpolated value (may be outside [to_min, to_max] for values outside source range).
            Final MIDI clamping happens at the caller level.
        """
        if from_max == from_min:
            # If source range is zero, return midpoint of target
            return (to_min + to_max) / 2

        # Normalize to 0-1 (can be < 0 or > 1 for values outside range)
        normalized = (value - from_min) / (from_max - from_min)
        # DO NOT CLAMP - allow extrapolation beyond the range
        # This allows values below from_min or above from_max to map to values
        # below to_min or above to_max, which are then clamped at the caller level
        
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
        Check if a trigger condition is met (legacy EventTrigger only).

        Args:
            frame: Current audio analysis frame
            trigger: EventTrigger configuration

        Returns:
            True if trigger should fire
        """
        value = MIDIMapper.get_nested_value(frame, trigger.analysis_field)

        if value is None:
            return False

        # Boolean check
        if trigger.threshold is not None:
            try:
                numeric_value = float(value) if not isinstance(value, str) else None
                if numeric_value is None:
                    return False
                return bool(numeric_value >= trigger.threshold)
            except (ValueError, TypeError):
                return False

        # Otherwise assume it should fire if value exists
        return True

    @staticmethod
    def map_to_midi_value(frame: AudioAnalysisFrame, trigger: EventTrigger) -> int:
        """
        Map audio feature to MIDI value (legacy EventTrigger only).

        Args:
            frame: Current audio analysis frame
            trigger: EventTrigger configuration

        Returns:
            MIDI value (0-127)
        """
        value = MIDIMapper.get_nested_value(frame, trigger.analysis_field)
        return MIDIMapper._map_value_to_midi(value, trigger.min_value, trigger.max_value, trigger.randomness)

    @staticmethod
    def create_midi_events(
        frame: AudioAnalysisFrame, triggers: list
    ) -> list[MIDIEvent]:
        """
        Create MIDI events for all triggered conditions.

        Handles both legacy EventTrigger and new AudioDataMapping formats.

        Args:
            frame: Current audio analysis frame
            triggers: List of trigger configurations (EventTrigger or AudioDataMapping)

        Returns:
            List of MIDI events to send
        """
        events = []

        if not triggers:
            return events

        for trigger in triggers:
            # Handle new AudioDataMapping format
            if isinstance(trigger, AudioDataMapping):
                events.extend(MIDIMapper._process_audio_data_mapping(frame, trigger))
            
            # Handle legacy EventTrigger format
            elif isinstance(trigger, EventTrigger):
                events.extend(MIDIMapper._process_event_trigger(frame, trigger))
            
            else:
                logger.warning(f"Unknown trigger type: {type(trigger).__name__}, skipping")

        return events

    @staticmethod
    def _process_audio_data_mapping(frame: AudioAnalysisFrame, mapping: AudioDataMapping) -> list[MIDIEvent]:
        """
        Process AudioDataMapping and generate MIDI events.

        Args:
            frame: Current audio analysis frame
            mapping: AudioDataMapping configuration

        Returns:
            List of MIDI events
        """
        events = []
        
        try:
            # Get the audio value for this mapping
            value = MIDIMapper.get_nested_value(frame, mapping.analysis_field)
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"  📊 Mapping '{mapping.analysis_field}' = {value}")
            
            if value is None:
                return events
            
            # Check each possible effect
            for effect_idx, effect_mapping in enumerate(mapping.possible_effects):
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(
                        f"    Effect {effect_idx}: threshold={effect_mapping.threshold}, "
                        f"range=[{effect_mapping.min_value}, {effect_mapping.max_value}]"
                    )
                
                # Check threshold condition
                if effect_mapping.threshold is not None:
                    # For threshold checks, ensure value is numeric
                    try:
                        numeric_value = float(value) if not isinstance(value, str) else None
                        if numeric_value is None:
                            if logger.isEnabledFor(logging.DEBUG):
                                logger.debug(f"      Threshold check skipped (non-numeric value: {value})")
                            continue
                        
                        if numeric_value < effect_mapping.threshold:
                            if logger.isEnabledFor(logging.DEBUG):
                                logger.debug(f"      Threshold not met: {numeric_value} < {effect_mapping.threshold}")
                            continue
                    except (ValueError, TypeError):
                        if logger.isEnabledFor(logging.DEBUG):
                            logger.debug(f"      Cannot convert to numeric: {value}")
                        continue
                
                # Map to MIDI value using custom MIDI range if specified
                midi_value = MIDIMapper._map_value_to_midi(
                    value,
                    effect_mapping.min_value,
                    effect_mapping.max_value,
                    effect_mapping.randomness,
                    effect_mapping.midi_min,
                    effect_mapping.midi_max
                )
                
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f"      MIDI value: {midi_value}")
                
                # Create event for each effect in the mapping
                # All effects use Control Change (CC), not Note On
                for effect in effect_mapping.effect:
                    if isinstance(effect, ControlTarget):
                        # Video / light parameter: published on the control bus as 0-1
                        events.append(ControlEvent(name=effect.name, value=midi_value / 127.0))
                        continue
                    event = MIDIEvent(
                        channel=effect.channel,
                        note=None,
                        velocity=midi_value,
                        control=effect.midi_code,
                        control_value=midi_value,
                    )
                    events.append(event)
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(
                            f"      ✨ {effect.effect_name} (ch={effect.channel}, cc={effect.midi_code}, value={midi_value})"
                        )
        
        except Exception as e:
            logger.error(f"Error processing AudioDataMapping: {e}", exc_info=True)

        return events

    @staticmethod
    def _process_event_trigger(frame: AudioAnalysisFrame, trigger: EventTrigger) -> list[MIDIEvent]:
        """
        Process legacy EventTrigger and generate MIDI events.

        Args:
            frame: Current audio analysis frame
            trigger: EventTrigger configuration

        Returns:
            List of MIDI events
        """
        events = []
        
        try:
            if MIDIMapper.evaluate_trigger(frame, trigger):
                midi_value = MIDIMapper.map_to_midi_value(frame, trigger)

                # All triggers use Control Change (CC), not Note On
                event = MIDIEvent(
                    channel=trigger.channel,
                    note=None,
                    velocity=midi_value,
                    control=trigger.midi_code,
                    control_value=midi_value,
                )

                events.append(event)
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(
                        f"      ✨ {trigger.event_name} (ch={trigger.channel}, "
                        f"cc={trigger.midi_code}, value={midi_value})"
                    )
        
        except Exception as e:
            logger.error(f"Error processing EventTrigger: {e}", exc_info=True)

        return events

    @staticmethod
    def _map_value_to_midi(value: Any, min_val: float, max_val: float, randomness: float = 0.0, midi_min: int = 0, midi_max: int = 127) -> int:
        """
        Map an audio value to MIDI with custom output range.

        Args:
            value: Audio value to map
            min_val: Minimum value in audio range (defines start of linear mapping)
            max_val: Maximum value in audio range (defines end of linear mapping)
            randomness: Randomness factor (0-1)
            midi_min: Minimum MIDI output value (default 0)
            midi_max: Maximum MIDI output value (default 127)

        Returns:
            MIDI value (clamped to [midi_min, midi_max])
            
        Behavior:
        - Audio value at min_val maps to midi_min
        - Audio value at max_val maps to midi_max
        - Audio value < min_val extrapolates/clamps to lower values
        - Audio value > max_val extrapolates/clamps to higher values
        
        Example with min_val=0.5, max_val=1.0, midi_min=64, midi_max=127:
        - audio=0.0 → MIDI 64 (clamped)
        - audio=0.5 → MIDI 64
        - audio=0.75 → MIDI 96 (interpolated)
        - audio=1.0 → MIDI 127
        """
        if value is None:
            return midi_min

        # Handle string values (like keys)
        if isinstance(value, str):
            # For keys, use a stable hash (str hash() is randomized per process)
            # so a given key maps to the same MIDI value on every run
            return zlib.crc32(value.encode("utf-8")) % (midi_max - midi_min + 1) + midi_min

        # Convert to float for interpolation
        try:
            value = float(value)
        except (ValueError, TypeError):
            return midi_min

        # Interpolate using rule of three with custom MIDI range
        midi_value = MIDIMapper.interpolate(value, min_val, max_val, midi_min, midi_max)

        # Apply randomness
        if randomness > 0:
            midi_value = MIDIMapper.apply_randomness(midi_value, randomness, midi_min, midi_max)

        # Clamp and convert to int
        return int(max(midi_min, min(midi_max, midi_value)))
