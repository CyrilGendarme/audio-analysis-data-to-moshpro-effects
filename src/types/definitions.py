"""Data structures for audio analysis and MIDI output."""

from dataclasses import dataclass, field, fields
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple


class AnalysisTier(Enum):
    """Analysis tier types."""
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"
    BPM = "bpm_estimates"
    EVENTS = "events"


@dataclass
class EventFeatures:
    """Event-driven features that trigger instant actions (e.g., onsets, beats).
    
    These are discrete events that should trigger envelope/pulse effects:
    - onset_detected: Triggered on percussive attack
    - beat_detected: Triggered on detected beat
    
    Each event can control effects via envelopes that sweep from min→max→min
    over a configured duration, creating pulse/impact effects.
    """
    timestamp_s: float
    onset_detected: bool  # Event: percussive onset detected
    beat_detected: bool   # Event: musical beat detected


def _from_api_dict(cls, data: Dict[str, Any]):
    """Build a dataclass from an API dict, ignoring keys this client doesn't know.

    The analysis API adds fields over time; unknown keys must not break parsing.
    """
    known = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class FastFeatures:
    """Fast analysis features (updated every ~6ms hop, pushed at up to API_MAX_PUSH_HZ).

    onset_detected / beat_detected / is_percussive_peak are true for a single hop only,
    so a pushed frame usually misses them: compare onset_count / kick_count / beat_count
    between frames to detect events (see AudioToMIDIApp._on_frame_received).
    """
    timestamp_s: float
    onset_strength: float  # 0-1
    is_percussive_peak: bool
    percussive_peak_strength: float  # 0-1, jumps on each kick then decays (~100 ms)
    raw_energy: float  # 0-1
    onset_detected: Optional[bool] = None
    beat_detected: Optional[bool] = None
    # Beat tracking (phase-locked to the consensus tempo when available)
    beat_phase: float = 0.0  # 0 at a beat, rising towards 1 just before the next
    beat_confidence: float = 0.0  # 0-1 lock quality of the beat tracker
    tempo_bpm: Optional[float] = None  # Tempo the tracker is currently using
    predicted_next_beat_s: Optional[float] = None  # Stream time of the next beat
    predicted_next_beat_unix_s: Optional[float] = None  # Wall-clock time of the next beat
    audio_age_s: float = 0.0  # Age of the analyzed audio (capture + analysis)
    # Running totals since the pipeline started (None when the API doesn't send them)
    onset_count: Optional[int] = None
    kick_count: Optional[int] = None
    beat_count: Optional[int] = None


@dataclass
class MediumFeatures:
    """Medium-term analysis features (relative to each band's recent peak)."""
    timestamp_s: float
    bass_energy: float  # 0-1, 20-250Hz
    mid_energy: float  # 0-1, 250-4000Hz
    high_energy: float  # 0-1, 4000-20000Hz
    bass_energy_delta: float
    overall_energy_delta: float
    custom_energy: float = 0.0  # 0-1, user-selected band in the analysis GUI (0 when none)
    custom_band_hz: Optional[Tuple[float, float]] = None  # [low, high] Hz, or None


@dataclass
class SlowFeatures:
    """Slow analysis features (long-term context)."""
    timestamp_s: float
    overall_amplitude: float
    rms: float
    peak: float
    bass_energy: float
    mid_energy: float
    high_energy: float
    spectral_density_low: float
    spectral_density_mid: float
    spectral_density_high: float
    detected_key: Optional[str]
    key_confidence: float
    beat_confidence: float
    estimated_bpm: Optional[float]
    beat_stability: float
    average_energy: float
    energy_variance: float
    energy_trend: float
    band_bass_envelope: Optional[List[float]] = None
    band_mid_envelope: Optional[List[float]] = None
    band_high_envelope: Optional[List[float]] = None
    onset_detected: Optional[bool] = None  # Any onset in the ~2s dynamics window (not an event)
    beat_detected: Optional[bool] = None  # Any beat in the ~2s dynamics window (not an event)


@dataclass
class BPMEstimate:
    """Single BPM estimate from a detection method."""
    method: str
    bpm: Optional[float]
    confidence: float  # 0-1
    available: bool
    error: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BPMConsensus:
    """Consensus BPM across all methods."""
    bpm: Optional[float]
    confidence: float  # 0-1


@dataclass
class AudioAnalysisFrame:
    """Complete audio analysis frame from the API."""
    events: Optional[EventFeatures] = None  # Event-driven triggers (onsets, beats)
    fast: Optional[FastFeatures] = None
    medium: Optional[MediumFeatures] = None
    slow: Optional[SlowFeatures] = None
    bpm_estimates: Dict[str, BPMEstimate] = field(default_factory=dict)
    bpm_consensus: Optional[BPMConsensus] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AudioAnalysisFrame":
        """Parse frame from API response."""
        # The API sends no "events" group; events are derived from fast.*_count
        events = None
        if data.get("events"):
            events = _from_api_dict(EventFeatures, data["events"])

        fast = None
        if data.get("fast"):
            fast = _from_api_dict(FastFeatures, data["fast"])

        medium = None
        if data.get("medium"):
            medium = _from_api_dict(MediumFeatures, data["medium"])

        slow = None
        if data.get("slow"):
            slow = _from_api_dict(SlowFeatures, data["slow"])

        bpm_estimates = {}
        if data.get("bpm_estimates"):
            for method, est in data["bpm_estimates"].items():
                bpm_estimates[method] = _from_api_dict(BPMEstimate, est)

        bpm_consensus = None
        if data.get("bpm_consensus"):
            bpm_consensus = _from_api_dict(BPMConsensus, data["bpm_consensus"])

        return cls(
            events=events,
            fast=fast,
            medium=medium,
            slow=slow,
            bpm_estimates=bpm_estimates,
            bpm_consensus=bpm_consensus
        )


@dataclass
class EventEnvelope:
    """Configuration for event-triggered envelope effects.
    
    When an event occurs (onset_detected or beat_detected), the associated
    effect sweeps from midi_min → midi_max → midi_min over the specified
    duration, creating a pulse or impact effect.
    
    Example:
        EventEnvelope(
            event_type="onset",  # "onset" or "beat"
            effect=MoshProEffect(effect_name="Impact", channel=2, midi_code=50),
            midi_min=0,       # Resting MIDI value
            midi_max=127,     # Peak MIDI value
            duration_ms=200,  # Total time: 0→127→0
        )
    
    With duration_ms=200:
    - 0-100ms: ramp from midi_min to midi_max
    - 100-200ms: ramp from midi_max back to midi_min
    """
    event_type: str  # "onset" or "beat"
    effect: 'MoshProEffect | ControlTarget'  # Effect to control
    midi_min: int = 0        # Resting MIDI value (0-127)
    midi_max: int = 127      # Peak MIDI value (0-127)
    duration_ms: float = 100  # Total envelope duration in milliseconds


@dataclass(frozen=True)
class ControlTarget:
    """A named parameter of a non-MIDI output (video effect, light), e.g. "video.wobble".

    Usable anywhere a MoshProEffect is (EffectMapping.effect, EventEnvelope.effect).
    The mapped 0-127 value is published on the control bus as 0-1.
    Ready-made targets: ``from src.outputs.targets import VIDEO, LIGHTS``.
    """
    name: str

    @property
    def effect_name(self) -> str:  # Same attribute as MoshProEffect, for logs and GUIs
        return self.name


@dataclass
class ControlEvent:
    """A value for a ControlTarget (0-1), produced alongside MIDI events."""
    name: str
    value: float


@dataclass
class MIDIEvent:
    """MIDI event to be sent."""
    channel: int  # 0-15
    note: Optional[int] = None  # 0-127
    velocity: int = 64  # 0-127
    control: Optional[int] = None  # CC number (0-119)
    control_value: int = 0  # 0-127
    duration_ms: Optional[int] = None  # For note on/off pairs


@dataclass
class Tonality:
    """Tonality with associated color and shape."""
    name: str  # e.g., "C", "C#", "D", etc.
    color: tuple  # RGB (0-255, 0-255, 0-255)
    shape: str  # e.g., "circle", "triangle", "square"
    wheel_position: int  # 0-11 on circle of fifths


@dataclass
class MoshProEffect:
    """
    Represents a MoshPro visual effect.
    
    Layer 1 of the architecture: MoshPro Effects
    A MoshPro effect is uniquely identified by its name and MIDI channel.
    The MoshPro app recognizes effects by the MIDI messages received on specific channels.
    """
    effect_name: str  # e.g., "ColorShift", "Rotation", "Opacity"
    channel: int  # MIDI channel (0-15) - groups related effects in MoshPro
    midi_code: Optional[int] = None  # MIDI note or CC code (optional reference)


