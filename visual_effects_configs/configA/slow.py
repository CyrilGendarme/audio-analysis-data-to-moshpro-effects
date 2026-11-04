"""
Visual effects configuration for configA - Slow features effects.

Audio ranges are calibrated on live values from the analysis API (2026-11-03):

    feature                  observed      mapped range
    overall_amplitude        0.59 - 0.68   0.40 - 0.85
    average_energy           0.15 - 0.20   0.05 - 0.35
    spectral_density_mid     0.02 - 0.20   0.00 - 0.20
    spectral_density_high    0.01 - 0.04   0.00 - 0.03

spectral_density_low/mid/high are shares of the total (they add up to ~1 and
low dominates), so mid and high stay small: a 0-1 range would barely move the
effects. Values outside a range are clamped. If an effect sits at its max all
the time, widen max_value; if it barely moves, narrow the range.
"""

from src.effects.available import (GRAIN, HUE_CYCLE_AMOUNT, POSTERIZE,
                                   RGB_SHIFT, WOBBLE)
from src.outputs.targets import LIGHTS, VIDEO
from src.types import AudioDataMapping, EffectMapping, EventEnvelope

MAPPINGS = [
    # Hue cycle amount follows overall loudness (never below half intensity)
    AudioDataMapping(
        analysis_field="slow.overall_amplitude",
        possible_effects=[
            EffectMapping(
                min_value=0.40,
                max_value=0.85,
                midi_min=64,
                midi_max=127,
                effect=HUE_CYCLE_AMOUNT,
                randomness=0,
            ),
        ],
    ),

    # Wobble follows general intensity
    AudioDataMapping(
        analysis_field="slow.average_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.05,
                max_value=0.35,
                midi_min=20,
                midi_max=89,
                effect=WOBBLE,
                randomness=0,
            ),
        ],
    ),

    # Posterize follows the mid-band share (vocals, instruments)
    AudioDataMapping(
        analysis_field="slow.spectral_density_mid",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=0.20,
                effect=POSTERIZE,
                randomness=0,
            ),
        ],
    ),

    # Grain follows the high-band share (hi-hats, brightness)
    AudioDataMapping(
        analysis_field="slow.spectral_density_high",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=0.03,
                midi_min=0,
                midi_max=70,
                effect=GRAIN,
                randomness=0.02,
            ),
        ],
    ),

    # Loudness also sets the video's animation speed and the LED master brightness
    AudioDataMapping(
        analysis_field="slow.overall_amplitude",
        possible_effects=[
            EffectMapping(min_value=0.40, max_value=0.85, midi_min=20, midi_max=100, effect=[VIDEO.SPEED]),
            EffectMapping(min_value=0.40, max_value=0.85, midi_min=50, midi_max=127, effect=[LIGHTS.INTENSITY]),
        ],
    ),
]

# ============================================================================
# Event-based: pulse an effect on each beat (uncomment to enable)
# ============================================================================
EVENT_ENVELOPES = [
    # EventEnvelope(
    #     event_type="beat",
    #     effect=RGB_SHIFT[0],
    #     midi_min=0,          # Resting value
    #     midi_max=50,         # Peak value
    #     duration_ms=200,     # 100 ms up, 100 ms down
    # ),
]

TRIGGERS = []
