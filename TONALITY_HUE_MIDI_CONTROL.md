# Tonality-Based Hue MIDI Control

## Overview

The `AudioAnalysisStateMachine` now automatically generates and sends MIDI hue values based on detected musical tonality. When the analyzed audio's key changes, the system:

1. **Detects** the new key from slow audio analysis features
2. **Maps** the key to a tonality with a color (via `TonalityMapper`)
3. **Converts** the RGB color to HSV hue value (0-1 range)
4. **Sends** a MIDI CC 26 message to set the hue on MoshPro's HUE_CYCLE effect
5. **Tracks** the current hue value for queries

## How It Works

### RGB to HSV Hue Conversion

The system uses the standard HSV color space conversion:

```python
AudioAnalysisStateMachine.rgb_to_hue((255, 0, 0))  # Red → 0.0 (or 0°)
AudioAnalysisStateMachine.rgb_to_hue((255, 255, 0))  # Yellow → 0.167 (60°)
AudioAnalysisStateMachine.rgb_to_hue((0, 255, 0))  # Green → 0.333 (120°)
AudioAnalysisStateMachine.rgb_to_hue((0, 255, 255))  # Cyan → 0.5 (180°)
AudioAnalysisStateMachine.rgb_to_hue((0, 0, 255))  # Blue → 0.667 (240°)
AudioAnalysisStateMachine.rgb_to_hue((255, 0, 255))  # Magenta → 0.833 (300°)
```

### Key-to-Hue-to-MIDI Flow

```
Detected Key
    ↓
TonalityMapper.get_tonality(key) → Tonality with RGB color
    ↓
rgb_to_hue(color) → Hue value (0-1)
    ↓
_create_hue_event(hue) → MIDIEvent(CC=26, value=0-127)
    ↓
midi_generator.send_events() → MIDI output
    ↓
MoshPro HUE_CYCLE effect receives CC 26 and transitions smoothly
```

## API Usage

### Getting Current Hue

```python
state_machine = AudioAnalysisStateMachine(...)

# After processing frames with key changes:
current_hue = state_machine.get_current_hue()
print(f"Current hue: {current_hue}")  # e.g., 0.333 for green
```

### Direct Hue Conversion

```python
# Convert any RGB color to hue
hue = AudioAnalysisStateMachine.rgb_to_hue((100, 150, 200))  # Blue-ish
print(f"RGB (100, 150, 200) → Hue {hue:.3f}")
```

## MIDI Configuration

| Parameter | Value | Description |
|-----------|-------|-------------|
| **CC Number** | 26 | HUE_CYCLE_HUE effect control |
| **MIDI Channel** | 0 | Default hue control channel |
| **Value Range** | 0-127 | Mapped from hue 0-1 |
| **Transition** | Gradual | MoshPro handles smooth transitions |

### Customizing MIDI Channel

Edit the state machine class constants:

```python
class AudioAnalysisStateMachine:
    HUE_CONTROL_CC = 26
    HUE_CONTROL_CHANNEL = 0  # Change this for different channel
```

## Tonality Configuration

Hue values depend on the colors defined in your tonality configuration:

### From `src/tonality_mapper.py` (Example)

```python
"C": Tonality("C", (255, 0, 0), "circle", 0),    # Red → 0.0
"G": Tonality("G", (255, 127, 0), "pentagon", 1),  # Orange → ~0.067
"D": Tonality("D", (255, 255, 0), "square", 2),  # Yellow → ~0.167
"A": Tonality("A", (0, 255, 0), "triangle", 3),  # Green → ~0.333
"E": Tonality("E", (0, 255, 255), "hexagon", 4),  # Cyan → 0.5
"B": Tonality("B", (0, 0, 255), "star", 5),  # Blue → ~0.667
"F#": Tonality("F#", (127, 0, 255), "diamond", 6),  # Violet → ~0.917
```

Each key's color maps to a unique hue on the color wheel, creating a visual-musical correspondence.

## State Tracking

The state machine tracks:

```python
self.current_hue: Optional[float]  # Current hue value (0-1)
self.last_key: Optional[str]       # Last detected key
```

Both are reset when `state_machine.reset()` is called.

## Logging

The state machine logs key changes and hue updates:

```
Key changed to D: color=(255, 255, 0), shape=square
Tonality hue set to 0.167
```

## Examples

### Example 1: Simple Key Change Processing

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator
from src.audio.tonality_mapper import TonalityMapper

# Setup
midi_gen = MIDIGenerator()
midi_gen.connect()

state_machine = AudioAnalysisStateMachine(
    midi_generator=midi_gen,
    triggers_config={},
)

# When audio key changes from C to D:
# - system detects key change
# - gets Tonality for D: color=(255, 255, 0)
# - converts to hue: 0.167
# - sends CC 26 with value: 21 (rounded(0.167 * 127))
# - MoshPro hue cycles to yellow gradually

current_hue = state_machine.get_current_hue()
print(f"Current hue: {current_hue}")  # 0.167
```

### Example 2: Hue Visualization

```python
from src.audio.state_machine import AudioAnalysisStateMachine

# Create a hue color wheel
hues_by_key = {}
for key_name in ["C", "G", "D", "A", "E", "B", "F#", "C#", 
                 "G#", "D#", "A#", "F", "Cm", "Gm", "Dm", "Am"]:
    from src.audio.tonality_mapper import TonalityMapper
    tonality = TonalityMapper.get_tonality(key_name)
    if tonality:
        hue = AudioAnalysisStateMachine.rgb_to_hue(tonality.color)
        hues_by_key[key_name] = hue

# Print sorted by hue
for key, hue in sorted(hues_by_key.items(), key=lambda x: x[1]):
    print(f"{key:4s} → {hue:.3f} ({hue*360:.0f}°)")
```

### Example 3: Custom Hue Mapping

If you want to customize hue values independently:

```python
# Create a mapping
HUE_BY_KEY = {
    "C": 0.0,      # Red
    "G": 0.067,    # Orange
    "D": 0.167,    # Yellow
    "A": 0.333,    # Green
    "E": 0.5,      # Cyan
    "B": 0.667,    # Blue
    "F#": 0.917,   # Violet
}

# Use with state machine...
new_hue = HUE_BY_KEY.get(detected_key)
if new_hue:
    midi_event = state_machine._create_hue_event(new_hue)
    state_machine.midi_generator.send_event(midi_event)
```

## Integration with MoshPro

The hue messages are sent to **CC 26 (HUE_CYCLE_HUE)** on your configured MIDI output.

Make sure your MoshPro instance has:
- **HUE_CYCLE effect enabled** on your visual layer
- **CC 26 mapped** to the hue parameter
- **Output port** connected to your MIDI input

MoshPro will smoothly transition the hue over time based on its internal settings.

## Troubleshooting

### Hue Not Changing
- Check MIDI connection: `midi_gen.is_connected`
- Verify MoshPro has HUE_CYCLE effect active
- Verify CC 26 is mapped to the hue parameter in MoshPro
- Check logs for "Key changed" messages

### Wrong Hue Values
- Verify tonality colors in `src/tonality_mapper.py`
- Test RGB→Hue conversion:
  ```python
  hue = AudioAnalysisStateMachine.rgb_to_hue((255, 128, 0))
  print(f"Orange hue: {hue}")  # Should be ~0.083
  ```

### Hue Transitions Too Fast/Slow
- Hue transitions are controlled by MoshPro's effect settings
- Not by the state machine (which sends instant CC messages)
- Adjust MoshPro effect speed if needed

## Performance Notes

- RGB to HSV conversion: O(1) - single calculation
- Hue event creation: O(1) - simple CC message
- No per-frame overhead if key doesn't change
- Key change detection: checks string equality (O(1))

## Future Enhancements

Potential improvements:
- Smooth hue transitions within state machine (multiple CC messages)
- Hue interpolation between adjacent tonalities
- Saturation/lightness control based on key confidence
- Custom hue-to-CC mappings per key
- Hue-based effect triggering

## Related Files

- [src/state_machine.py](src/state_machine.py) - Main implementation
- [src/tonality_mapper.py](src/tonality_mapper.py) - Key-to-color mapping
- [src/available_moshpro_effects.py](src/available_moshpro_effects.py) - HUE_CYCLE_HUE definition
- [tonality_configs/config_1.py](tonality_configs/config_1.py) - Example tonality config
