"""MIDI value mapping and interpolation."""

import logging
import random
from typing import Any, Dict, Union

from ..types import (AudioAnalysisFrame, AudioDataMapping, EffectMapping,
                     EventTrigger, MIDIEvent)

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

        logger.debug(f"Processing {len(triggers)} triggers/mappings")
        
        for i, trigger in enumerate(triggers):
            trigger_type = type(trigger).__name__
            logger.debug(f"Processing item {i}: type={trigger_type}")

            # Handle new AudioDataMapping format
            if isinstance(trigger, AudioDataMapping):
                events.extend(MIDIMapper._process_audio_data_mapping(frame, trigger))
            
            # Handle legacy EventTrigger format
            elif isinstance(trigger, EventTrigger):
                events.extend(MIDIMapper._process_event_trigger(frame, trigger))
            
            else:
                logger.warning(f"Unknown trigger type: {trigger_type}, skipping")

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
            logger.info(f"  📊 Mapping '{mapping.analysis_field}' = {value}")
            
            if value is None:
                return events
            
            # Check each possible effect
            for effect_idx, effect_mapping in enumerate(mapping.possible_effects):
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
                            logger.debug(f"      Threshold check skipped (non-numeric value: {value})")
                            continue
                        
                        if numeric_value < effect_mapping.threshold:
                            logger.debug(f"      Threshold not met: {numeric_value} < {effect_mapping.threshold}")
                            continue
                    except (ValueError, TypeError):
                        logger.debug(f"      Cannot convert to numeric: {value}")
                        continue
                
                # Map to MIDI value
                midi_value = MIDIMapper._map_value_to_midi(
                    value,
                    effect_mapping.min_value,
                    effect_mapping.max_value,
                    effect_mapping.randomness
                )
                
                logger.debug(f"      MIDI value: {midi_value}")
                
                # Create event for each effect in the mapping
                # All effects use Control Change (CC), not Note On
                for effect in effect_mapping.effect:
                    event = MIDIEvent(
                        channel=effect.channel,
                        note=None,
                        velocity=midi_value,
                        control=effect.midi_code,
                        control_value=midi_value,
                    )
                    events.append(event)
                    logger.info(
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
                logger.info(
                    f"      ✨ {trigger.event_name} (ch={trigger.channel}, "
                    f"cc={trigger.midi_code}, value={midi_value})"
                )
        
        except Exception as e:
            logger.error(f"Error processing EventTrigger: {e}", exc_info=True)

        return events

    @staticmethod
    def _map_value_to_midi(value: Any, min_val: float, max_val: float, randomness: float = 0.0) -> int:
        """
        Map an audio value to MIDI (0-127).

        Args:
            value: Audio value to map
            min_val: Minimum value in audio range
            max_val: Maximum value in audio range
            randomness: Randomness factor (0-1)

        Returns:
            MIDI value (0-127)
        """
        if value is None:
            return 0

        # Handle string values (like keys)
        if isinstance(value, str):
            # For keys, use hash to generate consistent but varied values
            hash_val = abs(hash(value)) % 128
            return hash_val

        # Convert to float for interpolation
        try:
            value = float(value)
        except (ValueError, TypeError):
            return 0

        # Interpolate using rule of three
        midi_value = MIDIMapper.interpolate(value, min_val, max_val, 0, 127)

        # Apply randomness
        if randomness > 0:
            midi_value = MIDIMapper.apply_randomness(midi_value, randomness, 0, 127)

        # Clamp and convert to int
        return int(max(0, min(127, midi_value)))
