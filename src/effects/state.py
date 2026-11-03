"""
MIDI Effect State Machine - Handles smooth transitions between MIDI values.

This state machine manages the smooth acceleration/deceleration of MIDI values
for each effect based on rapidness coefficients and audio analysis data.

Architecture:
- Each audio analysis field can control multiple MoshPro effects
- For each effect, we track: current MIDI value, goal MIDI value, and rapidness coefficient
- Updates occur at regular intervals (configurable ms)
- Value changes are smooth, using rapidness multiplier to control speed
"""

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Tuple

from ..midi import MIDIGenerator
from ..types import (AudioDataMapping, EffectMapping, EventEnvelope,
                     MoshProEffect)

logger = logging.getLogger(__name__)


@dataclass
class EffectState:
    """Tracks the state of a single MoshPro effect."""
    effect: MoshProEffect  # The effect being controlled
    current_value: int = 0  # Current MIDI value (0-127)
    goal_value: int = 0  # Target MIDI value from audio analysis (0-127)
    rapidness_coefficient: float = 1.0  # Speed multiplier for this effect
    min_audio_value: float = 0.0  # Min value from audio analysis field
    max_audio_value: float = 1.0  # Max value from audio analysis field
    min_midi_value: int = 0  # Min MIDI value to send (from effect mapping)
    max_midi_value: int = 127  # Max MIDI value to send (from effect mapping)
    ticks_since_last_send: int = 0  # Ticks since last MIDI message sent
    ticks_until_next_send: int = 0  # Ticks to wait before sending next message
    randomness_factor: float = 0.0  # Randomness applied to value changes


@dataclass
class EventEnvelopePlayback:
    """Tracks active playback of an event-triggered envelope.
    
    Envelopes sweep from min_value → max_value → min_value over duration_ms.
    """
    envelope: EventEnvelope  # Configuration for this envelope
    elapsed_ms: float = 0.0  # Time elapsed since envelope started (milliseconds)
    phase: str = "attack"  # "attack" (0→max) or "release" (max→0)
    
    def get_current_value(self) -> int:
        """Calculate current MIDI value based on envelope phase and elapsed time."""
        half_duration = self.envelope.duration_ms / 2.0
        
        if self.phase == "attack":
            # Ramp from midi_min to midi_max over first half of duration
            progress = min(1.0, self.elapsed_ms / half_duration)
            value_range = self.envelope.midi_max - self.envelope.midi_min
            return int(self.envelope.midi_min + progress * value_range)
        else:  # release
            # Ramp from midi_max to midi_min over second half of duration
            progress = min(1.0, (self.elapsed_ms - half_duration) / half_duration)
            value_range = self.envelope.midi_max - self.envelope.midi_min
            return int(self.envelope.midi_max - progress * value_range)
    
    def is_complete(self) -> bool:
        """Check if envelope has finished playing."""
        return self.elapsed_ms >= self.envelope.duration_ms


@dataclass
class AudioDataState:
    """Tracks state for a single audio analysis field."""
    analysis_field: str  # e.g., "fast.onset_strength"
    effect_states: Dict[Tuple[int, int], EffectState] = field(default_factory=dict)  # (channel, midi_code) -> EffectState
    current_audio_value: float = 0.0  # Current value of the audio field


class MIDIEffectStateManager:
    """
    Manages smooth MIDI value transitions for all effects.
    
    Uses event-based updates triggered by incoming audio frames (WebSocket),
    eliminating polling delays and reducing latency. Updates are processed
    when audio data arrives, ensuring immediate responsiveness.
    """

    # Configuration constants
    EVENT_BASED_UPDATES = True  # Use event-driven updates instead of polling
    RAPIDNESS_MULTIPLIER = 1.0  # Global multiplier for all rapidness coefficients
    GLOBAL_RANDOMNESS = 0.0  # Global randomness factor (0.0-1.0)

    def __init__(self, midi_generator: MIDIGenerator):
        """
        Initialize the state manager.

        Args:
            midi_generator: MIDIGenerator instance for sending MIDI messages
        """
        self.midi_generator = midi_generator
        self.audio_data_states: Dict[str, AudioDataState] = {}
        
        # Event envelope support
        self.event_envelopes: Dict[str, List[EventEnvelope]] = {}  # event_type -> [envelopes]
        self.active_envelopes: List[EventEnvelopePlayback] = []  # Currently playing envelopes
        
        logger.info("MIDI Effect State Manager initialized (event-based updates with envelope support)")

    def register_audio_field(self, analysis_field: str, mapping: AudioDataMapping):
        """
        Register an audio analysis field to be tracked.

        Args:
            analysis_field: Field name (e.g., "fast.onset_strength")
            mapping: AudioDataMapping defining which effects this field controls
        """
        if analysis_field not in self.audio_data_states:
            self.audio_data_states[analysis_field] = AudioDataState(analysis_field=analysis_field)
            logger.info(f"Registered audio field: {analysis_field}")

    def register_event_envelope(self, envelope: EventEnvelope):
        """
        Register an event envelope configuration.
        
        Args:
            envelope: EventEnvelope defining the trigger and sweep behavior
        """
        if envelope.event_type not in self.event_envelopes:
            self.event_envelopes[envelope.event_type] = []
        
        self.event_envelopes[envelope.event_type].append(envelope)
        logger.info(
            f"✓ Registered envelope: {envelope.event_type:10} → "
            f"{envelope.effect.effect_name:15} (CC {envelope.effect.midi_code:2} ch {envelope.effect.channel}) "
            f"{envelope.midi_min}→{envelope.midi_max} over {envelope.duration_ms}ms"
        )

    def trigger_event(self, event_type: str, timestamp_ms: float = 0.0):
        """
        Trigger an event and start all associated envelope effects.
        
        Args:
            event_type: Event type ("onset" or "beat")
            timestamp_ms: Optional timestamp in milliseconds
        """
        if event_type not in self.event_envelopes:
            logger.warning(f"⚠️  Event type '{event_type}' triggered but NO envelopes registered for it. Available types: {list(self.event_envelopes.keys())}")
            return
        
        logger.info(f"🎬 Triggering event '{event_type}' with {len(self.event_envelopes[event_type])} envelope(s)")
        for envelope in self.event_envelopes[event_type]:
            playback = EventEnvelopePlayback(envelope=envelope)
            self.active_envelopes.append(playback)
            logger.info(f"   ✓ Started envelope: {event_type} → {envelope.effect.effect_name} (CC {envelope.effect.midi_code} ch {envelope.effect.channel})")

    def update_audio_value(
        self,
        analysis_field: str,
        audio_value: float,
        mapping: AudioDataMapping,
        randomness_factor: float = 0.0,
    ):
        """
        Update the audio value for a field and calculate new MIDI goal values.

        Args:
            analysis_field: Field name (e.g., "fast.onset_strength")
            audio_value: Current value from audio analysis
            mapping: AudioDataMapping defining the effect mappings
            randomness_factor: Randomness factor for this update (0.0-1.0)
        """
        if analysis_field not in self.audio_data_states:
            self.register_audio_field(analysis_field, mapping)

        data_state = self.audio_data_states[analysis_field]
        data_state.current_audio_value = audio_value

        # Process each effect mapping for this audio field
        for effect_mapping in mapping.possible_effects:
            # Check if audio value is within this mapping's range
            if not (effect_mapping.min_value <= audio_value <= effect_mapping.max_value):
                continue

            # Check threshold if specified
            if effect_mapping.threshold is not None:
                if audio_value < effect_mapping.threshold:
                    continue

            # Calculate goal MIDI value based on audio value range mapping to MIDI range
            normalized_value = (audio_value - effect_mapping.min_value) / (
                effect_mapping.max_value - effect_mapping.min_value
            )
            # Clamp to 0-1
            normalized_value = max(0.0, min(1.0, normalized_value))

            # For each effect in this mapping
            for effect in effect_mapping.effect:
                effect_key = (effect.channel, effect.midi_code)

                # Create or update effect state
                if effect_key not in data_state.effect_states:
                    effect_state = EffectState(
                        effect=effect,
                        current_value=0,
                        goal_value=0,
                        rapidness_coefficient=1.0,
                        min_midi_value=0,
                        max_midi_value=127,
                        randomness_factor=effect_mapping.randomness + randomness_factor,
                    )
                    data_state.effect_states[effect_key] = effect_state
                else:
                    effect_state = data_state.effect_states[effect_key]
                    effect_state.randomness_factor = effect_mapping.randomness + randomness_factor

                # Calculate new goal MIDI value
                # Map from [0, 1] to [min_midi_value, max_midi_value]
                goal_midi_value = int(
                    effect_state.min_midi_value +
                    normalized_value * (effect_state.max_midi_value - effect_state.min_midi_value)
                )
                goal_midi_value = max(0, min(127, goal_midi_value))

                effect_state.goal_value = goal_midi_value

    def _calculate_ticks_until_next_send(self, effect_state: EffectState) -> int:
        """
        Calculate how many ticks until the next MIDI message should be sent.

        Uses the rapidness coefficient to determine speed of value change.

        Args:
            effect_state: The effect state to calculate for

        Returns:
            Number of ticks (intervals of UPDATE_INTERVAL_MS) to wait
        """
        if effect_state.current_value == effect_state.goal_value:
            return 0

        # Value range to cover
        value_range = abs(effect_state.goal_value - effect_state.current_value)

        # Calculate speed: how many MIDI units per tick
        # rapidness_coefficient: higher = faster changes
        # RAPIDNESS_MULTIPLIER: global speed control
        speed_factor = (
            effect_state.rapidness_coefficient * self.RAPIDNESS_MULTIPLIER
        )

        # Minimum speed is 1 unit per tick, maximum is limited by the value range
        if speed_factor <= 0:
            speed_factor = 0.1  # Prevent division by zero

        # Calculate ticks needed: value_range / speed_factor
        # If speed_factor >= value_range, send immediately (1 tick)
        ticks = max(1, int(value_range / speed_factor))

        return ticks

    def _apply_randomness(self, value: int, randomness_factor: float) -> int:
        """
        Apply randomness to a MIDI value.

        Args:
            value: Original MIDI value
            randomness_factor: Randomness factor (0.0-1.0)

        Returns:
            Modified MIDI value with randomness applied
        """
        if randomness_factor <= 0:
            return value

        import random
        max_deviation = int(127 * randomness_factor)
        deviation = random.randint(-max_deviation, max_deviation)
        result = value + deviation
        return max(0, min(127, result))

    def process_frame_update(self):
        """
        Process all effect states and send MIDI messages as needed.
        
        Called when a new audio frame arrives (event-driven).
        Uses the rapidness coefficient to smooth transitions over multiple frames.
        Each frame is treated as a "tick" for calculating smooth value changes.
        """
        if not self.midi_generator.is_connected:
            return

        for analysis_field, data_state in self.audio_data_states.items():
            for effect_key, effect_state in data_state.effect_states.items():
                # Increment tick counter for this effect
                effect_state.ticks_since_last_send += 1
                
                # Check if enough ticks have passed to send next MIDI message
                if effect_state.ticks_since_last_send >= effect_state.ticks_until_next_send:
                    if effect_state.current_value != effect_state.goal_value:
                        # Move value toward goal (smooth transition, 1 unit per send)
                        if effect_state.current_value < effect_state.goal_value:
                            effect_state.current_value += 1
                        else:
                            effect_state.current_value -= 1

                        # Apply randomness
                        midi_value = self._apply_randomness(
                            effect_state.current_value,
                            effect_state.randomness_factor + self.GLOBAL_RANDOMNESS
                        )

                        # Send MIDI message
                        self.midi_generator.send_control_change(
                            control=effect_state.effect.midi_code,
                            value=midi_value,
                            channel=effect_state.effect.channel
                        )

                        logger.debug(
                            f"Sent MIDI (event-driven): {effect_state.effect.effect_name} "
                            f"(ch={effect_state.effect.channel}, cc={effect_state.effect.midi_code}) "
                            f"value={midi_value} (goal={effect_state.goal_value}) "
                            f"[frame {effect_state.ticks_since_last_send}/{effect_state.ticks_until_next_send}]"
                        )

                        # Calculate next send time based on rapidness
                        effect_state.ticks_until_next_send = self._calculate_ticks_until_next_send(effect_state)
                        effect_state.ticks_since_last_send = 0
                    else:
                        # Reached goal, no more updates needed for this effect
                        effect_state.ticks_until_next_send = 0
                        effect_state.ticks_since_last_send = 0
        
        # Process active event envelopes
        self._process_active_envelopes()

    def _process_active_envelopes(self):
        """
        Process all active event envelope effects.
        
        Envelopes sweep from min→max→min over their configured duration.
        """
        if self.active_envelopes:
            logger.debug(f"Processing {len(self.active_envelopes)} active envelope(s)")
        
        envelopes_to_remove = []
        
        for idx, playback in enumerate(self.active_envelopes):
            # Increment elapsed time by one frame
            playback.elapsed_ms += 1  # Assuming 1 frame = 1ms; adjust if needed
            
            # Check if we should transition from attack to release phase
            if playback.phase == "attack" and playback.elapsed_ms >= playback.envelope.duration_ms / 2.0:
                playback.phase = "release"
            
            # Get current envelope value
            current_value = playback.get_current_value()
            
            # Send MIDI message
            self.midi_generator.send_control_change(
                control=playback.envelope.effect.midi_code,
                value=current_value,
                channel=playback.envelope.effect.channel
            )
            
            logger.debug(
                f"Envelope MIDI: {playback.envelope.effect.effect_name} "
                f"(ch={playback.envelope.effect.channel}, cc={playback.envelope.effect.midi_code}) "
                f"→ {current_value} ({playback.phase} {playback.elapsed_ms:.0f}/{playback.envelope.duration_ms}ms)"
            )
            
            # Check if envelope is complete
            if playback.is_complete():
                envelopes_to_remove.append(idx)
        
        # Remove completed envelopes (iterate in reverse to avoid index issues)
        for idx in reversed(envelopes_to_remove):
            removed = self.active_envelopes.pop(idx)
            logger.info(f"✓ Envelope completed: {removed.envelope.effect.effect_name}")

    def update(self):
        """
        Update all effect states and send MIDI messages as needed.

        Called at regular intervals (UPDATE_INTERVAL_MS) for backwards compatibility.
        With event-based updates, prefer process_frame_update() instead.
        """
        if not self.midi_generator.is_connected:
            return

        for analysis_field, data_state in self.audio_data_states.items():
            for effect_key, effect_state in data_state.effect_states.items():
                # Check if we should send a new MIDI message
                if effect_state.ticks_since_last_send >= effect_state.ticks_until_next_send:
                    if effect_state.current_value != effect_state.goal_value:
                        # Move value toward goal
                        if effect_state.current_value < effect_state.goal_value:
                            effect_state.current_value += 1
                        else:
                            effect_state.current_value -= 1

                        # Apply randomness
                        midi_value = self._apply_randomness(
                            effect_state.current_value,
                            effect_state.randomness_factor + self.GLOBAL_RANDOMNESS
                        )

                        # Send MIDI message
                        self.midi_generator.send_control_change(
                            control=effect_state.effect.midi_code,
                            value=midi_value,
                            channel=effect_state.effect.channel
                        )

                        logger.debug(
                            f"Sent MIDI: {effect_state.effect.effect_name} "
                            f"(ch={effect_state.effect.channel}, cc={effect_state.effect.midi_code}) "
                            f"value={midi_value} (goal={effect_state.goal_value})"
                        )

                        # Calculate next send time
                        effect_state.ticks_until_next_send = self._calculate_ticks_until_next_send(effect_state)
                        effect_state.ticks_since_last_send = 0
                    else:
                        # Reached goal, no more updates needed for this effect
                        effect_state.ticks_until_next_send = 0
                else:
                    # Not time to send yet
                    effect_state.ticks_since_last_send += 1

    async def start(self):
        """
        Initialize the state manager.
        
        In event-based mode, this is a no-op as updates are triggered by frames.
        Kept for backwards compatibility.
        """
        logger.info("MIDI Effect State Manager ready for event-driven updates (no polling loop)")

    async def stop(self):
        """
        Stop the state manager.
        
        In event-based mode, this is a no-op as there's no polling loop.
        Kept for backwards compatibility.
        """
        logger.info("MIDI Effect State Manager stopped")

    def set_update_interval(self, milliseconds: int):
        """
        Set the update interval (deprecated with event-based updates).
        
        This method is kept for backwards compatibility but has no effect
        as the system now uses event-driven updates triggered by audio frames.
        
        Args:
            milliseconds: Previously used for polling interval (now ignored)
        """
        logger.warning(
            f"set_update_interval({milliseconds}ms) is deprecated with event-based updates. "
            "Use set_rapidness_multiplier() to control transition speed instead."
        )

    def set_rapidness_multiplier(self, multiplier: float):
        """Set the global rapidness multiplier."""
        self.RAPIDNESS_MULTIPLIER = max(0.1, multiplier)  # Minimum 0.1
        logger.info(f"Rapidness multiplier set to {self.RAPIDNESS_MULTIPLIER}")

    def set_global_randomness(self, randomness: float):
        """Set the global randomness factor."""
        self.GLOBAL_RANDOMNESS = max(0.0, min(1.0, randomness))  # Clamp 0-1
        logger.info(f"Global randomness set to {self.GLOBAL_RANDOMNESS}")

    def reset(self):
        """Reset all effect states."""
        for data_state in self.audio_data_states.values():
            for effect_state in data_state.effect_states.values():
                effect_state.current_value = 0
                effect_state.goal_value = 0
                effect_state.ticks_since_last_send = 0
                effect_state.ticks_until_next_send = 0
        logger.info("All effect states reset")

    def get_effect_state(self, analysis_field: str, channel: int, midi_code: int) -> Optional[EffectState]:
        """Get the state of a specific effect."""
        if analysis_field not in self.audio_data_states:
            return None
        effect_key = (channel, midi_code)
        return self.audio_data_states[analysis_field].effect_states.get(effect_key)

    def get_all_states(self) -> Dict[str, Dict]:
        """Get all effect states as a dictionary for debugging."""
        states = {}
        for analysis_field, data_state in self.audio_data_states.items():
            states[analysis_field] = {
                "current_audio_value": data_state.current_audio_value,
                "effects": {
                    f"{es.effect.effect_name}_{es.effect.channel}_{es.effect.midi_code}": {
                        "current_value": es.current_value,
                        "goal_value": es.goal_value,
                        "rapidness_coefficient": es.rapidness_coefficient,
                        "randomness_factor": es.randomness_factor,
                    }
                    for es in data_state.effect_states.values()
                }
            }
        return states
