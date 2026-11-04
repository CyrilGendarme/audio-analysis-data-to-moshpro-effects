"""State machine for consuming audio analysis frames and generating MIDI."""

import logging
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..config import RandomProgressiveEffectManager
from ..effects import MIDIMapper
from ..midi import MIDIGenerator
from ..types import AudioAnalysisFrame, ControlEvent, EventTrigger, MIDIEvent, Tonality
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

    TIERS = ("fast", "medium", "slow", "bpm_beat")

    def __init__(
        self,
        midi_generator: MIDIGenerator,
        triggers_config: Dict[str, List[EventTrigger]],
        on_event_callback: Optional[Callable[[List[MIDIEvent]], None]] = None,
        random_effect_manager: Optional[RandomProgressiveEffectManager] = None,
        tonalities: Optional[Dict[str, Tonality]] = None,
        control_bus=None,
    ):
        """
        Initialize state machine.

        Args:
            midi_generator: MIDI output generator
            triggers_config: Dict mapping tier names to trigger lists
            on_event_callback: Called when MIDI events are generated
            random_effect_manager: Optional manager for random progressive effects
            tonalities: Optional key -> Tonality overrides (e.g. from a tonality config);
                keys not listed fall back to the built-in circle-of-fifths map
            control_bus: Optional ControlBus receiving video/light control values
                (mappings whose effect is a ControlTarget) and the key hue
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
        self.tonalities: Dict[str, Tonality] = dict(tonalities or {})
        self.control_bus = control_bus
        # Triggers per tier, resolved once (the config does not change at runtime)
        self._tier_triggers: Dict[str, list] = {
            tier: self._get_triggers_for_tier(tier) for tier in self.TIERS
        }
        # Last version of each tier that was evaluated (see _tier_changed)
        self._tier_versions: Dict[str, object] = {}
        self.frames_processed = 0
        self.tier_evaluations = 0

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
            if logger.isEnabledFor(logging.DEBUG):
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
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"No config for tier: {tier}")
            return []

        tier_config = self.triggers_config[tier]

        # New format: {"type": "...", "data": [...]}
        if isinstance(tier_config, dict) and "data" in tier_config:
            return list(tier_config["data"])

        # Legacy format: direct list
        if isinstance(tier_config, list):
            return list(tier_config)

        logger.warning(f"Unexpected tier config format for '{tier}': {type(tier_config).__name__}")
        return []

    @staticmethod
    def _tier_version(frame: AudioAnalysisFrame, tier: str):
        """Identity of a tier's data in this frame, or None when the frame has none.

        The API pushes the whole snapshot on every update (up to API_MAX_PUSH_HZ, i.e.
        60-480 Hz) although medium/slow/BPM data only change every 25-1000 ms. Comparing
        versions lets each tier's mappings run once per actual analysis update.
        """
        if tier == "bpm_beat":
            if not frame.bpm_estimates and not frame.bpm_consensus:
                return None
            consensus = frame.bpm_consensus
            return (
                (consensus.bpm, consensus.confidence) if consensus else None,
                tuple(sorted((name, est.bpm, est.confidence) for name, est in frame.bpm_estimates.items())),
            )
        features = getattr(frame, tier)
        if features is None:
            return None
        return getattr(features, "timestamp_s", None) or id(features)

    def _tier_changed(self, frame: AudioAnalysisFrame, tier: str) -> bool:
        version = self._tier_version(frame, tier)
        if version is None or self._tier_versions.get(tier) == version:
            return False
        self._tier_versions[tier] = version
        return True

    async def process_frame(self, frame: AudioAnalysisFrame) -> List[MIDIEvent]:
        """
        Process an incoming audio analysis frame.

        Each tier's triggers are evaluated only when that tier carries new data.

        Args:
            frame: AudioAnalysisFrame from API

        Returns:
            List of generated MIDI events
        """
        self.last_frame = frame
        self.frames_processed += 1
        self.transition(StateMachineState.PROCESSING)

        events: List[MIDIEvent] = []

        for tier in self.TIERS:
            triggers = self._tier_triggers[tier]
            if triggers and self._tier_changed(frame, tier):
                self.tier_evaluations += 1
                events.extend(self._process_tier_triggers(frame, triggers))

        # Track key changes and send hue MIDI messages (independent of slow triggers)
        if frame.slow and frame.slow.detected_key and frame.slow.detected_key != self.last_key:
            self.last_key = frame.slow.detected_key
            tonality = self.get_tonality(self.last_key)
            if tonality:
                new_hue = self.rgb_to_hue(tonality.color)
                hue_event = self._create_hue_event(new_hue)
                if hue_event:
                    events.append(hue_event)
                    self.current_hue = new_hue
                if self.control_bus is not None:
                    self.control_bus.set("key.hue", new_hue, smooth=False)
                logger.info(
                    f"Key changed to {self.last_key}: color={tonality.color}, "
                    f"shape={tonality.shape}, hue={new_hue:.3f}"
                )

        if self.random_effect_manager:
            events.extend(self.random_effect_manager.update_from_frame(frame))

        if events:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"Generated {len(events)} MIDI events")
            midi_events = []
            for event in events:
                if isinstance(event, ControlEvent):
                    if self.control_bus is not None:
                        self.control_bus.set(event.name, event.value)
                else:
                    midi_events.append(event)
            self.midi_generator.send_events(midi_events)
            if self.on_event_callback:
                self.on_event_callback(events)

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
        events = MIDIMapper.create_midi_events(frame, triggers)
        return events

    def get_tonality(self, key: str) -> Optional[Tonality]:
        """Tonality for a key: configured overrides first, then the built-in map."""
        return self.tonalities.get(key) or TonalityMapper.get_tonality(key)

    def get_current_tonality(self):
        """Get current detected tonality information."""
        if not self.last_frame or not self.last_frame.slow:
            return None

        key = self.last_frame.slow.detected_key
        if not key:
            return None

        return self.get_tonality(key)

    def get_frame_stats(self) -> Dict[str, Any]:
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
        self._tier_versions.clear()
        if self.control_bus is not None:
            self.control_bus.reset()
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
