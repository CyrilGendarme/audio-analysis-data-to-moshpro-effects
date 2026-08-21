"""
MIDI Effect State Machine - Usage Guide and Examples

This module provides smooth, acceleration-based transitions for MIDI values
sent to MoshPro effects, allowing for organic, natural-feeling animations.

## Architecture Overview

The system works as follows:

1. Audio Analysis Frame arrives (e.g., every 50-100ms from API)
2. State machine receives the audio value for a field (e.g., fast.onset_strength = 0.75)
3. Based on the audio data mapping, a TARGET MIDI value is calculated for each effect
4. Every UPDATE_INTERVAL_MS (default 50ms), the state machine:
   - Calculates how quickly to transition toward the target value
   - Based on: rapidness coefficient × global rapidness multiplier
   - Sends one MIDI message to move the value closer to target
   - Applies optional randomness for organic variation
5. This creates smooth, animated transitions instead of jump changes

## Configuration Parameters

### Global Parameters (in main.py or midi_effect_config.py)
- UPDATE_INTERVAL_MS: How often to update (milliseconds)
- RAPIDNESS_MULTIPLIER: Global speed factor (0.1-5.0)
- GLOBAL_RANDOMNESS: Global variation (0.0-1.0)

### Per-Effect Parameters (defined when updating audio values)
- rapidness_coefficient: Speed multiplier for specific effect (default 1.0)
- min_value / max_value: Audio value range mapping
- randomness: Per-effect variation (adds to global randomness)

## Value Mapping Explanation

### Audio Value Range → MIDI Value Range

Example: BPM control for "wobble" effect

Visual Effects Config (configA/bpm_beat.py):
```python
EffectMapping(
    min_value=60.0,      # Incoming BPM range
    max_value=200.0,
    effect=WOBBLE,       # MoshProEffect with midi_code=5
    randomness=0.02,
)
```

When API sends: bpm_consensus.bpm = 130
- Audio value 130 is in range [60-200] ✓
- Normalized: (130-60) / (200-60) = 70/140 = 0.5 = 50%
- MIDI value: 0 + 0.5 × (127-0) = 63.5 ≈ 63
- Goal: Send MIDI CC 5 with value 63

### Current Value → Goal Value Transition

If current MIDI value is 0 and goal is 63:
- Rapidness coefficient: 1.0 (default)
- Rapidness multiplier: 1.0 (global)
- Speed: 1.0 × 1.0 = 1.0 units per tick
- Value range: 63 units
- Ticks needed: 63 / 1.0 = 63 ticks
- With 50ms interval: 63 × 50ms = 3150ms ≈ 3.15 seconds

Example with faster coefficient:
- Rapidness coefficient: 2.0
- Speed: 2.0 × 1.0 = 2.0 units per tick
- Ticks needed: 63 / 2.0 ≈ 32 ticks
- Time: 32 × 50ms ≈ 1.6 seconds (twice as fast)

## Usage Examples

### Example 1: Basic Setup (already in main.py)

```python
from src.midi_effect_state import MIDIEffectStateManager

# In AudioToMIDIApp.__init__:
self.effect_state_manager = MIDIEffectStateManager(self.midi_generator)

# In AudioToMIDIApp.start():
await self.effect_state_manager.start()

# In AudioToMIDIApp.stop():
await self.effect_state_manager.stop()
```

### Example 2: Updating Effect States from Audio Frames

In state_machine.py or your frame processing code:

```python
from src.types import AudioDataMapping

# When processing a frame with BPM data:
if frame.bpm_consensus.bpm:
    mapping = AudioDataMapping(
        analysis_field="bpm_consensus.bpm",
        possible_effects=[
            EffectMapping(
                min_value=60.0,
                max_value=200.0,
                effect=WOBBLE,
                randomness=0.02,
            ),
        ],
    )
    
    self.effect_state_manager.update_audio_value(
        analysis_field="bpm_consensus.bpm",
        audio_value=frame.bpm_consensus.bpm,
        mapping=mapping,
        randomness_factor=0.01,  # Additional randomness
    )
```

### Example 3: Configuring Different Transition Speeds

Slow, smooth transitions (e.g., glow effect):
```python
# In midi_effect_config.py:
EFFECT_RAPIDNESS_COEFFICIENTS = {
    "glow": 0.3,  # Very smooth, 3x slower than normal
}

# OR when updating:
effect_state = manager.get_effect_state("slow.overall_amplitude", 0, 13)
if effect_state:
    effect_state.rapidness_coefficient = 0.3
```

Fast, responsive transitions (e.g., onset effects):
```python
# In midi_effect_config.py:
EFFECT_RAPIDNESS_COEFFICIENTS = {
    "onset detection": 3.0,  # Snappy, 3x faster
}
```

### Example 4: Adjusting Global Speed at Runtime

```python
# Speed up all effects by 2x
effect_state_manager.set_rapidness_multiplier(2.0)

# Slow down all effects by half
effect_state_manager.set_rapidness_multiplier(0.5)

# Add 10% randomness to all values
effect_state_manager.set_global_randomness(0.1)

# Change update frequency to 100ms (less responsive, less CPU)
effect_state_manager.set_update_interval(100)
```

### Example 5: Monitoring Effect States

```python
# Get state of a specific effect
state = effect_state_manager.get_effect_state("fast.onset_strength", 0, 33)
if state:
    print(f"Current: {state.current_value}, Goal: {state.goal_value}")
    print(f"Ticks until next send: {state.ticks_until_next_send}")

# Get all states for debugging
all_states = effect_state_manager.get_all_states()
print(all_states)
```

### Example 6: Multiple Effects from One Audio Field

One audio field can control multiple effects with different ranges:

```python
mapping = AudioDataMapping(
    analysis_field="slow.overall_amplitude",
    possible_effects=[
        EffectMapping(
            min_value=0.0,
            max_value=1.0,
            effect=GLOW,
            randomness=0.02,
        ),
        EffectMapping(
            min_value=0.3,  # Different range
            max_value=1.0,
            effect=BLEACH,
            randomness=0.05,
        ),
        EffectMapping(
            min_value=0.7,  # Only triggers for high amplitude
            max_value=1.0,
            effect=HARD_GLITCH,
            randomness=0.15,
        ),
    ],
)

manager.update_audio_value("slow.overall_amplitude", 0.8, mapping)
# Results:
# - GLOW: affected (0.8 in [0-1]) → ~102 MIDI value
# - BLEACH: affected (0.8 in [0.3-1]) → ~89 MIDI value
# - HARD_GLITCH: affected (0.8 in [0.7-1]) → ~51 MIDI value
```

## Performance Considerations

1. **Update Interval**: 
   - 20ms = Very responsive, 50x per second updates
   - 50ms = Good balance (default)
   - 100ms = Smooth but less responsive
   - 200ms = Might cause noticeable jitter with fast changes

2. **Rapidness Multiplier**:
   - Effects with high coefficients consume CPU due to more frequent MIDI sends
   - Rapid changes = more MIDI messages per second

3. **Audio Fields**:
   - Each audio field tracks its own effects
   - More audio fields = more memory, but parallelizable

## Integration with Existing State Machine

The MIDIEffectStateManager works alongside the existing AudioAnalysisStateMachine:

1. Old state machine: Processes frames, generates immediate MIDI events (note on/off)
2. New effect state manager: Handles continuous CC (control change) value transitions

Both can operate independently or complementarily.

## Troubleshooting

### Effects not transitioning smoothly:
1. Check UPDATE_INTERVAL_MS (too large = choppy)
2. Check RAPIDNESS_MULTIPLIER (might be too high or too low)
3. Check if MIDI is connected: `midi_generator.is_connected`

### Effects changing too fast/slow:
1. Adjust RAPIDNESS_MULTIPLIER for all effects
2. Or adjust individual effect_rapidness_coefficient
3. Or increase/decrease UPDATE_INTERVAL_MS

### Randomness not working:
1. Check GLOBAL_RANDOMNESS and effect randomness_factor values
2. Randomness = 0.0 means no variation applied
3. Increase to 0.05-0.2 for subtle variation

### CPU usage too high:
1. Increase UPDATE_INTERVAL_MS (e.g., 50ms → 100ms)
2. Reduce number of audio fields being tracked
3. Lower rapidness coefficients (less frequent MIDI sends)
"""