@dataclass
class EffectMapping:
    """
    Maps an audio data value range to one or more MoshPro effects.
    
    Allows different audio value ranges to control the same effect differently,
    or multiple effects with individual value interpretations.
    
    Example:
        EffectMapping(
            min_value=0.5,      # Audio value 0.5 maps to...
            max_value=1.0,      # Audio value 1.0 maps to...
            midi_min=64,        # MIDI value 64
            midi_max=127,       # MIDI value 127
            effect=[...],       # These effects
            randomness=0.02,    # With 2% randomness
        )
    
    This creates a mapping where:
    - Audio 0.5 → MIDI 64
    - Audio 0.75 → MIDI 96 (middle)
    - Audio 1.0 → MIDI 127
    - Audio < 0.5 → MIDI 64 (clamped to min)
    - Audio > 1.0 → MIDI 127 (clamped to max)
    """
    min_value: float  # Minimum value of audio analysis field
    max_value: float  # Maximum value of audio analysis field
    effect: Sequence['MoshProEffect | ControlTarget']  # Effects controlled by this range
    randomness: float = 0.0  # Adds variation (0-1)
    threshold: Optional[float] = None  # Optional: for trigger-style effects
    midi_min: int = 0  # Minimum MIDI output value (0-127). Default 0.
    midi_max: int = 127  # Maximum MIDI output value (0-127). Default 127.


@dataclass
class AudioDataMapping:
    """
    Maps a websocket-received audio analysis field to MoshPro effects with per-effect ranges.
    
    Layer 2.5 of the architecture: Audio Data to Effects Mapping
    Defines which MoshPro effects can be controlled by a specific audio analysis field,
    with individual value ranges for each effect mapping.
    
    Architecture flow:
    1. Audio analysis generates a value (e.g., fast.onset_strength = 0.85)
    2. This mapping specifies effect groups that can use this data with different ranges
    3. For each matching range, the value is mapped from [min_value, max_value] to [0, 127] MIDI
    4. The mapped MIDI value is sent to each effect in that mapping
    
    Example:
        AudioDataMapping(
            analysis_field="bpm_consensus.bpm",
            possible_effects=[
                EffectMapping(
                    min_value=60.0,
                    max_value=125.0,
                    effect=[MoshProEffect(effect_name="Tempo", channel=0, midi_code=12)],
                    randomness=0.02,
                ),
                EffectMapping(
                    min_value=80.0,
                    max_value=160.0,
                    effect=[MoshProEffect(effect_name="Rotation", channel=1, midi_code=13)],
                    randomness=0.01,
                    threshold=100.0,
                ),
            ]
        )
    
    This means:
    - When bpm_consensus.bpm comes in:
    - If in range [60-125]: controls Tempo with 0.02 randomness
    - If in range [80-160] and > 100: controls Rotation with 0.01 randomness
    - Multiple ranges can trigger simultaneously for the same audio field
    """
    analysis_field: str  # e.g., "fast.onset_strength", "slow.estimated_bpm"
    possible_effects: List[EffectMapping]  # List of per-effect mappings with individual ranges


@dataclass
class EventTrigger:
    """
    Configuration for triggering MIDI events (LEGACY - use AudioDataMapping instead).
    
    Legacy implementation that combines Layer 1 (MoshProEffect) and Layer 2.5 (AudioDataMapping).
    
    For new code, prefer:
    - AudioDataMapping: For configuring audio data to effects mappings
    - MoshProEffect: For representing the actual MoshPro effect
    
    This type is kept for backward compatibility with existing configs.
    """
    event_name: str
    analysis_field: str  # e.g., "fast.onset_strength", "slow.estimated_bpm"
    midi_code: int  # MIDI note or CC
    min_value: float
    max_value: float
    threshold: Optional[float] = None  # For boolean triggers
    randomness: float = 0.0  # 0-1, adds randomness to calculated value
    channel: int = 0
    
    def get_moshpro_effect(self) -> MoshProEffect:
        """
        Extract the target MoshPro effect from this trigger.
        
        Returns:
            MoshProEffect: The MoshPro effect this trigger controls
        """
        return MoshProEffect(
            effect_name=self.event_name,
            channel=self.channel,
            midi_code=self.midi_code,
        )
    
    def to_audio_data_mapping(self) -> AudioDataMapping:
        """
        Convert legacy EventTrigger to new AudioDataMapping format.
        
        Returns:
            AudioDataMapping: Modern mapping structure
        """
        return AudioDataMapping(
            analysis_field=self.analysis_field,
            possible_effects=[
                EffectMapping(
                    min_value=self.min_value,
                    max_value=self.max_value,
                    effect=[self.get_moshpro_effect()],
                    threshold=self.threshold,
                    randomness=self.randomness,
                )
            ],
        )
