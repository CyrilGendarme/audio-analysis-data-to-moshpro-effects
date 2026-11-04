"""Turns light controls from the bus into one frame of LED strip colours."""

import colorsys
import math
from typing import Dict

import numpy as np

from ..outputs.targets import LIGHT_CONTROLS

CONTROL_NAMES = [f"lights.{name}" for name in LIGHT_CONTROLS] + ["key.hue"]


class LightRenderer:
    """Renders ``pixel_count`` RGB pixels from the light controls.

    - colour: ``lights.hue`` (+ the detected key's hue when ``follow_key``) and ``lights.saturation``
    - ``lights.fill``: lit fraction, growing from the centre (or from the start when not mirrored)
    - ``lights.chase``: a moving wave of brightness; the value sets its speed
    - ``lights.sparkle``: random white pixels
    - ``lights.strobe``: blends the whole strip towards white
    - ``lights.intensity``: master brightness, with gamma correction so it fades evenly on LEDs
    """

    def __init__(self, pixel_count: int, mirror: bool = True, follow_key: bool = True, gamma: float = 2.2, seed=None):
        self.pixel_count = max(1, pixel_count)
        self.mirror = mirror
        self.follow_key = follow_key
        self.gamma = gamma
        self._rng = np.random.default_rng(seed)
        self._chase_phase = 0.0
        self._last_t = None
        index = np.arange(self.pixel_count, dtype=np.float32)
        if mirror:
            centre = (self.pixel_count - 1) / 2.0
            self._fill_pos = np.abs(index - centre) / max(centre, 1.0)  # 0 at centre, 1 at the ends
        else:
            self._fill_pos = index / max(self.pixel_count - 1, 1)
        self._chase_pos = index / self.pixel_count

    def render(self, controls: Dict[str, float], t: float) -> np.ndarray:
        """(pixel_count, 3) uint8 frame for the controls at time ``t`` (seconds)."""
        dt = 0.0 if self._last_t is None else max(0.0, t - self._last_t)
        self._last_t = t

        hue = controls.get("lights.hue", 0.0)
        if self.follow_key:
            hue += controls.get("key.hue", 0.0)
        r, g, b = colorsys.hsv_to_rgb(hue % 1.0, controls.get("lights.saturation", 1.0), 1.0)
        base = np.array([r, g, b], dtype=np.float32)

        # Brightness per pixel
        fill = controls.get("lights.fill", 1.0)
        soft = 1.5 / self.pixel_count  # Anti-aliased edge of the fill
        # The edge runs from 0 to 1 + soft, so fill = 1 lights every pixel fully and fill = 0 none
        level = np.clip((fill * (1.0 + soft) - self._fill_pos) / soft, 0.0, 1.0)

        chase = controls.get("lights.chase", 0.0)
        if chase > 0.001:
            self._chase_phase = (self._chase_phase + dt * chase * 2.0) % 1.0  # Up to 2 strip lengths / s
            wave = 0.5 + 0.5 * np.cos(2 * math.pi * (self._chase_pos * 3.0 - self._chase_phase * 3.0))
            level = level * (1.0 - chase + chase * wave)

        pixels = level[:, None] * base[None, :]

        sparkle = controls.get("lights.sparkle", 0.0)
        if sparkle > 0.001:
            mask = self._rng.random(self.pixel_count) < sparkle * 0.15
            pixels[mask] = 1.0

        strobe = controls.get("lights.strobe", 0.0)
        if strobe > 0.001:
            pixels = pixels * (1.0 - strobe) + strobe

        # LEDs are linear (PWM): gamma makes perceived brightness follow the control evenly
        pixels = np.clip(pixels * controls.get("lights.intensity", 1.0), 0.0, 1.0) ** self.gamma
        return (pixels * 255.0 + 0.5).astype(np.uint8)
