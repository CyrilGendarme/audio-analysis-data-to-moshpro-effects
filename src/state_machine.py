"""State machine for consuming audio analysis frames and generating MIDI."""

import logging
from typing import Callable, Optional, Dict, List
from enum import Enum

from .types import AudioAnalysisFrame, EventTrigger, MIDIEvent
from .midi_mapper import MIDIMapper
from .midi_generator import MIDIGenerator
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

    def __init__(
        self,
        midi_generator: MIDIGenerator,
        triggers_config: Dict[str, List[EventTrigger]],
        on_event_callback: Optional[Callable[[List[MIDIEvent]], None]] = None,
    ):
        """
        Initialize state machine.

        Args:
            midi_generator: MIDI output generator
            triggers_config: Dict mapping tier names to trigger lists
            on_event_callback: Called when MIDI events are generated
        """
        self.midi_generator = midi_generator
        self.triggers_config = triggers_config
        self.on_event_callback = on_event_callback
        self.state = StateMachineState.IDLE
        self.last_frame: Optional[AudioAnalysisFrame] = None
        self.frame_count = 0
        self.last_key: Optional[str] = None
        self.active_notes: Dict[int, int] = {}  # note -> velocity mapping

    def transition(self, new_state: StateMachineState):
        """Transition to new state."""
        if self.state != new_state:
            logger.debug(f"State transition: {self.state.value} -> {new_state.value}")
            self.state = new_state

    async def process_frame(self, frame: AudioAnalysisFrame) -> List[MIDIEvent]:
        """
        Process an incoming audio analysis frame.

        Args:
            frame: AudioAnalysisFrame from API

        Returns:
            List of generated MIDI events
        """
        self.last_frame = frame
        self.frame_count += 1

        # Transition to processing
        self.transition(StateMachineState.PROCESSING)

        # Generate MIDI events from all applicable triggers
        events = []

        # Process fast features
        if frame.fast and "fast" in self.triggers_config:
            fast_events = MIDIMapper.create_midi_events(frame, self.triggers_config["fast"])
            events.extend(fast_events)

        # Process medium features
        if frame.medium and "medium" in self.triggers_config:
            medium_events = MIDIMapper.create_midi_events(frame, self.triggers_config["medium"])
            events.extend(medium_events)

        # Process slow features
        if frame.slow and "slow" in self.triggers_config:
            slow_events = MIDIMapper.create_midi_events(frame, self.triggers_config["slow"])
            events.extend(slow_events)

            # Track key changes
            if frame.slow.detected_key and frame.slow.detected_key != self.last_key:
                self.last_key = frame.slow.detected_key
                tonality = TonalityMapper.get_tonality(self.last_key)
                if tonality:
                    logger.info(
                        f"Key changed to {self.last_key}: color={tonality.color}, "
                        f"shape={tonality.shape}"
                    )

        # Process BPM estimates
        if frame.bpm_estimates and "bpm_beat" in self.triggers_config:
            bpm_events = MIDIMapper.create_midi_events(frame, self.triggers_config["bpm_beat"])
            events.extend(bpm_events)

        # Send all events
        if events:
            logger.info(f"Generated {len(events)} MIDI events")
            self.midi_generator.send_events(events)

            if self.on_event_callback:
                self.on_event_callback(events)

        # Transition to listening
        self.transition(StateMachineState.LISTENING)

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
            "frame_count": self.frame_count,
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
                "high_energy": self.last_frame.high_energy,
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

    def reset(self):
        """Reset state machine."""
        self.transition(StateMachineState.IDLE)
        self.last_frame = None
        self.last_key = None
        self.active_notes = {}
        self.midi_generator.panic()
        logger.info("State machine reset")

    def get_state(self) -> str:
        """Get current state name."""
        return self.state.value
