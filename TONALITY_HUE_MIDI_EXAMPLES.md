# Tonality Hue MIDI Control - Practical Examples

This file contains practical examples of using the tonality-based hue MIDI control system.

## Example 1: Basic Usage in State Machine

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator
from src.audio.tonality_mapper import TonalityMapper
from src.types import AudioAnalysisFrame, SlowFeatures

# Initialize MIDI and state machine
midi_gen = MIDIGenerator()
midi_gen.connect()

state_machine = AudioAnalysisStateMachine(
    midi_generator=midi_gen,
    triggers_config={"slow": []},  # Add your triggers here
)

# Simulate audio frame with key change
frame = AudioAnalysisFrame(
    slow=SlowFeatures(
        timestamp_s=1.0,
        detected_key="D",  # Changed from C to D
        # ... other slow features ...
    )
)

# Process frame - hue MIDI will be automatically sent
events = await state_machine.process_frame(frame)

# Check current hue
current_hue = state_machine.get_current_hue()
print(f"Current hue: {current_hue}")  # Should be ~0.167 for D (yellow)
```

## Example 2: Tracking Hue Changes Over Time

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator

midi_gen = MIDIGenerator()
midi_gen.connect()

state_machine = AudioAnalysisStateMachine(
    midi_generator=midi_gen,
    triggers_config={},
)

# Track key-to-hue mapping
key_hue_map = {}

async def process_audio_frame(frame):
    """Process frame and track hue changes."""
    events = await state_machine.process_frame(frame)
    
    if frame.slow and frame.slow.detected_key:
        key = frame.slow.detected_key
        hue = state_machine.get_current_hue()
        
        if hue is not None:
            key_hue_map[key] = hue
            print(f"Key: {key:4s} → Hue: {hue:.3f} ({hue*360:.0f}°)")
    
    return events

# Use in main loop
# await process_audio_frame(frame)
```

## Example 3: Custom Hue Visualization

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.audio.tonality_mapper import TonalityMapper

def visualize_tonality_wheel():
    """Print all tonality keys and their hues."""
    
    print("Tonality Circle of Fifths - Hue Mapping")
    print("=" * 50)
    print(f"{'Key':<6} {'RGB Color':<20} {'Hue (0-1)':<12} {'Degrees':<8}")
    print("-" * 50)
    
    # All available keys
    all_keys = [
        "C", "G", "D", "A", "E", "B", "F#", "C#", "G#", "D#", "A#", "F",
        "Cm", "Gm", "Dm", "Am", "Em", "Bm", "F#m", "C#m", "G#m", "D#m", "A#m", "Fm"
    ]
    
    hue_data = []
    
    for key in all_keys:
        tonality = TonalityMapper.get_tonality(key)
        if tonality:
            hue = AudioAnalysisStateMachine.rgb_to_hue(tonality.color)
            r, g, b = tonality.color
            hue_data.append((key, (r, g, b), hue))
    
    # Sort by hue for circular visualization
    hue_data.sort(key=lambda x: x[2])
    
    for key, rgb, hue in hue_data:
        r, g, b = rgb
        degrees = hue * 360
        print(f"{key:<6} ({r:3d}, {g:3d}, {b:3d})      {hue:.3f}        {degrees:6.0f}°")

# Run visualization
visualize_tonality_wheel()
```

Output:
```
Tonality Circle of Fifths - Hue Mapping
==================================================
Key    RGB Color            Hue (0-1)    Degrees
--------------------------------------------------
C      (255,   0,   0)      0.000          0°
G      (255, 127,   0)      0.083         30°
D      (255, 255,   0)      0.167         60°
A      (  0, 255,   0)      0.333        120°
E      (  0, 255, 255)      0.500        180°
B      (  0,   0, 255)      0.667        240°
F#     (127,   0, 255)      0.917        330°
...
```

## Example 4: RGB to Hue Conversion Tests

```python
from src.audio.state_machine import AudioAnalysisStateMachine

def test_rgb_to_hue():
    """Test RGB to hue conversion."""
    
    test_cases = [
        # (RGB, expected_hue, color_name)
        ((255, 0, 0), 0.0, "Red"),
        ((255, 127, 0), 0.083, "Orange"),
        ((255, 255, 0), 0.167, "Yellow"),
        ((0, 255, 0), 0.333, "Green"),
        ((0, 255, 255), 0.5, "Cyan"),
        ((0, 0, 255), 0.667, "Blue"),
        ((127, 0, 255), 0.917, "Magenta-ish"),
        ((128, 128, 128), 0.0, "Gray (undefined)"),
        ((255, 255, 255), 0.0, "White (undefined)"),
    ]
    
    print("RGB to Hue Conversion Tests")
    print("=" * 60)
    print(f"{'Color':<15} {'RGB':<20} {'Hue':<8} {'Status'}")
    print("-" * 60)
    
    for rgb, expected, name in test_cases:
        hue = AudioAnalysisStateMachine.rgb_to_hue(rgb)
        status = "✓" if abs(hue - expected) < 0.01 else f"✗ (expected {expected:.3f})"
        print(f"{name:<15} {str(rgb):<20} {hue:.3f}    {status}")

test_rgb_to_hue()
```

## Example 5: MIDI Event Generation

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.types import MIDIEvent

def test_hue_event_creation():
    """Test MIDI event generation for hue values."""
    
    state_machine = AudioAnalysisStateMachine(
        midi_generator=None,
        triggers_config={},
    )
    
    test_hues = [0.0, 0.167, 0.333, 0.5, 0.667, 0.833, 1.0]
    
    print("Hue to MIDI CC Event Conversion")
    print("=" * 50)
    print(f"{'Hue (0-1)':<12} {'CC Value (0-127)':<18} {'Hex'}")
    print("-" * 50)
    
    for hue in test_hues:
        event = state_machine._create_hue_event(hue)
        if event:
            cc_value = event.control_value
            print(f"{hue:.3f}        {cc_value:<18} 0x{cc_value:02X}")
            
            # Verify properties
            assert event.channel == 0
            assert event.control == 26  # HUE_CONTROL_CC
            assert 0 <= event.control_value <= 127

test_hue_event_creation()
```

Output:
```
Hue to MIDI CC Event Conversion
==================================================
Hue (0-1)    CC Value (0-127)    Hex
--------------------------------------------------
0.000        0                   0x00
0.167        21                  0x15
0.333        42                  0x2A
0.500        64                  0x40
0.667        85                  0x55
0.833        106                 0x6A
1.000        127                 0x7F
```

## Example 6: Full Integration with Configuration

```python
import asyncio
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator
from src.types import AudioAnalysisFrame, SlowFeatures

async def full_example():
    """Full integration example with configuration."""
    
    # Setup MIDI
    midi_gen = MIDIGenerator()
    if not midi_gen.connect():
        print("Failed to connect to MIDI")
        return
    
    # Create state machine
    state_machine = AudioAnalysisStateMachine(
        midi_generator=midi_gen,
        triggers_config={},  # Add trigger configs as needed
    )
    
    # Simulate progression through keys
    key_sequence = ["C", "G", "D", "A", "E", "B", "F#", "C"]
    
    print("Processing key sequence:")
    print("-" * 40)
    
    for i, key in enumerate(key_sequence):
        # Create frame with this key
        frame = AudioAnalysisFrame(
            slow=SlowFeatures(
                timestamp_s=float(i),
                detected_key=key,
                key_confidence=0.9,
                # ... other required fields ...
            )
        )
        
        # Process frame
        events = await state_machine.process_frame(frame)
        
        # Get current hue
        current_hue = state_machine.get_current_hue()
        
        # Log
        degrees = current_hue * 360 if current_hue else 0
        print(f"Frame {i}: Key={key:3s} → Hue={current_hue:.3f} ({degrees:6.0f}°)")
    
    # Cleanup
    midi_gen.disconnect()

# Run example
# asyncio.run(full_example())
```

## Example 7: State Machine Query

```python
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator

def query_state():
    """Query state machine information."""
    
    midi_gen = MIDIGenerator()
    state_machine = AudioAnalysisStateMachine(
        midi_generator=midi_gen,
        triggers_config={},
    )
    
    # Get initial state
    print("Initial State:")
    print(f"  Current state: {state_machine.get_state()}")
    print(f"  Current hue: {state_machine.get_current_hue()}")
    print(f"  Last key: {state_machine.last_key}")
    
    # After processing frames, query again
    # (not shown here, but hue would be updated)
    
    print("\nState Machine Properties:")
    print(f"  HUE_CONTROL_CC: {state_machine.HUE_CONTROL_CC}")
    print(f"  HUE_CONTROL_CHANNEL: {state_machine.HUE_CONTROL_CHANNEL}")

query_state()
```

## Example 8: Error Handling

```python
from src.audio.state_machine import AudioAnalysisStateMachine
import logging

# Setup logging to see warnings
logging.basicConfig(level=logging.DEBUG)

def test_invalid_hue():
    """Test handling of invalid hue values."""
    
    state_machine = AudioAnalysisStateMachine(
        midi_generator=None,
        triggers_config={},
    )
    
    print("Testing invalid hue values:")
    
    # Valid values
    for hue in [0.0, 0.5, 1.0]:
        event = state_machine._create_hue_event(hue)
        print(f"✓ Hue {hue} → Event created: {event is not None}")
    
    # Invalid values
    for hue in [-0.1, 1.1, 2.0]:
        event = state_machine._create_hue_event(hue)
        print(f"✗ Hue {hue} → Event: {event} (logged warning)")

test_invalid_hue()
```

## Example 9: Monitoring Key Changes

```python
import asyncio
from src.audio.state_machine import AudioAnalysisStateMachine
from src.midi.generator import MIDIGenerator
from src.types import AudioAnalysisFrame, SlowFeatures

class KeyChangeMonitor:
    """Monitor and log key changes with hue values."""
    
    def __init__(self, state_machine):
        self.state_machine = state_machine
        self.key_change_count = 0
        self.hue_transitions = []
    
    async def process_with_monitoring(self, frame):
        """Process frame and monitor key changes."""
        
        old_key = self.state_machine.last_key
        old_hue = self.state_machine.current_hue
        
        events = await self.state_machine.process_frame(frame)
        
        new_key = self.state_machine.last_key
        new_hue = self.state_machine.current_hue
        
        # Check for key change
        if old_key != new_key and new_key is not None:
            self.key_change_count += 1
            old_hue_deg = (old_hue * 360) if old_hue else 0
            new_hue_deg = (new_hue * 360) if new_hue else 0
            
            transition = f"{old_key} ({old_hue_deg:.0f}°) → {new_key} ({new_hue_deg:.0f}°)"
            self.hue_transitions.append(transition)
            
            print(f"[Key Change #{self.key_change_count}] {transition}")
        
        return events
    
    def get_summary(self):
        """Get monitoring summary."""
        print("\n" + "=" * 60)
        print(f"Total key changes: {self.key_change_count}")
        print("\nKey transitions:")
        for i, transition in enumerate(self.hue_transitions, 1):
            print(f"  {i}. {transition}")

# Usage:
# monitor = KeyChangeMonitor(state_machine)
# await monitor.process_with_monitoring(frame)
# monitor.get_summary()
```

## Notes

- All examples assume `src` module is importable
- MIDI connection required for actual MIDI output
- Replace `...` with actual required field values
- Test with your MoshPro configuration
- Check logs for any errors or warnings
