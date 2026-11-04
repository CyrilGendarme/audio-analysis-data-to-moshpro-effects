"""Controllable parameters of the video and light outputs.

Use them in effects configs exactly like MoshPro effects::

    from src.outputs.targets import LIGHTS, VIDEO

    EffectMapping(min_value=0, max_value=1, effect=[WOBBLE[0], VIDEO.WOBBLE, LIGHTS.INTENSITY])
    EventEnvelope(event_type="beat", effect=VIDEO.ZOOM, midi_min=0, midi_max=60, duration_ms=150)

Every control is a value in 0-1 (a mapping's 0-127 MIDI range is divided by 127).
DEFAULTS holds the value a control has until something sets it.
"""

from types import SimpleNamespace
from typing import Dict

from ..types import ControlTarget

# name -> (default, description)
VIDEO_CONTROLS: Dict[str, tuple] = {
    "brightness": (1.0, "Overall brightness (0 = black)"),
    "hue_amount": (0.0, "Hue rotation amount, mixes towards the key colour or `hue`"),
    "hue": (0.0, "Hue rotation (0-1 = full circle); added to the detected key's hue"),
    "saturation": (0.5, "0 = greyscale, 0.5 = unchanged, 1 = boosted"),
    "wobble": (0.0, "Wavy displacement"),
    "melt": (0.0, "Downward dripping displacement"),
    "shake": (0.0, "Random frame offset"),
    "zoom": (0.0, "Zoom in (pulse it on beats)"),
    "bulge": (0.0, "Fish-eye bulge from the centre"),
    "rgb_shift": (0.0, "Red/blue channel separation"),
    "slices": (0.0, "Horizontal slices shifted sideways"),
    "glitch": (0.0, "Blocky digital glitch"),
    "posterize": (0.0, "Colour levels reduction"),
    "solarize": (0.0, "Inverts the bright parts"),
    "bleach": (0.0, "Washed-out, desaturated look"),
    "glow": (0.0, "Bloom on bright areas"),
    "grain": (0.0, "Film grain"),
    "flash": (0.0, "White flash"),
    "speed": (0.3, "Animation speed of the generated source and wobble/melt motion"),
}

LIGHT_CONTROLS: Dict[str, tuple] = {
    "intensity": (1.0, "Master brightness"),
    "hue": (0.0, "Colour (0-1 = full circle); added to the detected key's hue"),
    "saturation": (1.0, "0 = white, 1 = full colour"),
    "fill": (1.0, "Lit fraction of the strip, from the centre out (VU meter)"),
    "chase": (0.0, "Moving wave along the strip (0 = off, 1 = fast)"),
    "sparkle": (0.0, "Random white sparkles"),
    "strobe": (0.0, "White flash (pulse it on beats/onsets)"),
}

# Published by the app itself
SIGNAL_CONTROLS: Dict[str, tuple] = {
    "key.hue": (0.0, "Hue (0-1) of the detected key's colour (tonality config)"),
}

DEFAULTS: Dict[str, float] = {
    **{f"video.{k}": v[0] for k, v in VIDEO_CONTROLS.items()},
    **{f"lights.{k}": v[0] for k, v in LIGHT_CONTROLS.items()},
    **{k: v[0] for k, v in SIGNAL_CONTROLS.items()},
}

VIDEO = SimpleNamespace(**{k.upper(): ControlTarget(f"video.{k}") for k in VIDEO_CONTROLS})
LIGHTS = SimpleNamespace(**{k.upper(): ControlTarget(f"lights.{k}") for k in LIGHT_CONTROLS})
