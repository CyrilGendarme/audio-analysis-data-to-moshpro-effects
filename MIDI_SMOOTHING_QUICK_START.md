# Quick Start: MIDI Value Smoothing

## Problem Solved

Your MIDI value changes are no longer sharp and jarring. Instead of jumping directly from one value to another, the system now smoothly ramps through intermediate steps.

## Default Behavior

✅ **Enabled by default** with 4 interpolation steps and 10ms delays between steps.
- Creates ~40ms smooth transitions
- Imperceptible timing for most visual effects
- No configuration needed - just works!

## How to Use

### 1. Default Setup (Recommended)
Just run the app normally - smoothing is enabled:
```bash
python main.py
```

### 2. Configure via Environment Variables
Adjust smoothing before running:
```bash
# More smoothing (takes longer to transition)
set MIDI_SMOOTHING_STEPS=8
set MIDI_SMOOTHING_DELAY=0.01

# Less smoothing (faster transitions)
set MIDI_SMOOTHING_STEPS=2
set MIDI_SMOOTHING_DELAY=0.01

# Disable smoothing (sharp jumps like before)
set MIDI_SMOOTHING_STEPS=0

python main.py
```

### 3. Adjust at Runtime
In your code:
```python
from main import AudioToMIDIApp

app = AudioToMIDIApp(
    effects_config="configA",
    midi_smoothing_steps=6,      # More steps = smoother
    midi_smoothing_delay=0.02,   # More delay = smoother but slower
)

# Or adjust after creating app
app.midi_generator.set_smoothing(smoothing_steps=8, smoothing_delay=0.01)
```

## Configuration Values

### `MIDI_SMOOTHING_STEPS`
Number of interpolation steps (default: 4)

| Value | Effect | Total Time |
|-------|--------|-----------|
| 0     | Disabled (sharp jumps) | Instant |
| 1-2   | Minimal smoothing | 10-20ms |
| 3-4   | Good smoothing (default) | 30-40ms |
| 5-8   | Very smooth | 50-80ms |
| 9+    | Ultra smooth | 90ms+ |

### `MIDI_SMOOTHING_DELAY` 
Delay between steps in seconds (default: 0.01 = 10ms)

| Value | Between Steps | Effect |
|-------|---------------|--------|
| 0.005 | 5ms | Very fast, twitchy |
| 0.01  | 10ms | Default, good balance |
| 0.02  | 20ms | Slower, smoother |
| 0.03+ | 30ms+ | Very slow |

## Examples

**For slow visual effects (lots of smoothing):**
```
MIDI_SMOOTHING_STEPS=8
MIDI_SMOOTHING_DELAY=0.02
Total: ~160ms transitions
```

**For fast visual effects (minimal smoothing):**
```
MIDI_SMOOTHING_STEPS=2
MIDI_SMOOTHING_DELAY=0.005
Total: ~10ms transitions
```

**For sharp, immediate changes (old behavior):**
```
MIDI_SMOOTHING_STEPS=0
```

## Logging Output

With smoothing enabled, you'll see in the logs:
```
MIDI value smoothing enabled: 4 steps, 10ms delay between steps
📤 MIDI SMOOTH: Control Change | Channel: 0 | CC: 1 | 20 → 80 (4 steps)
    Values sent: [35, 50, 65, 80]
```

The values shown are the intermediate MIDI messages sent during the smooth transition.

## FAQ

**Q: Is smoothing enabled by default?**
A: Yes! Default is 4 steps with 10ms delays.

**Q: How much MIDI traffic does smoothing add?**
A: With 4 steps, 4x more CC messages. Set `smoothing_steps=0` to disable if needed.

**Q: Will smoothing add latency?**
A: Yes, up to ~40ms with default settings. Reduce `smoothing_delay` or `smoothing_steps` for less latency.

**Q: Can I disable smoothing?**
A: Yes, set `MIDI_SMOOTHING_STEPS=0` or `smoothing_steps=0` in code.

**Q: Can I change smoothing while running?**
A: Yes! Call `app.midi_generator.set_smoothing(4, 0.01)` anytime.

## Troubleshooting

**Transitions still look sharp?**
→ Increase `smoothing_steps` to 6-8

**Transitions are too slow/laggy?**
→ Reduce `smoothing_steps` to 1-2 or `smoothing_delay` to 0.005

**MIDI device can't keep up?**
→ Reduce `smoothing_steps` to 2-3

## See Also

For detailed information, see [MIDI_SMOOTHING.md](MIDI_SMOOTHING.md)

For a working example, run:
```bash
python example_midi_smoothing.py
```
