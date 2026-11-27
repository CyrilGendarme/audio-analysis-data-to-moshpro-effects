"""
configA - medium features (frequency bands, updated every analysis hop).

bass/mid/high_energy are relative to each band's recent peak (0-1), so they
adapt to the track's loudness: good for continuous, responsive control.
Video/light targets only act when that output is enabled.
"""

from src.outputs.targets import LIGHTS, VIDEO
from src.types import AudioDataMapping, EffectMapping

MAPPINGS = [
    # Bass: video wobble + bulge, LED strip fill (VU meter from the centre)
    AudioDataMapping(
        analysis_field="medium.bass_energy",
        possible_effects=[
            EffectMapping(min_value=0.1, max_value=0.9, midi_min=0, midi_max=40, effect=[VIDEO.WOBBLE]),
            EffectMapping(min_value=0.5, max_value=1.0, midi_min=0, midi_max=20, effect=[VIDEO.BULGE]),
            EffectMapping(min_value=0.05, max_value=0.9, midi_min=15, midi_max=127, effect=[LIGHTS.FILL]),
        ],
    ),
    # Mids: hue rotation strength (rotates towards the detected key's colour)
    AudioDataMapping(
        analysis_field="medium.mid_energy",
        possible_effects=[
            EffectMapping(min_value=0.1, max_value=0.9, midi_min=20, midi_max=127, effect=[VIDEO.HUE_AMOUNT]),
        ],
    ),
    # Highs: grain + glow on the video, sparkles on the strip
    AudioDataMapping(
        analysis_field="medium.high_energy",
        possible_effects=[
            EffectMapping(min_value=0.2, max_value=1.0, midi_min=0, midi_max=60, effect=[VIDEO.GRAIN]),
            EffectMapping(min_value=0.3, max_value=1.0, midi_min=0, midi_max=80, effect=[VIDEO.GLOW]),
            EffectMapping(min_value=0.4, max_value=1.0, midi_min=0, midi_max=90, effect=[LIGHTS.SPARKLE]),
        ],
    ),
]

TRIGGERS = []
