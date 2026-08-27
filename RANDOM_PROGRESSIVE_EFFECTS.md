# Random Progressive Effects System

## Overview

The Random Progressive Effects system allows for automatic, probabilistic triggering of visual effects (bleach, solarize, half_tone) at musical bar boundaries. Each triggered effect:

- **Starts at a bar boundary** - Synced to musical time
- **Lasts 8, 16, or 32 beats** - Randomly chosen duration
- **Transitions smoothly** - MIDI values transition: min (0) → max (127) → min (0)
- **Sends periodic MIDI messages** - One CC message per beat during the effect

## Progressive Effects

Three effects are currently supported as "progressive" (designed for slow, sweeping transitions):

| Effect | Channel | MIDI Code | Description |
|--------|---------|-----------|-------------|
| **bleach** | 0 | 12 | Bleaches colors/desaturates image |
| **solarize** | 0 | 11 | Inverts colors creating a solarized effect |
| **half_tone** | 0 | 17 | Applies halftone dithering pattern |

## Architecture

### Components

1. **RandomProgressiveEffectManager** (`src/random_progressive_effects.py`)
   - Core engine for random effect scheduling
   - Tracks current beat position
   - Detects bar boundaries
   - Generates random effect triggers
   - Calculates MIDI value transitions
   - Returns MIDI events to send

2. **AudioAnalysisStateMachine** (`src/state_machine.py`)
   - Integrated RandomProgressiveEffectManager (optional)
   - Processes each audio frame
   - Calls manager to get random effect events
   - Combines random effects with regular MIDI events

3. **Configuration** (`visual_effects_configs/progressive.py`)
   - `RANDOM_EFFECTS_TRIGGER_FREQUENCY`: Probability per bar (0.0-1.0)
   - `PROGRESSIVE_EFFECTS`: Dict of ProgressiveEffect definitions
   - `BEATS_PER_BAR`: Musical bar length (default 4)

## Configuration

### Basic Setup

**File:** `visual_effects_configs/progressive.py`

```python
# 25% chance of effect triggering at each bar boundary
# = average 1 effect every 4 bars
RANDOM_EFFECTS_TRIGGER_FREQUENCY = 0.25

# Define which effects are progressive and their MIDI ranges
PROGRESSIVE_EFFECTS = {
    "bleach": ProgressiveEffect(
        effect_type=ProgressiveEffectType.BLEACH,
        channel=0,
        min_value=0,      # Effect off
        max_value=127,    # Effect fully on
    ),
    "solarize": ProgressiveEffect(...),
    "half_tone": ProgressiveEffect(...),
}

BEATS_PER_BAR = 4
```

### Adjusting Trigger Frequency

The frequency value controls how often effects trigger:

- **0.0**: Never trigger (disabled)
- **0.1**: 10% chance per bar ≈ 1 effect every 10 bars
- **0.25**: 25% chance per bar ≈ 1 effect every 4 bars
- **0.5**: 50% chance per bar ≈ 1 effect every 2 bars
- **1.0**: Always trigger at every bar

## Usage in Code

### Integration with State Machine

```python
from src.random_progressive_effects import RandomProgressiveEffectManager, ProgressiveEffect
from visual_effects_configs.progressive import (
    PROGRESSIVE_EFFECTS,
    RANDOM_EFFECTS_TRIGGER_FREQUENCY,
    BEATS_PER_BAR,
)

# Create the manager
random_effects_mgr = RandomProgressiveEffectManager(
    progressive_effects=PROGRESSIVE_EFFECTS,
    trigger_frequency=RANDOM_EFFECTS_TRIGGER_FREQUENCY,
    beats_per_bar=BEATS_PER_BAR,
)

# Pass to state machine
state_machine = AudioAnalysisStateMachine(
    midi_generator=midi_gen,
    triggers_config=triggers,
    random_effect_manager=random_effects_mgr,  # Optional
)

# State machine now automatically processes random effects with each frame
```

### Runtime Control

```python
# Change trigger frequency at runtime
state_machine.set_random_effects_frequency(0.5)  # 50% per bar

# Get current state information
random_state = state_machine.get_random_effects_state()
print(f"Active effects: {random_state['active_effects_count']}")
print(f"Current beat: {random_state['current_beat']}")
```

## How It Works

### Event Lifecycle

