# Audio Analysis Data to MoshPro Effects

A Python application that connects to the **MoshPro audio analysis API**, consumes real-time audio features via WebSocket, and generates MIDI messages to control visual effects based on configurable triggers.

## Features

- **WebSocket Receiver**: Real-time connection to MoshPro API at `ws://127.0.0.1:8768/ws`
- **State Machine**: Asynchronous state machine for frame processing and MIDI event generation
- **MIDI Mapper**: Linear interpolation ("rule of three") with optional randomness for value mapping
- **Config-Based Triggers**: Define custom events in Python config files
- **Tonality Mapper**: Maps detected keys to colors and shapes on the **Circle of Fifths**
- **Multi-Tier Support**: Process fast (up to 480 Hz), medium, slow, and BPM analysis features
- **Modular Architecture**: Clean separation of concerns with extensible components

## Project Structure

```
audio-analysis-data-to-moshpro-effects/
├── main.py                        # Entry point (AudioToMIDIApp)
├── gui_helper.py                  # Launches the MIDI Helper GUI
├── effects_config_gui_launcher.py # Launches the Effects Config GUI
├── ensure_loop_midi_setup.bat     # Starts loopMIDI / creates the virtual port (Windows)
├── src/
│   ├── app/       # Startup helpers: .env, logging, loopMIDI, 1 ms timer
│   ├── audio/     # WebSocketReceiver, AudioAnalysisStateMachine, TonalityMapper
│   ├── config/    # ConfigLoader, preset exporter, random progressive effects
│   ├── effects/   # Available MoshPro effects, MIDIMapper, envelope state manager
│   ├── gui/       # Tk GUIs (effects config, MIDI helper, error dialogs)
│   ├── midi/      # MIDIGenerator (non-blocking CC glides), port discovery
│   └── types/     # Dataclasses for frames, mappings, envelopes
├── tests/                         # pytest suite (python -m pytest)
├── visual_effects_configs/configA # fast / medium / slow / bpm_beat tier files
└── tonality_configs/              # Key -> colour/shape maps
```

## How frames flow

1. The analysis API pushes its full snapshot on `/ws` up to `API_MAX_PUSH_HZ` times a second (60-480 Hz depending on its latency profile).
2. `WebSocketReceiver` drains the socket continuously and processes only the **newest** snapshot; superseded ones are skipped, so latency never builds up and the API is never held back.
3. `AudioAnalysisStateMachine` evaluates each tier's mappings only when that tier carries new data (its `timestamp_s` changed): slow/medium values arrive every 25-250 ms even though they are re-pushed with every fast update.
4. Onset/beat envelopes fire when `fast.onset_count` / `beat_count` increase, and are rendered on wall-clock time (a 100 ms envelope lasts 100 ms at any push rate).
5. `MIDIGenerator` glides CC values in background tasks (latest value wins) and never re-sends a value the port already holds.
6. If the API goes away after a successful connection the app reconnects automatically (1 s → 10 s backoff). Before the first connection it asks, after 3 failed attempts, whether to keep retrying.

A summary line (frames processed/skipped, tier evaluations, MIDI messages) is logged every 30 s.

## Installation

### Requirements
- Python 3.10+
- Windows/macOS/Linux
- MoshPro API server running on localhost:8768

### Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Optional: Use virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Quick Start

### 1. Basic Usage

```bash
# Run with default configs (configA effects, config_1 tonalities)
python main.py

# Or set environment variables
export EFFECTS_CONFIG=configA
export TONALITY_CONFIG=config_1
export MOSHPRO_API_HOST=127.0.0.1
export MOSHPRO_API_PORT=8768
python main.py
```

### 2. Configure MIDI Output (Optional)

By default, the app creates a virtual MIDI output. To route to a specific device:

```bash
export MIDI_OUTPUT="Your Device Name"
python main.py
```

### 3. Use Python Programmatically

```python
import asyncio
from main import AudioToMIDIApp

async def main():
    app = AudioToMIDIApp(
        effects_config="configA",
        tonality_config="config_1",
        api_host="127.0.0.1",
        api_port=8768,
    )
    
    # Check available MIDI outputs
    print("MIDI Outputs:", app.list_midi_outputs())
    
    # Start listening
    await app.start()

asyncio.run(main())
```

## Configuration Guide

### Visual Effects Configs

Visual effects configurations define triggers that map audio features to MIDI events.

**File Structure**: `visual_effects_configs/{config_name}/{tier}.py`

**Tiers**:
- `fast.py` - fast features (every hop) (onset, percussive peaks, raw energy)
- `medium.py` - Mid-term features (bass/mid/high energy bands)
- `slow.py` - Long-term features (overall amplitude, beat, spectral density, key)
- `bpm_beat.py` - BPM consensus and beat detection

**Example Configuration** (`visual_effects_configs/configA/fast.py`):

```python
from src.types import EventTrigger

TRIGGERS = [
    EventTrigger(
        event_name="onset_trigger",           # Unique trigger name
        analysis_field="fast.onset_strength",  # Dot notation path to feature
        midi_code=60,                          # MIDI note (0-127) or CC (128+)
        min_value=0.3,                         # Min expected feature value
        max_value=1.0,                         # Max expected feature value
        threshold=0.3,                         # Fire if value >= threshold (optional)
        randomness=0.1,                        # 0-1 randomness factor
        channel=0,                             # MIDI channel (0-15)
    ),
    # ... more triggers
]
```

### Trigger Configuration Reference

| Parameter | Type | Description |
|-----------|------|-------------|
| `event_name` | str | Unique identifier for this trigger |
| `analysis_field` | str | Dot-notation path (e.g., `slow.onset_strength`, `medium.bass_energy`) |
| `midi_code` | int | MIDI note (0-127) or CC number (typically 128+, or use 0-119 for CC) |
| `min_value` | float | Minimum value of feature's expected range |
| `max_value` | float | Maximum value of feature's expected range |
| `threshold` | float | Optional: trigger only fires if value >= threshold |
| `randomness` | float | 0-1: adds ±(randomness × range/2) to calculated MIDI value |
| `channel` | int | MIDI channel 0-15 |

### Value Mapping ("Rule of Three")

The MIDI mapper uses linear interpolation to convert feature values to MIDI range (0-127):

```
MIDI_value = (feature_value - min_value) / (max_value - min_value) × 127
```

**Example**: If `bass_energy` ranges 0-1 and you want to map it to CC#2 (0-127):
```python
EventTrigger(
    event_name="bass_control",
    analysis_field="medium.bass_energy",
    midi_code=2,
    min_value=0.0,
    max_value=1.0,
)
# bass_energy=0.5 → CC#2 value=64
# bass_energy=1.0 → CC#2 value=127
```

### Randomness

Randomness adds variation to prevent static MIDI output:

```python
randomness=0.1  # ±5% of MIDI range added randomly
# If mapped value is 64, result might be 58-70
```

### Tonality Configurations

Tonality configurations map detected musical keys to visual properties on the **Circle of Fifths**.

**File**: `tonality_configs/{config_name}.py`

```python
TONALITIES = {
    "C": {
        "name": "C",
        "color": (255, 0, 0),      # RGB (0-255, 0-255, 0-255)
        "shape": "circle",         # circle, triangle, square, pentagon, etc.
        "wheel_position": 0,       # 0-11 on circle of fifths
    },
    "G": {
        "name": "G",
        "color": (255, 128, 0),
        "shape": "pentagon",
        "wheel_position": 1,
    },
    # ... etc for all 12 major keys and their relative minors
}
```

**Circle of Fifths Order** (clockwise from C):
```
C (0) → G (1) → D (2) → A (3) → E (4) → B (5) → 
F# (6) → C# (7) → G# (8) → D# (9) → A# (10) → F (11)
```

## Audio Features Reference

### Fast Features (every ~6ms hop, pushed at up to `MOSHPRO_API_MAX_PUSH_HZ`)
Captures immediate onset, kick, beat and energy information:

```python
{
    "timestamp_s": 12.34,
    "onset_detected": true,              # True for a single hop only
    "onset_strength": 0.82,              # 0-1
    "is_percussive_peak": true,          # True for a single hop only
    "percussive_peak_strength": 0.41,    # 0-1, held and decaying ~100 ms after a kick
    "raw_energy": 0.41,                  # 0-1, RMS of the newest hop
    "beat_detected": false,              # True for a single hop only
    "beat_phase": 0.37,                  # 0 at a beat -> 1 just before the next
    "beat_confidence": 0.8,              # 0-1 tracker lock quality
    "tempo_bpm": 128.0,                  # or null
    "predicted_next_beat_s": 12.71,      # or null
    "predicted_next_beat_unix_s": 1762.. # or null
    "audio_age_s": 0.02,
    "onset_count": 812,                  # Running totals: compare between frames
    "kick_count": 301,
    "beat_count": 266,
}
```

Onset/beat envelopes fire when `onset_count` / `beat_count` increase, since a
pushed frame usually misses the single-hop `*_detected` flags.

### Medium Features
Mid-term frequency band energy:

```python
{
    "timestamp_s": 12.34,
    "bass_energy": 0.6,                  # 0-1, 20-250Hz
    "mid_energy": 0.3,                   # 0-1, 250-4000Hz
    "high_energy": 0.1,                  # 0-1, 4000-20000Hz
    "bass_energy_delta": 0.02,           # Change since last frame
    "overall_energy_delta": -0.01,
    "custom_energy": 0.0,                # 0-1, band set in the analysis GUI
    "custom_band_hz": null,              # [low, high] or null
}
```

### Slow Features
Long-term context (beat, key, RMS, etc.):

```python
{
    "timestamp_s": 12.34,
    "overall_amplitude": 0.55,
    "rms": 0.31,
    "peak": 0.61,
    "bass_energy": 0.6,
    "mid_energy": 0.3,
    "high_energy": 0.1,
    "spectral_density_low": 0.5,        # Spectral distribution
    "spectral_density_mid": 0.35,
    "spectral_density_high": 0.15,
    "detected_key": "F#m",              # or null
    "key_confidence": 0.72,
    "onset_detected": true,
    "beat_detected": true,
    "beat_confidence": 0.8,
    "estimated_bpm": 128.3,             # or null
    "beat_stability": 0.91,
    "average_energy": 0.4,
    "energy_variance": 0.02,
    "energy_trend": 0.15,
    "band_bass_envelope": [...],        # Arrays of envelope values
    "band_mid_envelope": [...],
    "band_high_envelope": [...],
}
```

### BPM Estimates
Multiple BPM detection methods with confidence scores:

```python
{
    "bpm_consensus": {
        "bpm": 128.1,                   # or null
        "confidence": 0.9,              # 0-1
    },
    "bpm_estimates": {
        "kick_band_autocorr": {
            "method": "kick_band_autocorr",
            "bpm": 128.1,
            "confidence": 0.87,
            "available": true,
            "error": null,
            "extra": {"band_low_hz": 40.0, "band_high_hz": 120.0}
        },
        // ... other methods
    }
}
```

## Creating Custom Configurations

### Example 1: Create a New Effects Config

Create `visual_effects_configs/myConfig/fast.py`:

```python
from src.types import EventTrigger

TRIGGERS = [
    # Trigger on strong onsets with velocity mapped to energy
    EventTrigger(
        event_name="energy_note",
        analysis_field="fast.raw_energy",
        midi_code=48,  # MIDI note C3
        min_value=0.2,
        max_value=0.8,
        threshold=0.3,  # Only trigger if energy > 0.3
        randomness=0.15,
        channel=1,
    ),
]
```

Then run:
```bash
export EFFECTS_CONFIG=myConfig
python main.py
```

### Example 2: Create Harmonic Color Scheme

Create `tonality_configs/harmonic.py`:

```python
TONALITIES = {
    # Use perceptual color relationships
    "C": {"name": "C", "color": (255, 0, 0), "shape": "circle", "wheel_position": 0},
    "F": {"name": "F", "color": (200, 50, 0), "shape": "triangle", "wheel_position": 11},
    "G": {"name": "G", "color": (255, 100, 0), "shape": "pentagon", "wheel_position": 1},
    # ... etc
}
```

## Programmatic Usage

### Direct Framework Integration

```python
from src import (
    WebSocketReceiver,
    AudioAnalysisStateMachine,
    MIDIGenerator,
    ConfigLoader,
)

# Load configuration
triggers = ConfigLoader.load_visual_effects_config("configA")

# Create MIDI generator
midi = MIDIGenerator()
midi.connect()

# Create state machine
sm = AudioAnalysisStateMachine(midi, triggers)

# Create receiver with callback
async def on_frame(frame):
    await sm.process_frame(frame)

receiver = WebSocketReceiver(
    on_frame_callback=on_frame,
)

# Listen
await receiver.connect_and_listen()
```

### Frame Processing

```python
from src import MIDIMapper, EventTrigger

# Manually trigger MIDI for testing
trigger = EventTrigger(
    event_name="test",
    analysis_field="fast.raw_energy",
    midi_code=60,
    min_value=0.0,
    max_value=1.0,
)

# With a frame object
midi_value = MIDIMapper.map_to_midi_value(frame, trigger)
print(f"MIDI value: {midi_value}")  # 0-127
```

### Tonality Interpolation

```python
from src import TonalityMapper

# Get color and shape for a key
tonality = TonalityMapper.get_tonality("F#m")
print(f"Color: {tonality.color}, Shape: {tonality.shape}")

# Interpolate between two keys (for smooth transitions)
interpolated = TonalityMapper.interpolate_tonality("C", "G", factor=0.5)
print(f"Interpolated color: {interpolated.color}")
```

## Troubleshooting

### WebSocket Connection Issues

```
Error: Failed to connect to ws://127.0.0.1:8768/ws
```

**Solution**: Ensure MoshPro API server is running and listening on the correct host/port:
```bash
# Check if server is accessible
python -c "import socket; s = socket.socket(); s.connect(('127.0.0.1', 8768)); print('OK')"
```

### MIDI Output Not Found

```
Warning: No MIDI outputs available, creating virtual port
```

**On Windows**: Ensure a MIDI loopback device is installed (e.g., LoopMIDI).

**On macOS**: Ensure Audio MIDI Setup is configured.

**On Linux**: Install `jackd` or use ALSA MIDI.

### Configuration Errors

If config loading fails:
1. Check Python syntax: `python -m py_compile visual_effects_configs/configA/fast.py`
2. Verify TRIGGERS list exists and contains EventTrigger objects
3. Check field names against `src/types/definitions.py`

## Advanced Features

### Panic (All Notes Off)

```python
midi_generator.panic([0, 1, 2])  # All Notes Off (CC 123) on channels 0, 1, 2
```

### Custom State Machine Callbacks

```python
def on_events(events):
    print(f"Generated {len(events)} MIDI events")

sm = AudioAnalysisStateMachine(
    midi, 
    triggers,
    on_event_callback=on_events
)
```

### Direct API Polling (No WebSocket)

```python
frame = await receiver.get_current_frame()  # One-shot pull
```

## Performance Notes

- **Frame Rate**: the API pushes up to `API_MAX_PUSH_HZ` (60-480 Hz); stale frames are skipped, not queued
- **Processing**: Frame processing is asynchronous and doesn't block WebSocket receiver
- **MIDI Output**: unchanged CC values are not re-sent; glides run in the background
- **Memory**: Minimal footprint (<10MB), no audio data stored

## Logging

Control logging level:

```python
import logging
logging.basicConfig(level=logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
```

Or via environment (also read from `.env`):
```bash
export LOGLEVEL=DEBUG
python main.py
```

## Tests

```bash
python -m pytest
```

## Contributing

To add new features:

1. **New Trigger Type**: Add field to `EventTrigger` in `src/types/definitions.py`
2. **New Analysis Tier**: Add tier config files to `visual_effects_configs/{config}/`
3. **New Color Scheme**: Create new file in `tonality_configs/`
4. **Custom Behavior**: Extend `AudioAnalysisStateMachine`

## License

MIT

## References

- **MoshPro API**: http://localhost:8768/features (JSON snapshot)
- **MIDI Specification**: https://www.midi.org/
- **Circle of Fifths**: https://en.wikipedia.org/wiki/Circle_of_fifths
- **websockets**: https://github.com/python-websockets/websockets
- **mido**: https://github.com/mido/mido