"""
Visual effects configuration for configA - Medium features effects.

Medium features are updated at mid-term intervals and include:
- bass_energy: 0-1 (20-250Hz)
- mid_energy: 0-1 (250-4000Hz)
- high_energy: 0-1 (4000-20000Hz)
- bass_energy_delta: change in bass
- overall_energy_delta: change in overall energy

configA: No medium-tier effects mapped (all effects controlled via slow/fast tiers)
"""

from src.types import AudioDataMapping, EffectMapping

# No mappings for configA medium-tier
MAPPINGS = [
]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []
