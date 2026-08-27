# configA Visual Effects Configuration

## Overview

ConfigA is a streamlined visual effects configuration that maps specific audio features to discrete MoshPro effects. Each effect is controlled by a single, carefully chosen audio analysis parameter.

## Effect Mappings

### Slow Features (Long-term Context)

| Effect | Audio Source | Range | Purpose |
|--------|--------------|-------|---------|
| **hue_cycle_amount** | `slow.average_energy` | 0.0-1.0 | Controls overall hue cycling intensity based on general audio intensity |
| **wobble** | `slow.average_energy` | 0.0-1.0 | Controlled by general audio intensity (same as hue cycle) |
| **posterize** | `slow.spectral_density_mid` | 0.0-1.0 | Mid-range frequency density controls posterization level |
| **grain** | `slow.spectral_density_high` | 0.0-1.0 | High-frequency density controls grain intensity |
| **rgb_shift** | `slow.beat_detected` | Threshold | Triggers on beat detection (boolean trigger) |

### Fast Features (~10Hz Updates)

| Effect | Audio Source | Range | Purpose |
|--------|--------------|-------|---------|
| **rgb_shift** | `fast.onset_strength` | 0.3-1.0 | Triggers on musical onset (different timestamp than beat) |

### Medium Features

**None configured for configA**

### BPM/Beat Features

**None configured for configA**

## Key Characteristics

1. **Dual RGB Shift Control**
   - Beat-based: Triggers on musical beat detection (from slow features)
   - Onset-based: Triggers on acoustic onset (from fast features)
   - These have different timestamps and provide complementary timing information

2. **Energy-Driven Effects** (hue cycle + wobble)
   - Both respond to `slow.average_energy`
   - Average energy is computed across all frequency bands
   - Provides smooth, continuous variation with audio intensity

3. **Spectral Density Control**
   - Posterize responds to mid-range spectral density (250Hz-4kHz)
   - Grain responds to high-frequency spectral density (4kHz+)
   - Allows frequency-selective visual control

## Files

- `configA/slow.py` - Slow feature mappings (hue cycle, wobble, posterize, grain, rgb shift on beat)
- `configA/fast.py` - Fast feature mappings (rgb shift on onset)
- `configA/medium.py` - Empty (no medium-tier effects)
- `configA/bpm_beat.py` - Empty (no BPM-based effects)

## Usage

ConfigA is loaded as part of the configuration loading process. To use it:

```python
from visual_effects_configs.configA import slow, fast, medium, bpm_beat

# Combine all tier configurations
all_mappings = slow.MAPPINGS + fast.MAPPINGS + medium.MAPPINGS + bpm_beat.MAPPINGS
```

## Audio Feature Details

### Average Energy (`slow.average_energy`)
- **Range**: 0.0-1.0
- **Update Rate**: Slow (~1Hz)
- **Meaning**: Average intensity across all frequency bands
- **Used By**: Hue cycle amount, Wobble

### Spectral Density Mid (`slow.spectral_density_mid`)
- **Range**: 0.0-1.0
- **Update Rate**: Slow (~1Hz)
- **Frequency Range**: 250Hz-4kHz (vocals, instruments)
- **Used By**: Posterize

### Spectral Density High (`slow.spectral_density_high`)
- **Range**: 0.0-1.0
- **Update Rate**: Slow (~1Hz)
- **Frequency Range**: 4kHz+ (brightness, sibilance)
- **Used By**: Grain

### Beat Detected (`slow.beat_detected`)
- **Type**: Boolean
- **Update Rate**: On beat detection
- **Meaning**: Musical beat was detected
- **Used By**: RGB shift (beat-based)

### Onset Strength (`fast.onset_strength`)
- **Range**: 0.0-1.0
- **Threshold**: 0.3 (fires if >= 0.3)
- **Update Rate**: Fast (~10Hz)
- **Meaning**: Acoustic onset (attack) strength
- **Used By**: RGB shift (onset-based)

## MIDI Implementation

All effects use **Control Change (CC)** MIDI messages:
- **Channel**: 0 (configurable)
- **Values**: 0-127 (mapped from audio 0.0-1.0)
- **Controller Number**: Varies by effect (see effect definitions)
- **Randomness**: 0.02-0.1 (adds organic variation)

## Configuration Parameters

### Randomness (Variance)
Each mapping includes a `randomness` factor:
- 0.0 = Deterministic (no variation)
- 0.1 = 10% variation around calculated value
- Helps create more organic, natural motion

### Thresholds
Boolean triggers (beat_detected, onset_strength) use:
- `threshold=0.5` for beat detection
- `threshold=0.3` for onset (onset_strength must be >= 0.3 to trigger)

## Example: Visual Response Flow

```
Input: Audio frame with slow and fast features

1. Slow features processed:
   - avg_energy = 0.65 → hue_cycle = 88 (0-127 MIDI)
   - avg_energy = 0.65 → wobble = 88 (0-127 MIDI)
   - spectral_mid = 0.45 → posterize = 57 (0-127 MIDI)
   - spectral_high = 0.72 → grain = 92 (0-127 MIDI)
   - beat_detected = true → rgb_shift = 127 (CC message)

2. Fast features processed:
   - onset_strength = 0.82 → rgb_shift = 111 (CC message)

3. Output: 5 MIDI messages sent (or 6 if both beat and onset trigger)
   - CC1: hue_cycle = 88
   - CC1: wobble = 88
   - CC1: posterize = 57
   - CC1: grain = 92
   - CC1: rgb_shift = 127 (from beat)
   - CC1: rgb_shift = 111 (from onset, different timestamp)
```

## Performance

- **Update Frequency**: Mixed (slow ~1Hz, fast ~10Hz)
- **MIDI Messages**: 5-6 per cycle (typically under 0.1ms CPU)
- **Memory**: Negligible (< 1KB state)

## Customization

To modify configA:

1. **Change audio source**:
   Edit `analysis_field` in the AudioDataMapping

2. **Change MIDI range**:
   Edit `min_value` and `max_value` in EffectMapping

3. **Adjust randomness**:
   Modify `randomness` parameter (0.0-1.0)

4. **Add new effects**:
   Add AudioDataMapping to slow.py, fast.py, medium.py, or bpm_beat.py

## Tips

- RGB shift triggers twice per detection (beat + onset) for richer visual response
- Average energy provides smoother control than individual frequency bands
- Spectral density offers frequency-selective control without temporal delay
- Keep randomness low (0.02-0.1) for predictable, synchronized visuals