1. **Frame arrives** with audio analysis data including BPM consensus
2. **RandomProgressiveEffectManager.update_from_frame()** is called
3. **BPM extracted** and beat timing calculated
4. **Bar boundary checked** - if crossed:
   - Random roll: does trigger fire? (based on frequency)
   - If yes: pick random effect (bleach/solarize/half_tone)
   - Pick random duration (8/16/32 beats)
   - Calculate transition schedule
5. **MIDI events generated** for active effects:
   - One CC message per beat
   - Value progresses: 0 → 127 → 0
6. **Events returned** to state machine
7. **State machine sends** all MIDI events (regular + random)

### Transition Calculation

For an effect with duration D beats:
- First half (0 to D/2): ramp from min (0) to max (127)
- Second half (D/2 to D): ramp from max (127) to min (0)
- Linear interpolation between points

**Example:** 16-beat effect
```
Beat:  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16
Value: 0  8 16 24 32 40 48 56 64 80 96 112 127 112 96 80 64
       └─────────── Rising ──────────┘ └────── Falling ──────┘
```

## MIDI Details

- **Message Type**: Control Change (CC)
- **Controller**: CC#1 (Mod Wheel equivalent)
- **Values**: 0-127 (0 = min effect, 127 = max effect)
- **Channel**: 0 (configurable per effect)
- **Frequency**: Once per beat during active effect

## State Monitoring

Access random effects state for debugging/monitoring:

```python
state = state_machine.get_random_effects_state()

# Returns dict with:
{
    "current_beat": 42.5,
    "current_bar": 10,
    "active_effects_count": 1,
    "trigger_frequency": 0.25,
    "bpm": 120.0,
    "active_effects": [
        {
            "effect": "bleach",
            "start_beat": 40,
            "duration_beats": 16,
        }
    ]
}
```

## Customization

### Adding New Progressive Effects

1. Define in `src/available_moshpro_effects.py`:
   ```python
   NEW_EFFECT = [
       MoshProEffect(effect_name="new effect", channel=0, midi_code=30),
   ]
   ```

2. Add to `PROGRESSIVE_EFFECTS_LIST`:
   ```python
   PROGRESSIVE_EFFECTS_LIST = [
       BLEACH[0],
       SOLARIZE[0],
       HALF_TONE[0],
       NEW_EFFECT[0],  # Added
   ]
   ```

3. Add to config in `visual_effects_configs/progressive.py`:
   ```python
   PROGRESSIVE_EFFECTS = {
       "bleach": ProgressiveEffect(...),
       "new_effect": ProgressiveEffect(
           effect_type=ProgressiveEffectType.NEW_EFFECT,
           channel=0,
           min_value=0,
           max_value=127,
       ),
   }
   ```

### Custom Duration Distributions

Edit `src/random_progressive_effects.py`, method `_trigger_random_effect()`:

```python
# Current: random.choice([8, 16, 32])
# Weighted distribution example:
duration_beats = random.choices(
    [8, 16, 32],
    weights=[0.5, 0.3, 0.2],  # 50% 8-beat, 30% 16-beat, 20% 32-beat
    k=1
)[0]
```

### Synchronization to Musical Events

The system uses BPM consensus for timing. To get better bar alignment:
- Ensure BPM detection is accurate
- Monitor `current_beat` and `current_bar` values
- Optionally provide external beat/bar signals via new methods

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Effects never trigger | Check `RANDOM_EFFECTS_TRIGGER_FREQUENCY` > 0 |
| Effects trigger too often | Lower `RANDOM_EFFECTS_TRIGGER_FREQUENCY` |
| Effects not at bar boundaries | Verify BPM detection accuracy |
| MIDI values not smooth | Increase number of transition points (edit `_calculate_transition_schedule()`) |
| Effects unsynchronized with music | Check `beats_per_bar` matches actual time signature |

## Performance Considerations

- **Minimal overhead**: One random check per bar (typically 4+ second intervals)
- **Memory**: ~400 bytes per active effect
- **CPU**: <1% for state tracking, MIDI message generation scales linearly with active effects
- **Typical usage**: 0-2 active effects at once

## Related Files

- `src/random_progressive_effects.py` - Core implementation
- `src/state_machine.py` - Integration point
- `visual_effects_configs/progressive.py` - Configuration
- `src/available_moshpro_effects.py` - Effect definitions
