# MIDI Value Smoothing

## Overview

MIDI value smoothing eliminates sharp, jarring transitions between MIDI control change (CC) values. Instead of jumping directly from one value to another, the system gradually ramps through intermediate values, creating smooth, natural transitions.

## How It Works

When a MIDI CC value changes between audio frames:

1. **Previous Value**: The system tracks the last sent MIDI value for each CC/channel combination
2. **Interpolation**: New values are interpolated across multiple steps
3. **Gradual Send**: Intermediate MIDI messages are sent with small delays between them
4. **Result**: Smooth ramps instead of sharp jumps

### Example

Without smoothing (current behavior):
```
Frame 1: Send CC 1 = 20
Frame 2: Send CC 1 = 80  ← Sharp jump!
```

With smoothing (4 steps):
```
Frame 1: Send CC 1 = 20
Frame 2: 
  - Send CC 1 = 35  (interpolated step 1)
  - Send CC 1 = 50  (interpolated step 2)
  - Send CC 1 = 65  (interpolated step 3)
  - Send CC 1 = 80  (interpolated step 4)
  - Each step has a 10ms delay → total ~40ms smooth transition
```

## Configuration

### In Code

Initialize the app with smoothing parameters:

```python
app = AudioToMIDIApp(
    effects_config="configA",
    midi_smoothing_steps=4,      # Number of interpolation steps (0 = disabled)
    midi_smoothing_delay=0.01,   # Delay between steps in seconds (10ms default)
)
```

### Parameters

- **`midi_smoothing_steps`** (default: 4)
  - Number of interpolation steps for smooth transitions
  - **0**: Disables smoothing (original sharp behavior)
  - **1-3**: Minimal smoothing, faster transitions
  - **4-6**: Recommended for most effects (smooth but responsive)
  - **7-10**: Very smooth but slower, may lag behind audio

- **`midi_smoothing_delay`** (default: 0.01)
  - Delay in seconds between interpolation steps
  - **0.005** (5ms): Faster, more responsive
  - **0.01** (10ms): Balanced (default)
  - **0.02** (20ms): Slower, very smooth but more latency

### Total Transition Time

Total transition time ≈ `smoothing_steps × smoothing_delay`

Examples:
- 4 steps × 10ms = **40ms** (default, imperceptible smoothing)
- 6 steps × 10ms = **60ms** (noticeable smoothing)
- 8 steps × 5ms = **40ms** (same time, higher step resolution)

## Runtime Configuration

Adjust smoothing on the fly:

```python
app.midi_generator.set_smoothing(smoothing_steps=6, smoothing_delay=0.01)
```

## Reset Tracking

If CC values become out of sync with the device, reset the internal tracking:

```python
app.midi_generator.reset_cc_values()
```

## Logging

The system logs smoothing activity:

```
MIDI value smoothing enabled: 4 steps, 10ms delay between steps
📤 MIDI SMOOTH: Control Change | Channel: 0 | CC: 1 | 20 → 80 (4 steps)
```

## Performance Considerations

- **CPU Impact**: Minimal (linear interpolation only)
- **MIDI Traffic**: Increases by factor of `smoothing_steps` (4 steps = 4× more CC messages)
- **Latency**: Adds up to 40ms (with default settings) to MIDI timing
- **Audio Sync**: Consider smoothing speed when syncing with fast audio features

## Recommendations

For smooth visual effects with good responsiveness:
- **Start with**: `smoothing_steps=4, smoothing_delay=0.01` (40ms transitions)
- **For faster effects**: Reduce to `smoothing_steps=3`
- **For ultra-smooth**: Increase to `smoothing_steps=6-8`
- **For minimal lag**: Reduce `smoothing_delay` to 0.005

## Troubleshooting

**Changes still look sharp?**
- Increase `smoothing_steps` to 6 or 8
- Increase `smoothing_delay` to 0.015 or 0.02

**MIDI traffic too high?**
- Reduce `smoothing_steps` to 2 or 3
- Verify device can handle increased CC rate

**Transitions lag behind audio?**
- Reduce `smoothing_delay` to 0.005
- Reduce `smoothing_steps` to 2 or 3

## Technical Details

- **Interpolation**: Linear interpolation between previous and new values
- **Clamping**: All values clamped to MIDI range [0, 127]
- **Channel/CC Tracking**: Each (channel, control) pair tracked independently
- **Value Threshold**: Skip smoothing if value change ≤ 1 MIDI step (imperceptible)
