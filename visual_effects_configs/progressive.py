"""
Random progressive effects configuration.

Configures random triggering of progressive effects (bleach, solarize, half_tone)
that span multiple beats with smooth transitions from min to max to min.

Progressive effects are:
- Triggered at bar boundaries based on probability
- Last for 8, 16, or 32 beats (randomly chosen)
- Transition: min (0) -> max (127) -> min (0) across the duration
- Independent of regular audio-triggered effects
"""

from src.random_progressive_effects import ProgressiveEffect, ProgressiveEffectType

# Trigger frequency for random progressive effects
# Probability (0.0-1.0) that an effect triggers at each bar boundary
# Examples:
#  - 0.0 = never trigger
#  - 0.25 = 25% chance per bar (average 1 effect per 4 bars)
#  - 0.5 = 50% chance per bar (average 1 effect per 2 bars)
#  - 1.0 = always trigger at every bar
RANDOM_EFFECTS_TRIGGER_FREQUENCY = 0.25

# Progressive effects definitions
PROGRESSIVE_EFFECTS = {
    "bleach": ProgressiveEffect(
        effect_type=ProgressiveEffectType.BLEACH,
        channel=0,
        min_value=0,      # Minimum MIDI value (effect off)
        max_value=127,    # Maximum MIDI value (effect fully on)
    ),
    "solarize": ProgressiveEffect(
        effect_type=ProgressiveEffectType.SOLARIZE,
        channel=0,
        min_value=0,
        max_value=127,
    ),
    "half_tone": ProgressiveEffect(
        effect_type=ProgressiveEffectType.HALF_TONE,
        channel=0,
        min_value=0,
        max_value=127,
    ),
}

# Beats per bar (for bar boundary detection)
# Typically 4 (4/4 time signature)
BEATS_PER_BAR = 4
