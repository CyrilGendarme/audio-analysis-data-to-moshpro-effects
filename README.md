# Audio Analysis → MoshPro Effects, Video & Lights

Turns live music into visuals. The app subscribes to the real-time audio analysis API of the
`moshpro-spout-obs-glue-script` analysis app and, following the mappings you configure, drives up to
three outputs at once from the same features (energy, spectral bands, onsets, beats, key…):

- **MoshPro**: MIDI Control Change messages through a virtual MIDI port.
- **Video**: its own animated video layer (an image or a generated pattern with MoshPro-like effects),
  rendered on the GPU or CPU and streamed with ffmpeg (SRT/UDP) to OBS, ffmpeg or any player, on this
  machine or across the network.
- **Lights**: a WS2812/NeoPixel LED strip on a Raspberry Pi, over the network.

```
                                                          ┌─ MIDI CC ──► loopMIDI ──► MoshPro
 audio ──► analysis app ──WebSocket /ws──► this app ──────┼─ H.264 / SRT ──► OBS, ffmpeg, ffplay
            (glue script)   60–480 Hz                     └─ DDP / UDP ──► Raspberry Pi ──► LED strip
```

---

## Quick start (Windows)

### Clone with the UI kit submodule

The GUIs (launcher, Effects Config GUI, MIDI Helper, connection error dialog) use PyQt6 and the shared
`qt_ui_kit` theme and widgets, which live in the `tkinter-ui-kit` submodule (`libs/tkinter-ui-kit`):

    git clone --recurse-submodules <this repo>
    # or, in an existing clone:
    git submodule update --init

Then install dependencies with `pip install -r requirements.txt` (installs PyQt6 and the kit with
`-e ./libs/tkinter-ui-kit[qt]`). The GUI entry points also find the kit in `libs/tkinter-ui-kit`
without the pip install (PyQt6 itself is still needed).

### Steps

1. **Install** Python 3.10+ and [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html)
   (default install path), then:
   ```powershell
   pip install -r requirements.txt
   ```
2. **Start the analysis app** (`moshpro-spout-obs-glue-script`) so its API listens on `127.0.0.1:8768`.
3. **Run** `python launcher.py` (a window to pick the scenario and start/stop, see below), or
   `python main.py` / the *Python: Normal Run* launch config to run with the `.env` settings.
   On start-up the app runs `ensure_loop_midi_setup.bat`, which launches loopMIDI if needed and registers
   the **`Audio Analysis To Moshpro`** port. It then sets every known effect CC to 0 and starts listening.
4. **In MoshPro**, select `Audio Analysis To Moshpro` as MIDI input and bind effect parameters to the CCs
   listed in [Available effects](#available-effects). The **Export** tab of the Effects Config GUI can generate
   a preset with these bindings already set (see [Tools](#tools)).

On macOS/Linux the loopMIDI step is skipped: create a virtual MIDI port with the same name (IAC Driver,
ALSA…) or set `MIDI_OUTPUT`.

**Video and lights are off by default.** Turn them on with `VIDEO_ENABLED=1` and/or `LIGHTS_HOST=<pi address>`
(see [Video output](#video-output) and [LED lights](#led-lights-raspberry-pi)). With `MIDI_ENABLED=0` the
app runs without MoshPro, for example on a Linux machine that only does video and lights.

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
| `MIDI_ENABLED` | `1` | `0` = don't send MIDI (and skip the loopMIDI setup) |
| `LOGLEVEL` | `INFO` | `DEBUG` logs every mapping and MIDI message |
| **Video** | | |
| `VIDEO_ENABLED` | `0` | `1` = render and stream the video layer |
| `VIDEO_SOURCE` | `plasma` | Image file (absolute, or relative to the project), or `plasma` / `gradient` (generated live) |
| `VIDEO_OUTPUT` | `srt://0.0.0.0:9000?mode=listener&latency=50000&pkt_size=1316` | Any ffmpeg output: `srt://…`, `udp://host:port?pkt_size=1316`, `rtmp://…`, a file (`.ts`, `.mp4`, `.mkv`), or `none` (screen only) |
| `VIDEO_DISPLAY` | empty (off) | Show the video on a screen: `window` (preview window) or a monitor number, `1` = main screen, `2`, `3`… = HDMI / USB-C / projector screens |
| `VIDEO_DISPLAY_FULLSCREEN` | `1` for a monitor, `0` for `window` | Start fullscreen |
| `VIDEO_RENDERER` | `auto` | `auto` (GPU when a hardware OpenGL 3.3 driver exists, else CPU), `gpu`, `cpu` |
| `VIDEO_SIZE` / `VIDEO_FPS` | GPU `1920x1080` / `60`, CPU `1280x720` / `30` | Output size and frame rate |
| `VIDEO_ENCODER` | `auto` | First that works: `h264_nvenc`, `h264_amf`, `h264_qsv`, `h264_videotoolbox`, `libx264` |
| `VIDEO_BITRATE` | from size × fps | e.g. `8M` |
| **Lights** | | |
| `LIGHTS_HOST` | empty (off) | IP or hostname of the Raspberry Pi (or a WLED controller) |
| `LIGHTS_PORT` | `4048` | DDP port of the agent |
| `LIGHTS_COUNT` | `60` | Number of LEDs on the strip |
| `LIGHTS_FPS` | `60` | Frames sent per second (unchanged frames are skipped) |
| `LIGHTS_MIRROR` | `1` | `fill` grows from the centre of the strip (`0`: from the start) |
| `LIGHTS_FOLLOW_KEY` | `1` | The strip's colour follows the detected key (`lights.hue` is added to it) |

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
- **Video and light targets.** `effect=` and envelopes also accept `VIDEO.*` and `LIGHTS.*` targets
  (`from src.outputs.targets import LIGHTS, VIDEO`), mixed freely with MoshPro effects. The mapped
  0–127 value becomes 0–1 for that control, with the same glides and envelope timing as MIDI:

  ```python
  EffectMapping(min_value=0.1, max_value=0.9, effect=[WOBBLE[0], VIDEO.WOBBLE, LIGHTS.FILL])
  EventEnvelope(event_type="beat", effect=LIGHTS.STROBE, midi_min=0, midi_max=90, duration_ms=100)
  ```

  Targets of a disabled output are simply ignored.

Run with `EFFECTS_CONFIG=myConfig python main.py`. The legacy `TRIGGERS = [EventTrigger(...)]` format is
still accepted when a file has no `MAPPINGS`.

**Shipped `configA`.** MoshPro mappings are in `slow.py`, with audio ranges calibrated on live values.
The video and light mappings use the responsive `fast`/`medium` features and beat/onset envelopes:

| Output | Effect | Driven by | Audio range → MIDI range |
|---|---|---|---|
| MoshPro | hue cycle amount (CC 1) | `slow.overall_amplitude` | 0.40–0.85 → 64–127 |
| MoshPro | wobble (CC 5) | `slow.average_energy` | 0.05–0.35 → 20–89 |
| MoshPro | posterize (CC 16) | `slow.spectral_density_mid` | 0–0.20 → 0–127 |
| MoshPro | grain (CC 15) | `slow.spectral_density_high` | 0–0.03 → 0–70, randomness 0.02 |
| Video | wobble / bulge | `medium.bass_energy` | 0.1–0.9 → 0–70 / 0.5–1 → 0–40 |
| Video | hue amount (towards the key colour) | `medium.mid_energy` | 0.1–0.9 → 20–127 |
| Video | grain / glow | `medium.high_energy` | 0.2–1 → 0–60 / 0.3–1 → 0–80 |
| Video | speed | `slow.overall_amplitude` | 0.40–0.85 → 20–100 |
| Video | flash | `fast.percussive_peak_strength` (kicks) | 0.3–1 → 0–35 |
| Video | zoom punch / RGB shift | beat / onset envelopes | 0 → 40 in 160 ms / 0 → 60 in 120 ms |
| Lights | fill (VU from the centre) | `medium.bass_energy` | 0.05–0.9 → 15–127 |
| Lights | sparkle | `medium.high_energy` | 0.4–1 → 0–90 |
| Lights | intensity | `slow.overall_amplitude` | 0.40–0.85 → 50–127 |
| Lights | strobe | beat envelope | 0 → 90 in 100 ms |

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

### Video and light controls

All values are 0–1; the default applies until a mapping or envelope sets the control.

| `VIDEO.*` | Default | Effect | | `LIGHTS.*` | Default | Effect |
|---|---|---|---|---|---|---|
| `BRIGHTNESS` | 1 | Overall brightness | | `INTENSITY` | 1 | Master brightness (gamma-corrected) |
| `HUE_AMOUNT` | 0 | Hue rotation towards key colour + `HUE` | | `HUE` | 0 | Colour, added to the key's hue |
| `HUE` | 0 | Extra hue rotation | | `SATURATION` | 1 | 0 = white, 1 = full colour |
| `SATURATION` | 0.5 | 0 grey, 0.5 unchanged, 1 boosted | | `FILL` | 1 | Lit fraction (VU meter) |
| `WOBBLE` / `MELT` | 0 | Wavy / dripping displacement | | `CHASE` | 0 | Moving wave, value = speed |
| `SHAKE` / `ZOOM` / `BULGE` | 0 | Camera shake / zoom in / fish-eye | | `SPARKLE` | 0 | Random white sparkles |
| `RGB_SHIFT` / `SLICES` / `GLITCH` | 0 | Channel split / shifted slices / blocks | | `STROBE` | 0 | Flash to white |
| `POSTERIZE` / `SOLARIZE` / `BLEACH` | 0 | Colour levels / inversion / washed out | | | | |
| `GLOW` / `GRAIN` / `FLASH` | 0 | Bloom / film grain / white flash | | | | |
| `SPEED` | 0.3 | Animation speed of the source and of wobble/melt | | | | |

---

## Video output

Set `VIDEO_ENABLED=1`. The video layer starts from `VIDEO_SOURCE`, which is an image file or a pattern
generated live (`plasma`, `gradient`), applies the `VIDEO.*` effects at every frame, and encodes H.264
with the fastest encoder that works on the machine. By default it streams over **SRT** on port 9000;
SRT is reliable on a LAN or VPN, and the viewer connects to the app.

**In OBS** (Windows or Linux): *Sources → + → Media Source*. Untick *Local File*, set *Input* to
`srt://<app machine IP>:9000` (`127.0.0.1` on the same machine) and *Input Format* to `mpegts`. Untick
*Restart playback when source becomes active*, and lower *Network Buffering* to 0–1 MB for low latency.

**With ffmpeg / ffplay:**

```bash
ffplay -fflags nobuffer -flags low_delay "srt://192.168.1.20:9000"       # watch
ffmpeg -i "srt://192.168.1.20:9000" -c copy recording.ts                 # record without re-encoding
```

One SRT viewer at a time: when it disconnects, the app waits for the next one. For several viewers,
stream to a multicast address or to each viewer's address instead
(`VIDEO_OUTPUT=udp://239.0.0.1:9000?pkt_size=1316`, read with `udp://@239.0.0.1:9000`), or push to an RTMP
server (`rtmp://…`). A file path records instead of streaming.

**On a screen (HDMI, USB-C, projector).** `VIDEO_DISPLAY=2` shows the video fullscreen on the second
monitor: whatever the laptop drives over HDMI, DisplayPort/USB-C or a USB display adapter. It is
scaled to the screen with the aspect ratio kept, above the taskbar, with no mouse cursor.
`VIDEO_DISPLAY=window` opens a preview window instead. In the launcher, *Show on screen* lists the
connected screens; press ↻ after plugging one in. The stream and the screen can run together or alone
(`VIDEO_OUTPUT=none`), and neither slows the other down. In the video window, **F** / **F11** or a
double-click toggles fullscreen and **Esc** returns to a window.

On Windows, set the projector to *Extend* (Win + P), not *Duplicate*: with *Duplicate* it shows the same
image as the laptop and doesn't appear as a separate display.

**Rendering.** `VIDEO_RENDERER=auto` uses the GPU (OpenGL 3.3 through `moderngl`, headless; EGL on
Linux servers) when a hardware driver is present, and falls back to the CPU (numpy/OpenCV) when there is
none or only a software driver. Both apply the same effects. Measured here (Radeon integrated GPU), with
nine effects on:

| Renderer | Size | Render time per frame |
|---|---|---|
| GPU | 1920×1080 | ~8 ms (60 fps) |
| CPU | 1280×720 | ~30 ms (30 fps) |

The encoder adds roughly 20–50 ms and SRT its `latency` setting (50 ms by default).

---

## LED lights (Raspberry Pi)

The PC renders the strip and sends it to the Pi with **DDP** over UDP (port 4048), an open LED protocol
also used by WLED, xLights and FPP. A small agent on the Pi (`pi_agent/led_agent.py`, standalone)
drives the strip. Setting `LIGHTS_HOST` to a WLED controller's IP drives it directly, with no agent.

**Wiring.** Connect the strip's DIN to **GPIO 18** (pin 12) through a 3.3 V → 5 V level shifter (or
a ~330 Ω resistor on short runs), and power the strip from its own 5 V supply. The supply's ground must
be connected to the Pi's ground. Never power the strip from the Pi's 5 V pin.

**On the Pi:**

```bash
sudo pip3 install rpi_ws281x --break-system-packages
sudo python3 led_agent.py --leds 120 --gpio 18 --order GRB --max-amps 4    # test run
# Start at boot:
sudo mkdir -p /opt/led-agent && sudo cp led_agent.py /opt/led-agent/
sudo cp led-agent.service /etc/systemd/system/   # edit its ExecStart arguments first
sudo systemctl enable --now led-agent
```

Agent options:
- **`--leds`, `--gpio`, `--order`:** the LED count, data pin and colour order (`GRB` for WS2812, `GRBW`
  for SK6812).
- **`--brightness`:** a global cap (0–1).
- **`--max-amps`:** scales frames down so the estimated current stays within your supply (~60 mA per
  LED at full white).
- **Blackout:** the strip goes dark after `--timeout` seconds without data, and when the agent stops.
- **`--simulate`:** runs on any machine without LEDs or root, and logs what it would display.

On the app side, set `LIGHTS_HOST=<pi IP>`, `LIGHTS_COUNT=<LEDs>`. The PC doesn't wait for the Pi: either
can start first.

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
| `python launcher.py` | **Launcher**: pick a scenario (MoshPro only, MoshPro + video, video + lights, everything, or custom), the effects config, the video source / renderer / destination and the Pi's address, then Start/Stop. It shows the live log, whether the analysis app is reachable, the address OBS should use, and a *Preview* button (ffplay). *Simulate the Pi on this PC* runs the LED agent locally without hardware. Choices are remembered in `.launcher.json`. Stop shuts the app down cleanly (MIDI reset, LED blackout). |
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
src/outputs/                    control bus + VIDEO / LIGHTS targets shared by the non-MIDI outputs
src/video/                      video layer: GPU (moderngl) and CPU renderers, ffmpeg streaming
src/lights/                     LED renderer + DDP sender
pi_agent/                       Raspberry Pi agent (DDP -> WS2812) and its systemd unit
src/app/                        start-up: .env, logging, loopMIDI, 1 ms Windows timer
src/audio/                      WebSocketReceiver, AudioAnalysisStateMachine, TonalityMapper
src/effects/                    available effects, MIDIMapper, envelope state manager
src/midi/                       MIDIGenerator (glides, dedupe), port lookup
src/config/                     ConfigLoader, MoshPro preset exporter, random progressive effects
src/gui/                        PyQt6 GUIs and their config-file editing helpers
libs/tkinter-ui-kit/            shared qt_ui_kit theme and widgets (git submodule, do not edit here)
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
- **Effects feel late**: see *Latency* above.
- **Windows asks whether ffmpeg may use the network**: the SRT stream listens on all interfaces. Allow
  *private networks* if OBS runs on another machine; viewers on the same PC work either way.
- **"the port is already used by another program"**: another program holds the video port. Choose
  another port in the launcher or `VIDEO_OUTPUT`. ffmpeg now always exits with the app, but one left over
  from an older version may have to be ended in Task Manager.
- **OBS shows nothing**: OBS must connect after the app has started, because the SRT stream is
  "listener" mode. Restart the Media Source if needed. Check with
  `ffplay srt://127.0.0.1:9000`, and open UDP port 9000 in the app machine's firewall for remote viewers.
- **Video renders on the CPU though there is a GPU**: the log line `Video: ... on CPU` gives the reason.
  Install the GPU driver (on Linux, Mesa/EGL), or force `VIDEO_RENDERER=gpu` to see the error.
- **LED strip stays dark**: run the agent in the foreground, where it logs "Receiving frames". Check that
  UDP 4048 isn't blocked between the machines, and that `LIGHTS_COUNT` and `--order` match the strip. Wrong
  colours usually mean the wrong `--order`.
- **A config fails to load**: check the log for the tier file named in the error. The other tiers still load.

## Development

```powershell
python -m pytest
```

The tests cover:
- the MIDI glides, envelope timing, tier processing, and the WebSocket receiver against a local server;
- the control bus, both video renderers, and an encoded stream checked with ffprobe;
- DDP and the LED renderer, plus the Pi agent in simulated mode;
- the GUI's config-file editing.

GPU tests are skipped on machines without a hardware OpenGL driver.
