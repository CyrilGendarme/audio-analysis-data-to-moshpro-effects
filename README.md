# Audio Analysis → MoshPro Effects

Drives MoshPro visual effects from live music. The app subscribes to the real-time
audio analysis API of the `moshpro-spout-obs-glue-script` analysis app, turns the
features it receives (energy, spectral bands, onsets, beats, key…) into MIDI Control Change messages
following the mappings you configure, and sends them to MoshPro through a virtual MIDI port.

```
 audio ──► analysis app (glue script) ──WebSocket /ws──► this app ──MIDI CC──► loopMIDI ──► MoshPro
                                         60–480 Hz                  "Audio Analysis To Moshpro"
```

---

## Quick start (Windows)

1. **Install** Python 3.10+ and [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html)
   (default install path), then:
   ```powershell
   pip install -r requirements.txt
   ```
2. **Start the analysis app** (`moshpro-spout-obs-glue-script`) so its API listens on `127.0.0.1:8768`.
3. **Run** `python main.py`, or the *Python: Normal Run* launch config in VS Code.
   On start-up the app runs `ensure_loop_midi_setup.bat`, which launches loopMIDI if needed and registers
   the **`Audio Analysis To Moshpro`** port. It then sets every known effect CC to 0 and starts listening.
4. **In MoshPro**, select `Audio Analysis To Moshpro` as MIDI input and bind effect parameters to the CCs
   listed in [Available effects](#available-effects). The **Export** tab of the Effects Config GUI can generate
   a preset with these bindings already set (see [Tools](#tools)).

On macOS/Linux the loopMIDI step is skipped: create a virtual MIDI port with the same name (IAC Driver,
ALSA…) or set `MIDI_OUTPUT`.

---

## Configuration

### Environment variables

Set them in the shell or in a `.env` file at the project root (see `.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `MOSHPRO_API_HOST` / `MOSHPRO_API_PORT` | `127.0.0.1` / `8768` | Analysis API address |
| `EFFECTS_CONFIG` | `configA` | Folder in `visual_effects_configs/` |
| `TONALITY_CONFIG` | `config_1` | File in `tonality_configs/` (without `.py`) |
| `MIDI_OUTPUT` | `Audio Analysis To Moshpro` | MIDI output port (also matches auto-numbered names like `… 4`) |
| `MIDI_GLIDE_MS` | `80` | Longest time a CC takes to glide to a new value; `0` = instant jumps |
| `MIDI_GLIDE_MS_PER_UNIT` | `2` | Glide time per MIDI unit of change (small changes arrive sooner) |
| `MIDI_GLIDE_ADAPTIVE` | `1` | Never glide longer than the time since that CC's previous update |
| `LOGLEVEL` | `INFO` | `DEBUG` logs every mapping and MIDI message |

### Effects configs: `visual_effects_configs/<name>/`

An effects config is a folder with up to four Python files, one per analysis tier:
`fast.py`, `medium.py`, `slow.py`, `bpm_beat.py`. Each file can define two lists:

- **`MAPPINGS`**: continuous control. An audio value is mapped linearly to a CC value.
- **`EVENT_ENVELOPES`**: pulses. On each onset or beat, a CC sweeps min → max → min.

```python
# visual_effects_configs/myConfig/slow.py
from src.effects.available import GRAIN, RGB_SHIFT, WOBBLE
from src.types import AudioDataMapping, EffectMapping, EventEnvelope

MAPPINGS = [
    AudioDataMapping(
        analysis_field="slow.average_energy",      # any feature, dot notation
        possible_effects=[
            EffectMapping(
                min_value=0.0, max_value=1.0,      # audio range…
                midi_min=20, midi_max=90,          # …mapped to this CC range
                effect=WOBBLE,                     # one or more effects
                randomness=0.0,                    # ± jitter, fraction of the MIDI range
                threshold=None,                    # optional: skip while value < threshold
            ),
        ],
    ),
]

EVENT_ENVELOPES = [
    EventEnvelope(event_type="beat", effect=RGB_SHIFT[0], midi_min=0, midi_max=60, duration_ms=150),
]
```

The mapping rules are:

- **Linear mapping.** `min_value` gives `midi_min` and `max_value` gives `midi_max`. Values outside the
  range are clamped.
- **Several effects per field.** One field can drive several effects, and several ranges of the same field
  can drive different effects.
- **Envelope events.** `event_type` is `"onset"` or `"beat"`. Envelopes from every tier file are
  registered, and their timing doesn't depend on the push rate.
- **Retriggering.** Retriggering an envelope restarts it. When two envelopes drive the same CC, the
  higher value wins.
- **String values.** A string feature, such as `slow.detected_key`, maps to a fixed value per string.

Run with `EFFECTS_CONFIG=myConfig python main.py`. The legacy `TRIGGERS = [EventTrigger(...)]` format is
still accepted when a file has no `MAPPINGS`.

**Shipped `configA`.** All of its mappings are in `slow.py`. The audio ranges are calibrated on live
values, and the example beat envelope is commented out.

| Effect (CC) | Driven by | Audio range → MIDI range |
|---|---|---|
| hue cycle amount (1) | `slow.overall_amplitude` | 0.40–0.85 → 64–127 |
| wobble (5) | `slow.average_energy` | 0.05–0.35 → 20–89 |
| posterize (16) | `slow.spectral_density_mid` | 0–0.20 → 0–127 |
| grain (15) | `slow.spectral_density_high` | 0–0.03 → 0–70, randomness 0.02 |

**Calibrating.** Pick ranges from the values your music actually produces, not from the nominal 0–1.
Open `http://127.0.0.1:8768/features` while music plays, or run with `LOGLEVEL=DEBUG`. The spectral
densities are shares of the total that add up to about 1, so mid and high stay small. If an effect barely
moves, narrow its range; if it sits at its max, widen it.

### Tonality configs: `tonality_configs/<name>.py`

When the detected key changes, the app sends that key's colour as a hue on **CC 26, channel 0**
(MoshPro *hue cycle (hue)*). The colour is converted to HSV and the hue is scaled from 0–1 to 0–127.
Keys present in the tonality config override the built-in circle-of-fifths palette in
`src/audio/tonality_mapper.py`:

```python
TONALITIES = {
    "C":  {"name": "C",  "color": (255, 0, 0),   "shape": "circle",   "wheel_position": 0},
    "Am": {"name": "Am", "color": (50, 200, 50), "shape": "triangle", "wheel_position": 3},
    # … major keys and minor keys ("m" suffix)
}
```

Don't map another feature to CC 26, or it will fight the key hue.

---

## Analysis features

These are the fields you can use as `analysis_field`. The API pushes the whole snapshot on every
update, up to its `API_MAX_PUSH_HZ` (60 / 120 / 240 / 480 Hz depending on the analysis app's latency profile).
Each tier refreshes at its own pace, and a tier's mappings run only when its `timestamp_s` changes.
Values are 0–1 unless stated.

| Tier | Refresh | Fields |
|---|---|---|
| `fast.*` | every hop (~1.5–6 ms) | `onset_strength`, `raw_energy`, `percussive_peak_strength` (jumps on a kick, decays ~100 ms), `is_percussive_peak`, `beat_phase` (0 on a beat → 1 before the next), `beat_confidence`, `tempo_bpm`, `audio_age_s`, `onset_count` / `kick_count` / `beat_count` |
| `medium.*` | every hop | `bass_energy` (20–250 Hz), `mid_energy` (250–4000 Hz), `high_energy` (4–20 kHz), `bass_energy_delta`, `overall_energy_delta`, `custom_energy` (band chosen in the analysis GUI) |
| `slow.*` | every `DYNAMICS_INTERVAL_S` (25–250 ms by profile) | `overall_amplitude`, `rms`, `peak`, `average_energy`, `energy_variance`, `energy_trend`, `bass/mid/high_energy`, `spectral_density_low/mid/high`, `detected_key` (e.g. `"F#m"`), `key_confidence`, `estimated_bpm`, `beat_confidence`, `beat_stability` |
| `bpm_consensus.*` | every `BPM_INTERVAL_S` (0.25–1 s) | `bpm`, `confidence` (put these mappings in `bpm_beat.py`) |

The single-hop flags `fast.onset_detected` and `fast.beat_detected` are almost never seen in a push.
Onset and beat envelopes therefore fire when `onset_count` / `beat_count` increase between pushes. The
`slow.*_detected` flags mean "any event in the last ~2 s"; they are not events.

---

## Available effects

These are defined in `src/effects/available.py`, all on MIDI channel 0. In config files, reference
`NAME` (a list) for `effect=` and `NAME[0]` for envelopes.

| Constant | CC | Constant | CC | Constant | CC |
|---|---|---|---|---|---|
| `HUE_CYCLE_AMOUNT` | 1 | `SOLARIZE` | 11 | `TRANSFORM_3D_ROTATION_X/Y/Z` | 19 ⚠️ |
| `MELT` | 4 | `BLEACH` | 12 | `LUMA_MESH` | 20 |
| `WOBBLE` | 5 | `GLOW` | 13 | `BULGE` | 21 |
| `SHAKE` | 6 | `GRAIN` | 15 | `SLICES` | 22 |
| `HARD_GLITCH` | 8 | `POSTERIZE` | 16 | `JITTER` | 23 |
| `HUE_CYCLE_HUE` | 26 (key hue) | `HALF_TONE` | 17 | `RGB_SHIFT` | 25 |
| | | `LINO_CUT` | 18 | | |

⚠️ The three 3D rotations currently share CC 19, so give them distinct CCs before using more than one.
To add an effect, add a `NAME = [MoshProEffect(effect_name=..., channel=..., midi_code=...)]` constant. It
then appears in both GUIs and gets reset to 0 at start-up.

---

## How it works

1. **Receive.** `WebSocketReceiver` (`src/audio/`) reads the socket continuously and processes only the
   newest snapshot; superseded ones are skipped. Latency stays bounded even when processing is slower
   than the push rate, and the analysis API is never held back.
2. **Detect events.** `main.AudioToMIDIApp` compares `fast.onset_count` / `beat_count` with the previous
   frame and triggers the matching envelopes. A counter that goes backwards (analysis restarted) resyncs
   without firing.
3. **Map.** `AudioAnalysisStateMachine` (`src/audio/`) evaluates each tier's mappings with `MIDIMapper`
   (`src/effects/`) when that tier has new data, and sends the key hue on key changes.
4. **Envelopes.** `MIDIEffectStateManager` (`src/effects/state.py`) renders playing envelopes in a
   background task at ~250 Hz on wall-clock time. The task sleeps while nothing plays.
5. **MIDI out.** `MIDIGenerator` (`src/midi/`) glides each CC linearly to its new value. The first step
   is written immediately, and a glide lasts the shortest of: 2 ms per MIDI unit of change, 80 ms, and the
   time since that CC's previous update. One background task renders all glides every 2 ms; a new value
   takes over from the current position. Values the port already holds are not re-sent. Envelopes bypass
   glides, since they are already shaped.
6. **Connection.** If the API stops after a successful connection, the app reconnects on its own with a
   1 s → 10 s backoff. Before the first connection, it asks after 3 failed attempts whether to keep retrying.

A summary line is logged every 10 s with frames processed and skipped, tier evaluations, and MIDI
messages sent. On exit, the app settles envelopes, sends All Notes Off and closes the port.

---

## Latency

From sound to MoshPro, the delay adds up from these stages:

| Stage | Typical delay | How to reduce it |
|---|---|---|
| Audio capture + analysis | 5–25 ms (`fast.audio_age_s`) | Analysis app latency profile |
| API push interval | 17 ms (`balanced`, 60 Hz) → 2 ms (480 Hz) | `MOSHPRO_LATENCY_PROFILE=low` / `ultra` in the analysis app |
| Feature tier | `fast`/`medium`: every hop. `slow`: every 25–250 ms, averaged over ~2 s | Use `fast.*`/`medium.*` features for anything that should hit on time |
| This app, frame → first MIDI message | < 1 ms | — |
| CC glide to the new value | ≤ 80 ms, less for small changes or frequent updates | `MIDI_GLIDE_MS` (0 = instant) |
| Envelope peak | `duration_ms` / 2 after the onset or beat | Shorter `duration_ms` |

The feature tier usually matters most. `configA` uses `slow.*` features, which are smoothed
over a ~2 s window: good for slow drifts, but they will always lag behind the beat.

## Tools

| Command | What it does |
|---|---|
| `python effects_config_gui_launcher.py` | **Effects Config GUI**: pick or create a config, add or remove mappings (Mappings tab) and envelopes (Envelopes tab), and export a MoshPro preset (Export tab). The preset is a `.pmpreset` written to `%APPDATA%\Mosh-Pro\Presets\Special Configs\`, with each effect's MIDI modulator bound to the port. The GUI edits the tier files in place and refuses to write invalid Python. |
| `python gui_helper.py` | **MIDI Helper GUI**: pick an effect and send a CC or note by hand. Useful for MIDI-learn in MoshPro and for checking the port. |
| `python example_midi_smoothing.py` | Demo of CC glides with different glide settings |
| `ensure_loop_midi_setup.bat --dry-run` | Checks the loopMIDI setup without starting anything |

### Optional: random progressive effects

`src/config/random_effects.py` can fade bleach, solarize and half tone in and out over 8, 16 or 32 beats,
starting at random bar boundaries (`visual_effects_configs/progressive.py` sets the probability per bar).
It is **not enabled** by `main.py`. To use it, pass a manager to the state machine:

```python
from src.config import RandomProgressiveEffectManager
from visual_effects_configs.progressive import BEATS_PER_BAR, PROGRESSIVE_EFFECTS, RANDOM_EFFECTS_TRIGGER_FREQUENCY

manager = RandomProgressiveEffectManager(PROGRESSIVE_EFFECTS, RANDOM_EFFECTS_TRIGGER_FREQUENCY, BEATS_PER_BAR)
# AudioAnalysisStateMachine(..., random_effect_manager=manager)
```

---

## Project layout

```
main.py                         entry point (AudioToMIDIApp)
src/app/                        start-up: .env, logging, loopMIDI, 1 ms Windows timer
src/audio/                      WebSocketReceiver, AudioAnalysisStateMachine, TonalityMapper
src/effects/                    available effects, MIDIMapper, envelope state manager
src/midi/                       MIDIGenerator (glides, dedupe), port lookup
src/config/                     ConfigLoader, MoshPro preset exporter, random progressive effects
src/gui/                        Tk GUIs and their config-file editing helpers
src/types/                      dataclasses: frames, mappings, envelopes, MIDI events
visual_effects_configs/         effects configs (configA) + progressive.py
tonality_configs/               key → colour palettes
tests/                          pytest suite
```

## Troubleshooting

- **`Failed to connect to ws://127.0.0.1:8768/ws`**: the analysis app isn't running, or it uses another
  host/port. Check `http://127.0.0.1:8768/health` in a browser.
- **Nothing seems to happen**: the console logs "Receiving analysis frames" on the first frame, then
  stats every 10 s. To see every CC sent, use the *Python: Run (log every MIDI message)* launch config
  (`LOGLEVEL=DEBUG`).
- **MoshPro doesn't react**: check that MoshPro's MIDI input is `Audio Analysis To Moshpro`. loopMIDI may
  show it as `… 3`, which is the same port. Then send a CC by hand with `python gui_helper.py`.
- **loopMIDI shows traffic but MoshPro doesn't move**: MoshPro opens its MIDI inputs only when a preset is
  loaded or a MIDI-learn ends. It doesn't reopen them if the port disappears and comes back, for example
  when loopMIDI restarts. **Reload the preset** in MoshPro, or restart MoshPro. A modulator also reacts
  only when its device is exactly `Audio Analysis To Moshpro` and its CC matches; the MIDI channel is
  ignored.
- **An effect barely moves**: its audio range is too wide for your music (see *Calibrating*).
- **Effects jitter**: lower `randomness`, or raise `MIDI_GLIDE_MS` / `MIDI_GLIDE_MS_PER_UNIT`.
- **Effects feel late**: see *Latency* below.
- **A config fails to load**: check the log for the tier file named in the error. The other tiers still load.

## Development

```powershell
python -m pytest
```

The tests cover the MIDI glides, envelope timing, tier processing, the WebSocket receiver against a local
server, and the GUI's config-file editing.
