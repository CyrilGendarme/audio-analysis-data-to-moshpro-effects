"""
configA - fast features (updated every analysis hop, a few ms).

Hits and pulses belong here: they react without the smoothing delay of the
slow tier. Video/light targets only act when that output is enabled
(VIDEO_ENABLED / LIGHTS_HOST); MoshPro is unaffected by them.
"""

from src.effects.available import RGB_SHIFT
from src.outputs.targets import LIGHTS, VIDEO
from src.types import AudioDataMapping, EffectMapping, EventEnvelope

MAPPINGS = [
    # Kicks flash the video a little (percussive_peak_strength jumps on a kick, decays ~100 ms)
    AudioDataMapping(
        analysis_field="fast.percussive_peak_strength",
        possible_effects=[
            EffectMapping(min_value=0.3, max_value=1.0, midi_min=0, midi_max=22, effect=[VIDEO.FLASH]),
        ],
    ),
]

EVENT_ENVELOPES = [
    # Beat: video zoom punch + light strobe
    EventEnvelope(event_type="beat", effect=VIDEO.ZOOM, midi_min=0, midi_max=14, duration_ms=160),
    EventEnvelope(event_type="beat", effect=LIGHTS.STROBE, midi_min=0, midi_max=25, duration_ms=100),
    # Onset: short RGB split on the video
    EventEnvelope(event_type="onset", effect=VIDEO.RGB_SHIFT, midi_min=0, midi_max=50, duration_ms=120),

    # MoshPro example (uncomment): RGB shift pulse on onsets
    # EventEnvelope(event_type="onset", effect=RGB_SHIFT[0], midi_min=0, midi_max=90, duration_ms=40),
]

TRIGGERS = []
