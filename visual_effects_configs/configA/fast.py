"""
Visual effects configuration for configA - Fast features effects.

Fast features are updated at ~10Hz and include:
- onset_strength: 0-1
- is_percussive_peak: bool
- percussive_peak_strength: 0-1
- raw_energy: 0-1

Event-based effects (triggered by EventFeatures):
- rgb_shift: on onset (percussive attack detected)

Note: onset_detected has moved to EventFeatures for event-driven envelope effects.
Envelopes provide pulse/impact responses to discrete events.
"""

from src.effects.available import RGB_SHIFT
from src.types import (AudioDataMapping, EffectMapping, EventEnvelope,
                       MoshProEffect)

# ============================================================================
# Legacy: Map continuous audio data fields to effects (smooth transitions)
# ============================================================================
MAPPINGS = [
    # Example: Control RGB Shift based on raw energy (continuous)
    # Uncomment to use continuous energy-based control alongside events
    # AudioDataMapping(
    #     analysis_field="fast.raw_energy",
    #     possible_effects=[
    #         EffectMapping(
    #             min_value=0.2,
    #             max_value=1.0,
    #             effect=RGB_SHIFT,
    #             randomness=0.05,
    #         ),
    #     ],
    # ),
]

# ============================================================================
# Event-based: Trigger envelope effects on discrete events (onset, beat)
# ============================================================================
EVENT_ENVELOPES = [
    # RGB Shift pulse on onset detection
    # When an onset is detected, RGB_SHIFT sweeps from 0→127→0 over 150ms
    # This creates an "impact" effect synchronized with percussive attacks
    
    # EventEnvelope(
    #     event_type="onset",  # Triggered when onset_detected=True
    #     effect=RGB_SHIFT[0],  # The effect to control (first element from list)
    #     midi_min=0,         # Resting value (no shift)
    #     midi_max=90,       # Peak value (full shift)
    #     duration_ms=40,     # Total duration: 75ms attack + 75ms release
    # ),


]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []
