# Visual Effects Configuration GUI

A comprehensive graphical tool for configuring audio-to-MIDI mappings for MoshPro visual effects.

## Quick Start

### Launching the GUI

```bash
python effects_config_gui_launcher.py
```

The GUI will open with tabs for:
1. **Continuous Mappings** - Map audio features to effects with smooth transitions
2. **Event Envelopes** - Configure pulse/impact effects triggered by events (onsets, beats)

## Configuration Concepts

### 1. Continuous Mappings

**What:** Maps a continuous audio value to an effect's MIDI parameter with smooth value transitions.

**When to use:**
- Controlling effect intensity based on energy levels
- Mapping frequency-based parameters (bass/mid/high energy)
- Creating responsive effects that follow the audio

**Example:**
```
Audio Feature: fast.raw_energy (range 0-1)
  → Maps to: WOBBLE effect (MIDI 0-127)
  → Randomness: 0.05 (add slight variation)
  → Result: Wobble intensity follows audio energy
```

**How it works:**
1. Audio feature value arrives (e.g., raw_energy = 0.85)
2. Mapped to MIDI range using linear interpolation
3. Sent to effect with smooth transitions based on rapidness coefficient
4. Smoothness controlled by rapidness settings in midi_effect_config.py

### 2. Event Envelopes

**What:** Triggers a pulse/impact effect when a discrete event occurs (onset or beat).

**When to use:**
- Creating percussion hits on onsets
- Generating beat-synced visual pulses
- Event-based impact effects (not continuous values)

**Envelope Shape:**
```
MIDI Value
   127 ┤     ╱╲
       │    ╱  ╲
   64  │   ╱    ╲
       │  ╱      ╲
     0 ├─┴────────┴──
       0    50ms  100ms (duration_ms=100)
```

Each envelope:
1. **Attack Phase** (first 50% of duration): Ramps from min_value → max_value
2. **Release Phase** (second 50% of duration): Ramps from max_value → min_value

**Example:**
```
Event Type: onset
  → Effect: RGB_SHIFT
  → Min Value: 0 (no shift)
  → Max Value: 127 (full shift)
  → Duration: 150ms
  → Result: 150ms pulse on every onset detection
```

## Audio Features Available

### EventFeatures
- **onset_detected** - Percussive attack detected (bool)
- **beat_detected** - Musical beat detected (bool)

### FastFeatures (~10Hz updates)
- **onset_strength** - Attack intensity (0-1)
- **percussive_peak_strength** - Peak intensity (0-1)
- **raw_energy** - Raw audio energy (0-1)
- **is_percussive_peak** - Peak detected (bool)

### MediumFeatures
- **bass_energy** - Low freq energy 20-250Hz (0-1)
- **mid_energy** - Mid freq energy 250-4000Hz (0-1)
- **high_energy** - High freq energy 4000-20000Hz (0-1)
- **bass_energy_delta** - Change in bass energy
- **overall_energy_delta** - Change in overall energy

### SlowFeatures (long-term context)
- **overall_amplitude** - Overall volume level
- **bass_energy** - Low freq energy
- **mid_energy** - Mid freq energy
- **high_energy** - High freq energy
- **spectral_density_low** - Low spectral density
- **spectral_density_mid** - Mid spectral density
- **spectral_density_high** - High spectral density
- **estimated_bpm** - Estimated BPM
- **average_energy** - Average energy level
- **energy_variance** - Energy variation
- **energy_trend** - Energy direction (increasing/decreasing)

## MoshPro Effects Reference

Common effects by category:

### Color/Tonality
- hue cycle (amount) - CC 1
- hue cycle (hue) - CC 26

### General/Ambient
- melt - CC 4
- wobble - CC 5
- shake - CC 6
- hard glitch - CC 8
- solarize - CC 11
- bleach - CC 12
- glow - CC 13
- grain - CC 15

### Progressive (long-duration)
- posterize - CC 16
- half tone - CC 17
- lino cut - CC 18

### 3D Object
- transform 3d (rotation x) - CC 30
- transform 3d (rotation y) - CC 31
- bulge - CC 34

### Text/2D Object
- slices - CC 20
- jitter - CC 21
- rgb shift - CC 50

*See `available_moshpro_effects.py` for complete list*

## Workflow Examples

### Example 1: Energy-Responsive Wobble

**Goal:** Make wobble intensity follow the music energy

1. Open GUI → Select config or create new
2. Go to "Continuous Mappings" tab
3. Select feature: `slow.average_energy`
4. Set audio range: Min 0.0, Max 1.0
5. Add effect: **WOBBLE**
6. Set randomness: 0.02 (add slight variation)
7. Click "Save Mapping"

**Result:** Wobble CC value follows average energy smoothly

### Example 2: Onset Impact Effect

**Goal:** Create a visual impact/flash on every percussion onset

1. Open GUI → Select config or create new
2. Go to "Event Envelopes" tab
3. Select event: **onset**
4. Select effect: **RGB_SHIFT** (or GLOW, HARD_GLITCH)
5. Set Min: 0, Max: 127 (full range)
6. Set Duration: 150ms
7. Click "Save Envelope"

**Result:** Fast pulse on every onset detection

### Example 3: Beat-Synced Glow

**Goal:** Glow effect pulses on musical beats

1. Open GUI → Select config or create new
2. Go to "Event Envelopes" tab
3. Select event: **beat**
4. Select effect: **GLOW**
5. Set Min: 0, Max: 100
6. Set Duration: 500ms (half-beat duration for slower pulse)
7. Click "Save Envelope"

**Result:** Glow pulses in sync with detected beats

### Example 4: Multi-Band Frequency Mapping

**Goal:** Different effects respond to different frequency bands

**Mapping 1: Bass Wobble**
- Feature: `medium.bass_energy`
- Range: 0.0 → 1.0
- Effect: WOBBLE
- Randomness: 0.05

**Mapping 2: Mid Glitch**
- Feature: `medium.mid_energy`
- Range: 0.0 → 1.0
- Effect: HARD_GLITCH
- Randomness: 0.1

**Mapping 3: High Glow**
- Feature: `medium.high_energy`
- Range: 0.0 → 1.0
- Effect: GLOW
- Randomness: 0.02

**Result:** Each frequency band controls a different visual effect

## Configuration Management

### Creating a New Config

1. Click "New Config" button
2. Enter config name (e.g., "my_music_set", "bass_heavy_setup")
3. Click "Create"
4. Configure effects in the new config
5. Use dropdown to switch between configs

### Config Structure

Each config is a folder containing tier files:

```
visual_effects_configs/
└── configA/
    ├── fast.py           # Fast features mappings
    ├── medium.py         # Medium features mappings
    ├── slow.py           # Slow features mappings
    └── bpm_beat.py       # BPM/beat event envelopes
```

### File Format

Each tier file contains:
```python
# Continuous mappings (smooth transitions)
MAPPINGS = [
    AudioDataMapping(...),
    # ...
]

# Event-driven effects (pulse/impact)
EVENT_ENVELOPES = [
    EventEnvelope(...),
    # ...
]

# Legacy format (for backwards compatibility)
TRIGGERS = []
```

## Advanced Configuration

### Fine-Tuning Smoothness

Continuous mappings use a "rapidness coefficient" for smooth transitions:

Edit `src/midi_effect_config.py`:
```python
RAPIDNESS_MULTIPLIER = 0.01  # Lower = smoother, slower transitions
                             # Higher = snappier, faster response
```

- **0.01** - Very smooth, glacial transitions (best for ambient)
- **0.1** - Smooth transitions (default)
- **1.0** - Normal speed transitions
- **2.0+** - Quick/snappy responses

### Randomness Factor

Add organic variation to mapped values:
- **0.0** - No randomness, deterministic
- **0.05** - Subtle variation (recommended)
- **0.1** - Moderate variation
- **0.2+** - Heavy randomness (creates organic, unpredictable effects)

### Threshold for Mappings

Optional minimum value for activation:
```python
EffectMapping(
    min_value=0.3,
    max_value=1.0,
    threshold=0.3,  # Only activate if value > 0.3
    ...
)
```

Useful for:
- Preventing effects from triggering on background noise
- Creating "click-on" effects that only respond to peaks
- Reducing CPU usage for effects you only want when relevant

### Envelope Duration Tuning

For event envelopes, consider audio context:
- **50ms** - Very quick flashes (high energy, aggressive)
- **100-150ms** - Standard impacts (percussion, onsets)
- **200-300ms** - Slower pulses (beat-synced, ambient)
- **500ms+** - Very slow sweeps (long-term effects)

## Troubleshooting

### GUI Won't Launch
```bash
# Ensure tkinter is installed
python -m tkinter  # Should open a small window

# If not, install:
# On Ubuntu/Debian: sudo apt-get install python3-tk
# On macOS: brew install python3
# On Windows: Should be included with Python
```

### Mappings Not Taking Effect
1. Check config name is selected correctly
2. Verify audio feature name matches (e.g., `fast.raw_energy`)
3. Confirm effects are properly loaded from `available_moshpro_effects.py`
4. Check MIDI connection is active (see main app error messages)

### Envelopes Not Triggering
1. Verify event type is "onset" or "beat"
2. Check that WebSocket is receiving event data
3. Confirm audio API is sending EventFeatures with events enabled

### Effect Values Not Changing Smoothly
1. Adjust RAPIDNESS_MULTIPLIER in `midi_effect_config.py`
2. Lower values = slower, smoother transitions
3. Restart application for changes to take effect

## Best Practices

1. **Start Simple** - Begin with one mapping per config tier, expand gradually
2. **Test Each Mapping** - Verify each effect responds correctly before adding more
3. **Use Randomness Sparingly** - Small amounts (0.02-0.05) add life, high amounts destroy precision
4. **Match Duration to Audio** - Envelope durations should align with expected event spacing
5. **Backup Configs** - Save working configs before experimenting
6. **Document Your Configs** - Use config names that describe the music/style (e.g., "techno_fast", "ambient_slow")

## Integration with Application

Once configured via GUI, the settings are automatically used when starting the main application:

```bash
# Main app automatically loads the selected config
python main.py --effects-config configA
```

The application will:
1. Load all mappings from tier files (MAPPINGS)
2. Load all event envelopes (EVENT_ENVELOPES)
3. Register envelope triggers on EventFeatures
4. Begin sending MIDI to MoshPro based on audio analysis

## See Also

- `MIDI_STATE_MACHINE_USAGE.md` - Details on how mappings work internally
- `available_moshpro_effects.py` - Complete list of MoshPro effects and MIDI codes
- `src/types.py` - Data structure definitions
- `src/config_loader.py` - How configs are loaded and parsed
