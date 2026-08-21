"""
Example: Integrating MIDI Effect State Machine with Visual Effects Config

This shows how to use the MIDIEffectStateManager with audio data mappings
to create smooth MIDI value transitions for effects.

## Setup Flow:

1. In main.py, AudioToMIDIApp creates effect_state_manager
2. When audio frames are processed, state_machine.py should call:
   effect_state_manager.update_audio_value(...)
3. The manager automatically sends smooth MIDI CC messages

## Example for Fast Features (onset detection):

```python
from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import ONSET_STRENGTH_EFFECTS

# In fast.py visual effects config:
MAPPINGS = [
    # Onset strength controls visual intensity
    # Smooth transitions from 0 to max over ~2 seconds
    AudioDataMapping(
        analysis_field="fast.onset_strength",
        possible_effects=[
            EffectMapping(
                min_value=0.0,      # Minimum onset strength
                max_value=1.0,      # Maximum onset strength
                effect=ONSET_STRENGTH_EFFECTS,
                randomness=0.05,    # 5% variation per effect
            ),
        ],
    ),
]
```

## Example for Medium Features (energy):

```python
from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import SPECTRAL_BASS_EFFECTS, SPECTRAL_MID_EFFECTS, SPECTRAL_HIGH_EFFECTS

# In medium.py:
MAPPINGS = [
    # Bass energy controls bass-related effects
    AudioDataMapping(
        analysis_field="medium.bass_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_BASS_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    # Mid range energy
    AudioDataMapping(
        analysis_field="medium.mid_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_MID_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    # High frequency energy
    AudioDataMapping(
        analysis_field="medium.high_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_HIGH_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
]
```

## Example for BPM (with multiple effects and ranges):

```python
from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import (
    BPM_VALUE_EFFECTS,
    TEMPO_SYNC_EFFECTS,
    WOBBLE,
)

# In bpm_beat.py:
MAPPINGS = [
    # BPM value controls multiple effects differently
    AudioDataMapping(
        analysis_field="bpm_consensus.bpm",
        possible_effects=[
            # Slow BPM range (60-125 BPM)
            EffectMapping(
                min_value=60.0,
                max_value=125.0,
                effect=BPM_VALUE_EFFECTS,
                randomness=0.02,
            ),
            # Medium tempo for wobble (80-160 BPM)
            EffectMapping(
                min_value=80.0,
                max_value=160.0,
                effect=WOBBLE,
                randomness=0.03,
            ),
            # Fast BPM range (120-200 BPM) - triggers tempo sync
            EffectMapping(
                min_value=120.0,
                max_value=200.0,
                effect=TEMPO_SYNC_EFFECTS,
                randomness=0.01,  # Less randomness for sync
                threshold=130.0,   # Only trigger if BPM > 130
            ),
        ],
    ),
    # Beat detection triggers
    AudioDataMapping(
        analysis_field="bpm_consensus.beat_detected",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=BEAT_DETECTION_EFFECTS,
                threshold=0.5,  # Boolean threshold
                randomness=0.1,
            ),
        ],
    ),
]
```

## How to integrate into state_machine.py:

```python
# In AudioAnalysisStateMachine.process_frame():

async def process_frame(self, frame: AudioAnalysisFrame) -> List[MIDIEvent]:
    # ... existing code ...
    
    # NEW: Update effect states for smooth transitions
    if hasattr(self, 'effect_state_manager'):
        
        # Process fast features
        if frame.fast:
            if "fast" in self.visual_configs:
                for mapping in self.visual_configs["fast"]:
                    value = getattr(frame.fast, mapping.analysis_field.split('.')[-1], None)
                    if value is not None:
                        self.effect_state_manager.update_audio_value(
                            analysis_field=mapping.analysis_field,
                            audio_value=value,
                            mapping=mapping,
                        )
        
        # Process medium features
        if frame.medium:
            # Similar to fast...
            pass
        
        # Process slow features
        if frame.slow:
            # Similar...
            pass
        
        # Process BPM
        if frame.bpm_estimates:
            # Similar...
            pass
    
    # ... rest of existing code ...
```

## Configuration Tips:

### For Onset/Percussive Effects (responsive):
```python
EffectMapping(
    min_value=0.0,
    max_value=1.0,
    effect=PERCUSSIVE_PEAK_EFFECTS,
    randomness=0.1,  # More variation for organic feel
)
# In midi_effect_config.py:
EFFECT_RAPIDNESS_COEFFICIENTS = {
    "percussive peak": 2.0,  # Fast response
}
```

### For Ambient/Glow Effects (smooth):
```python
EffectMapping(
    min_value=0.0,
    max_value=1.0,
    effect=GLOW,
    randomness=0.02,  # Less variation
)
# In midi_effect_config.py:
EFFECT_RAPIDNESS_COEFFICIENTS = {
    "glow": 0.3,  # Slow, smooth transitions
}
```

### For Beat/Tempo (accurate):
```python
EffectMapping(
    min_value=60.0,
    max_value=200.0,
    effect=TEMPO_SYNC_EFFECTS,
    randomness=0.0,  # No variation for precision
)
# In midi_effect_config.py:
EFFECT_RAPIDNESS_COEFFICIENTS = {
    "tempo sync": 1.0,  # Normal speed
}
```

## Runtime Adjustment Example:

```python
# In main.py or via API:
def adjust_effects_speed(multiplier: float):
    '''Speed up or slow down all effect transitions'''
    app.effect_state_manager.set_rapidness_multiplier(multiplier)

def add_randomness(factor: float):
    '''Add variation to all effects'''
    app.effect_state_manager.set_global_randomness(factor)

# Usage:
adjust_effects_speed(0.5)    # Half speed - more controlled
adjust_effects_speed(2.0)    # Double speed - snappy
add_randomness(0.15)         # Add organic variation
```
"""
