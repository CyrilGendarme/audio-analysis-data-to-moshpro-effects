"""
Visual effects configuration for configA - BPM beat effects.

BPM features include:
- bpm_consensus.bpm: float or null (estimated BPM from consensus)
- bpm_consensus.confidence: 0-1 (confidence in BPM estimate)
- Individual method estimates in bpm_estimates dict

configA: No BPM-based effects mapped
"""

from src.types import AudioDataMapping, EffectMapping

# No mappings for configA BPM-tier
MAPPINGS = []

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []
