"""
MIDI Effect State Machine Configuration.

This configuration defines the global parameters for smooth MIDI value transitions:
- Event-based updates: MIDI values are updated immediately when audio data arrives (no polling)
- Rapidness multiplier: Global speed factor for all effects
- Global randomness: Global variation factor applied to all effects

Event-based approach reduces latency by eliminating polling delays. Updates are triggered
when new audio frames are received, ensuring immediate responsiveness.
"""

# Event-based mode: updates are triggered by incoming audio frames
# No polling interval needed - MIDI is sent immediately when audio data arrives
# This reduces latency and CPU usage compared to interval-based polling
EVENT_BASED_UPDATES = True

# Global rapidness multiplier (affects how quickly effects transition)
# With event-based updates, this controls the velocity of change between values
# Higher values = faster transitions to target values
# Lower values = slower, smoother transitions
# Recommended range: 0.1-5.0
# - 0.5 = very smooth, gradual changes
# - 1.0 = normal speed
# - 2.0 = quick changes
RAPIDNESS_MULTIPLIER = 0.01

# Global randomness factor (0.0-1.0)
# Adds random variation to MIDI values for more organic feel
# 0.0 = no randomness, deterministic values
# 1.0 = maximum randomness (±127 MIDI units)
# Recommended range: 0.0-0.2
GLOBAL_RANDOMNESS = 0.05

# Per-effect rapidness coefficients
# These can be set per effect to fine-tune transition speeds
# They are multiplied with RAPIDNESS_MULTIPLIER
# Default: 1.0 (use global multiplier)
EFFECT_RAPIDNESS_COEFFICIENTS = {
    # Example: "wobble": 2.0,  # Wobble transitions twice as fast
    # Example: "glow": 0.5,     # Glow transitions half as fast
}

# Per-effect min/max MIDI value ranges
# Restrict the MIDI value range sent to specific effects
# Default: full range (0-127)
EFFECT_MIDI_RANGES = {
    # Example: "wobble": (20, 120),  # Only send values between 20-120 to wobble
    # Example: "glow": (0, 100),
}
