"""State machine for consuming audio analysis frames and generating MIDI."""

import logging
from enum import Enum
from typing import Callable, Dict, List, Optional, Tuple

from ..config import RandomProgressiveEffectManager
from ..effects import MIDIMapper
from ..midi import MIDIGenerator
from ..types import (AudioAnalysisFrame, AudioDataMapping, EventTrigger,
                     MIDIEvent)
from .tonality_mapper import TonalityMapper

logger = logging.getLogger(__name__)


class StateMachineState(Enum):
    """State machine states."""
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    STOPPING = "stopping"


class AudioAnalysisStateMachine:
    """
    State machine for consuming audio analysis frames and generating MIDI events.

    Flow:
    1. IDLE -> receive frame -> PROCESSING
    2. PROCESSING -> evaluate triggers -> generate MIDI -> LISTENING
    3. LISTENING -> receive frame -> PROCESSING
    """

    # MIDI CC for hue control (MoshPro HUE_CYCLE_HUE effect)
    HUE_CONTROL_CC = 26
    # MIDI channel for hue control
    HUE_CONTROL_CHANNEL = 0

    def __init__(
        self,
        midi_generator: MIDIGenerator,
        triggers_config: Dict[str, List[EventTrigger]],
        on_event_callback: Optional[Callable[[List[MIDIEvent]], None]] = None,
        random_effect_manager: Optional[RandomProgressiveEffectManager] = None,
    ):
        """
        Initialize state machine.

        Args:
            midi_generator: MIDI output generator
            triggers_config: Dict mapping tier names to trigger lists
            on_event_callback: Called when MIDI events are generated
            random_effect_manager: Optional manager for random progressive effects
        """
        self.midi_generator = midi_generator
        self.triggers_config = triggers_config
        self.on_event_callback = on_event_callback
        self.random_effect_manager = random_effect_manager
        self.state = StateMachineState.IDLE
        self.last_frame: Optional[AudioAnalysisFrame] = None
        self.last_key: Optional[str] = None
        self.current_hue: Optional[float] = None  # 0-1 hue value
        self.active_notes: Dict[int, int] = {}  # note -> velocity mapping

    @staticmethod
    def rgb_to_hue(rgb: Tuple[int, int, int]) -> float:
        """
        Convert RGB color to HSV hue value (0-1).

        Args:
            rgb: RGB tuple (0-255, 0-255, 0-255)

        Returns:
            Hue value in range [0, 1)
        """
        r, g, b = [x / 255.0 for x in rgb]
        max_val = max(r, g, b)
        min_val = min(r, g, b)
        delta = max_val - min_val

        if delta == 0:
            hue = 0.0
        elif max_val == r:
            hue = ((g - b) / delta) % 6
        elif max_val == g:
            hue = (b - r) / delta + 2
        else:  # max_val == b
            hue = (r - g) / delta + 4

        hue = hue / 6.0
        return hue

    def transition(self, new_state: StateMachineState):
        """Transition to new state."""
        if self.state != new_state:
            logger.debug(f"State transition: {self.state.value} -> {new_state.value}")
            self.state = new_state

    def _get_triggers_for_tier(self, tier: str) -> List[EventTrigger]:
        """
        Extract triggers from tier configuration.

        Handles both new format {"type": "triggers"/"mappings", "data": [...]}
        and legacy format [triggers/mappings].

        Args:
            tier: Tier name ("fast", "medium", "slow", "bpm_beat")

        Returns:
            List of EventTrigger objects
        """
        if tier not in self.triggers_config:
            logger.debug(f"No config for tier: {tier}")
            return []

        tier_config = self.triggers_config[tier]
        logger.debug(f"Tier '{tier}' config type: {type(tier_config).__name__}")
        logger.debug(f"Tier '{tier}' config: {tier_config}")

        # New format: {"type": "...", "data": [...]}
        if isinstance(tier_config, dict) and "data" in tier_config:
            data = tier_config["data"]
            logger.debug(f"Extracted {len(data)} items from tier '{tier}' (new format)")
            if data:
                logger.debug(f"First item type: {type(data[0]).__name__}, value: {data[0]}")
            return data

        # Legacy format: direct list
        if isinstance(tier_config, list):
            logger.debug(f"Using {len(tier_config)} items from tier '{tier}' (legacy format)")
            if tier_config:
                logger.debug(f"First item type: {type(tier_config[0]).__name__}, value: {tier_config[0]}")
            return tier_config

        logger.warning(f"Unexpected tier config format for '{tier}': {type(tier_config).__name__}")
        return []

    async def process_frame(self, frame: AudioAnalysisFrame) -> List[MIDIEvent]:
        """
        Process an incoming audio analysis frame.

        Args:
            frame: AudioAnalysisFrame from API

        Returns:
            List of generated MIDI events
        """
        self.last_frame = frame

        # Transition to processing
        self.transition(StateMachineState.PROCESSING)

        # Generate MIDI events from all applicable triggers
        events = []

        # Process fast features
        if frame.fast and "fast" in self.triggers_config:
            fast_triggers = self._get_triggers_for_tier("fast")
            fast_events = self._process_tier_triggers(frame, fast_triggers)
            events.extend(fast_events)

        # Process medium features
        if frame.medium and "medium" in self.triggers_config:
            medium_triggers = self._get_triggers_for_tier("medium")
            medium_events = self._process_tier_triggers(frame, medium_triggers)
            events.extend(medium_events)

        # Process slow features
        if frame.slow and "slow" in self.triggers_config:
            slow_triggers = self._get_triggers_for_tier("slow")
            slow_events = self._process_tier_triggers(frame, slow_triggers)
            events.extend(slow_events)

        # Track key changes and send hue MIDI messages (independent of slow triggers)
        if frame.slow and frame.slow.detected_key and frame.slow.detected_key != self.last_key:
            self.last_key = frame.slow.detected_key
            tonality = TonalityMapper.get_tonality(self.last_key)
            if tonality:
                logger.info(
                    f"Key changed to {self.last_key}: color={tonality.color}, "
                    f"shape={tonality.shape}"
                )
                # Convert color to hue and send MIDI message
                new_hue = self.rgb_to_hue(tonality.color)
                hue_event = self._create_hue_event(new_hue)
                if hue_event:
                    events.append(hue_event)
                    self.current_hue = new_hue
                    logger.info(f"Tonality hue set to {new_hue:.3f}")

        # Process BPM estimates
        if frame.bpm_estimates and "bpm_beat" in self.triggers_config:
            bpm_triggers = self._get_triggers_for_tier("bpm_beat")
            bpm_events = self._process_tier_triggers(frame, bpm_triggers)
            events.extend(bpm_events)

        # Process random progressive effects
        if self.random_effect_manager:
            random_events = self.random_effect_manager.update_from_frame(frame)
            events.extend(random_events)

        # Send all events
        if events:
            logger.info(f"Generated {len(events)} MIDI events")
            self.midi_generator.send_events(events)

            if self.on_event_callback:
                self.on_event_callback(events)

        # Transition to listening
        self.transition(StateMachineState.LISTENING)

        return events

    def _process_tier_triggers(self, frame: AudioAnalysisFrame, triggers: list) -> List[MIDIEvent]:
        """
        Process triggers for a tier.
        
        Handles both new AudioDataMapping format and legacy EventTrigger format.
        Both get converted to MIDI events which are then sent with built-in smoothing.

        Args:
            frame: Current audio analysis frame
            triggers: List of trigger configurations (AudioDataMapping or EventTrigger)

        Returns:
            List of MIDI events generated from triggers
        """
        logger.debug(f"_process_tier_triggers called with {len(triggers)} triggers")
        for i, t in enumerate(triggers):
            logger.debug(f"  Trigger {i}: {type(t).__name__}")
        # Use MIDIMapper to process triggers - it handles both AudioDataMapping and EventTrigger
        events = MIDIMapper.create_midi_events(frame, triggers)
        logger.debug(f"_process_tier_triggers generated {len(events)} events")
        return events

    def get_current_tonality(self):
        """Get current detected tonality information."""
        if not self.last_frame or not self.last_frame.slow:
            return None

        key = self.last_frame.slow.detected_key
        if not key:
            return None

        return TonalityMapper.get_tonality(key)

    def get_frame_stats(self) -> Dict[str, any]:
        """Get statistics about processed frames."""
        if not self.last_frame:
            return {}

        stats = {
            "current_key": self.last_key,
        }

        if self.last_frame.fast:
            stats.update({
                "onset_detected": self.last_frame.fast.onset_detected,
                "onset_strength": self.last_frame.fast.onset_strength,
                "raw_energy": self.last_frame.fast.raw_energy,
            })

        if self.last_frame.medium:
            stats.update({
                "bass_energy": self.last_frame.medium.bass_energy,
                "mid_energy": self.last_frame.medium.mid_energy,
                "high_energy": self.last_frame.medium.high_energy,
            })

        if self.last_frame.slow:
            stats.update({
                "estimated_bpm": self.last_frame.slow.estimated_bpm,
                "beat_detected": self.last_frame.slow.beat_detected,
                "beat_confidence": self.last_frame.slow.beat_confidence,
                "overall_amplitude": self.last_frame.slow.overall_amplitude,
            })

        if self.last_frame.bpm_consensus:
            stats.update({
                "consensus_bpm": self.last_frame.bpm_consensus.bpm,
                "consensus_confidence": self.last_frame.bpm_consensus.confidence,
            })

        return stats

    def _create_hue_event(self, hue: float) -> Optional[MIDIEvent]:
        """
        Create a MIDI event for hue control.

        Args:
            hue: Hue value (0-1)

        Returns:
            MIDIEvent for CC 26 hue control, or None if invalid
        """
        if hue < 0 or hue > 1:
            logger.warning(f"Invalid hue value: {hue}, expected 0-1")
            return None

        # Map hue (0-1) to CC value (0-127)
        cc_value = int(round(hue * 127))
        cc_value = max(0, min(127, cc_value))  # Clamp to valid range

        return MIDIEvent(
            channel=self.HUE_CONTROL_CHANNEL,
            control=self.HUE_CONTROL_CC,
            control_value=cc_value,
        )

    def reset(self):
        """Reset state machine."""
        self.transition(StateMachineState.IDLE)
        self.last_frame = None
        self.last_key = None
        self.current_hue = None
        self.active_notes = {}
        self.midi_generator.panic()
        logger.info("State machine reset")

    def get_state(self) -> str:
        """Get current state name."""
        return self.state.value

    def get_current_hue(self) -> Optional[float]:
        """
        Get current hue value.

        Returns:
            Current hue value (0-1) or None if not set
        """
        return self.current_hue

    def get_random_effects_state(self) -> Optional[Dict]:
        """
        Get state information about random progressive effects.

        Returns:
            Dict with random effects state, or None if manager not initialized
        """
        if self.random_effect_manager:
            return self.random_effect_manager.get_state()
        return None

    def set_random_effects_frequency(self, frequency: float):
        """
        Set the trigger frequency for random progressive effects.

        Args:
            frequency: Probability (0-1) of effect triggering per bar
        """
        if self.random_effect_manager:
            self.random_effect_manager.set_trigger_frequency(frequency)
            logger.info(f"Random effects trigger frequency set to {frequency:.1%}")
