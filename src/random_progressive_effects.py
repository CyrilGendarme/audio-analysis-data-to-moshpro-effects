"""
Random progressive effects scheduler.

Manages random triggering of progressive effects (bleach, solarize, half_tone)
that span multiple beats with smooth transitions.
"""

import logging
import random
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from src.types import MIDIEvent, AudioAnalysisFrame

logger = logging.getLogger(__name__)


class ProgressiveEffectType(Enum):
    """Types of progressive effects."""
    BLEACH = "bleach"
    SOLARIZE = "solarize"
    HALF_TONE = "half_tone"


@dataclass
class ProgressiveEffect:
    """Configuration for a progressive effect."""
    effect_type: ProgressiveEffectType
    channel: int
    min_value: int = 0  # MIDI value at start/end (min)
    max_value: int = 127  # MIDI value at peak (max)


@dataclass
class RandomEffectEvent:
    """Scheduled random progressive effect event."""
    effect: ProgressiveEffect
    start_beat: int  # Beat where effect starts
    duration_beats: int  # Total duration (8, 16, or 32)
    transition_points: List[int] = field(default_factory=list)  # Beat positions for value changes
    scheduled_values: List[int] = field(default_factory=list)  # MIDI values at each point


class RandomProgressiveEffectManager:
    """
    Manages random triggering of progressive effects synchronized to beats/bars.
    
    Progressive effects:
    - Trigger at bar boundaries
    - Last for 8, 16, or 32 beats
    - Transition: min -> max -> min across the duration
    - Frequency configurable (e.g., 25% chance per bar)
    """

    def __init__(
        self,
        progressive_effects: Dict[str, ProgressiveEffect],
        trigger_frequency: float = 0.25,
        beats_per_bar: int = 4,
    ):
        """
        Initialize random progressive effects manager.

        Args:
            progressive_effects: Dict mapping effect names to ProgressiveEffect configs
            trigger_frequency: Probability (0-1) of effect triggering per bar
                             e.g., 0.25 = 25% chance per bar
            beats_per_bar: Beats in a musical bar (default 4/4 time)
        """
        self.progressive_effects = progressive_effects
        self.trigger_frequency = max(0.0, min(1.0, trigger_frequency))  # Clamp 0-1
        self.beats_per_bar = beats_per_bar

        # State tracking
        self.current_beat: float = 0.0  # Fractional beat position
        self.current_bar: int = 0  # Bar number
        self.last_bar: int = -1  # Last bar we checked for triggering

        # Active effects
        self.active_effects: List[RandomEffectEvent] = []

        # Timing state
        self.beat_duration_ms: float = 500.0  # Updated from BPM
        self.last_bpm: Optional[float] = None

    def update_from_frame(
        self, frame: AudioAnalysisFrame, on_effect_callback: Optional[Callable[[RandomEffectEvent], None]] = None
    ) -> List[MIDIEvent]:
        """
        Update state from audio analysis frame and generate MIDI events.

        Args:
            frame: Current audio analysis frame
            on_effect_callback: Called when new effect is triggered

        Returns:
            List of generated MIDI events for progressive effects
        """
        events = []

        # Update BPM and timing
        if frame.bpm_consensus and frame.bpm_consensus.bpm:
            bpm = frame.bpm_consensus.bpm
            if bpm > 0:
                self.beat_duration_ms = (60.0 / bpm) * 1000.0
                self.last_bpm = bpm

        # Update beat position based on frame timestamp
        if frame.fast or frame.medium or frame.slow:
            # Use the most recent timestamp available
            timestamp_s = (
                frame.fast.timestamp_s if frame.fast
                else (frame.medium.timestamp_s if frame.medium else frame.slow.timestamp_s)
            )
            # This is approximate - in a real system, track elapsed time
            # For now, just use frame timestamp
            pass

        # Check for bar boundary and trigger random effect
        if frame.bpm_consensus and frame.bpm_consensus.bpm:
            self._check_bar_boundary(on_effect_callback)

        # Generate MIDI events from active effects
        events.extend(self._generate_effect_events())

        # Clean up finished effects
        self.active_effects = [e for e in self.active_effects if e.start_beat + e.duration_beats > self.current_beat]

        return events

    def _check_bar_boundary(self, on_effect_callback: Optional[Callable[[RandomEffectEvent], None]] = None):
        """
        Check if we've crossed a bar boundary and trigger random effect if appropriate.

        Args:
            on_effect_callback: Called when new effect is triggered
        """
        current_bar = int(self.current_beat // self.beats_per_bar)

        if current_bar > self.last_bar:
            self.last_bar = current_bar

            # Roll for random effect trigger
            if random.random() < self.trigger_frequency:
                self._trigger_random_effect(on_effect_callback)

    def _trigger_random_effect(self, on_effect_callback: Optional[Callable[[RandomEffectEvent], None]] = None):
        """
        Trigger a random progressive effect at current bar.

        Args:
            on_effect_callback: Called when new effect is triggered
        """
        if not self.progressive_effects:
            return

        # Pick random effect
        effect = random.choice(list(self.progressive_effects.values()))

        # Pick random duration (8, 16, or 32 beats)
        duration_beats = random.choice([8, 16, 32])

        # Create event
        event = RandomEffectEvent(
            effect=effect,
            start_beat=int(self.current_beat),
            duration_beats=duration_beats,
        )

        # Calculate transition points and values
        self._calculate_transition_schedule(event)

        # Add to active effects
        self.active_effects.append(event)

        logger.info(
            f"Random {effect.effect_type.value} effect triggered at beat {event.start_beat}, "
            f"duration {duration_beats} beats"
        )

        if on_effect_callback:
            on_effect_callback(event)

    def _calculate_transition_schedule(self, event: RandomEffectEvent):
        """
        Calculate MIDI value transitions for an effect.

        Transitions: min -> max -> min across the duration.

        Args:
            event: RandomEffectEvent to schedule
        """
        duration = event.duration_beats
        mid_point = duration // 2

        # Create transition points every beat
        event.transition_points = list(range(0, duration + 1))
        event.scheduled_values = []

        for beat_offset in event.transition_points:
            if beat_offset <= mid_point:
                # First half: ramp from min to max
                progress = beat_offset / mid_point if mid_point > 0 else 0
            else:
                # Second half: ramp from max to min
                progress = (duration - beat_offset) / (duration - mid_point) if (duration - mid_point) > 0 else 0

            # Interpolate between min and max
            value = int(
                event.effect.min_value + progress * (event.effect.max_value - event.effect.min_value)
            )
            event.scheduled_values.append(max(0, min(127, value)))

    def _generate_effect_events(self) -> List[MIDIEvent]:
        """
        Generate MIDI events for currently active progressive effects.

        Returns:
            List of MIDI events to send
        """
        events = []

        for effect_event in self.active_effects:
            beat_offset = int(self.current_beat - effect_event.start_beat)

            if 0 <= beat_offset < len(effect_event.scheduled_values):
                value = effect_event.scheduled_values[beat_offset]
                midi_event = MIDIEvent(
                    channel=effect_event.effect.channel,
                    control=1,  # CC1 for progressive effect control (mod wheel equivalent)
                    control_value=value,
                )
                events.append(midi_event)

        return events

    def advance_beat(self, beats: float = 1.0):
        """
        Manually advance the beat counter.

        Args:
            beats: Number of beats to advance
        """
        self.current_beat += beats

    def set_trigger_frequency(self, frequency: float):
        """
        Set the trigger frequency for random effects.

        Args:
            frequency: Probability (0-1) of effect triggering per bar
        """
        self.trigger_frequency = max(0.0, min(1.0, frequency))
        logger.debug(f"Random effect trigger frequency set to {self.trigger_frequency:.1%}")

    def get_active_effects(self) -> List[RandomEffectEvent]:
        """Get list of currently active effects."""
        return self.active_effects.copy()

    def get_state(self) -> Dict:
        """Get current state for debugging/monitoring."""
        return {
            "current_beat": self.current_beat,
            "current_bar": self.current_bar,
            "active_effects_count": len(self.active_effects),
            "trigger_frequency": self.trigger_frequency,
            "bpm": self.last_bpm,
            "active_effects": [
                {
                    "effect": e.effect.effect_type.value,
                    "start_beat": e.start_beat,
                    "duration_beats": e.duration_beats,
                }
                for e in self.active_effects
            ],
        }
