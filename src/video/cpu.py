"""CPU video renderer (numpy + OpenCV): same effects as the GPU shader, no GPU needed.

All displacements (zoom, bulge, shake, wobble, melt, slices, glitch) are folded
into one coordinate map and applied with a single cv2.remap; per-channel colour
effects are folded into lookup tables. Expect ~720p at 30 fps on a laptop CPU.
"""

import math

import cv2
import numpy as np

from .sources import generated_mode, load_image, render_generated


def _hash1(n: np.ndarray) -> np.ndarray:
    return np.modf(np.sin(n * 12.9898 + 78.233) * 43758.5453)[0] % 1.0


class CPURenderer:
    name = "cpu"

    def __init__(self, width: int, height: int, source: str):
        self.width, self.height = width, height
        self.mode = generated_mode(source)
        self.image = None if self.mode else load_image(source, width, height)
        self._gx = np.linspace(0.0, 1.0, width, dtype=np.float32)   # x of each column (0-1)
        self._gy = np.linspace(0.0, 1.0, height, dtype=np.float32)  # y of each row (0 = top)
        dx = (self._gx[None, :] - 0.5) * (width / height)
        dy = self._gy[:, None] - 0.5
        self._radius = np.sqrt(dx * dx + dy * dy).astype(np.float32)
        # Pixel offsets from the centre, and reusable remap buffers
        self._dx = np.broadcast_to(np.arange(width, dtype=np.float32)[None, :] - (width - 1) / 2.0, (height, width)).copy()
        self._dy = np.broadcast_to(np.arange(height, dtype=np.float32)[:, None] - (height - 1) / 2.0, (height, width)).copy()
        self._map_x = np.empty((height, width), np.float32)
        self._map_y = np.empty((height, width), np.float32)
        rng = np.random.default_rng(1)
        # Grain: uint8 noise centred on 128, same value on the 3 channels
        self._noise = [cv2.merge([n, n, n]) for n in (rng.integers(0, 256, (height, width), dtype=np.uint8) for _ in range(6))]
        self._frame = 0
        self.info = "numpy/OpenCV"

    # ------------------------------------------------------------------ source

    def _source(self, t: float, speed: float) -> np.ndarray:
        if self.image is not None:
            return self.image
        # Generate at quarter resolution (smooth patterns), then upscale
        w, h = max(16, self.width // 4), max(9, self.height // 4)
        rgb = render_generated(self.mode, w, h, t * (0.2 + speed * 3.0))
        small = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
        return cv2.resize(small, (self.width, self.height), interpolation=cv2.INTER_LINEAR)

    # ------------------------------------------------------------------ render

    def render(self, p: dict, t: float) -> bytes:
        self._frame += 1
        speed = p.get("video.speed", 0.3)
        motion = t * (0.3 + speed * 3.0)
        src = self._source(t, speed)
        w, h = self.width, self.height
        # --- coordinates: pixel maps for one cv2.remap (BORDER_WRAP wraps out-of-range) ---
        zoom = p.get("video.zoom", 0.0)
        bulge = p.get("video.bulge", 0.0)
        shake = p.get("video.shake", 0.0)
        wobble = p.get("video.wobble", 0.0)
        melt = p.get("video.melt", 0.0)
        slices = p.get("video.slices", 0.0)
        glitch = p.get("video.glitch", 0.0)
        displaced = max(zoom, bulge, shake, wobble, melt, slices, glitch) > 0.001
        if displaced:
            map_x, map_y = self._map_x, self._map_y
            scale = 1.0 / (1.0 + zoom * 0.5) if zoom > 0.001 else 1.0
            if bulge > 0.001:
                factor = 1.0 - bulge * 0.6 * np.clip(1.0 - self._radius * 1.6, 0.0, 1.0)
                factor *= scale
                np.multiply(self._dx, factor, out=map_x)
                np.multiply(self._dy, factor, out=map_y)
            else:
                np.multiply(self._dx, scale, out=map_x)
                np.multiply(self._dy, scale, out=map_y)
            # Offsets in pixels: per column (cols), per row (rows), constant (cx, cy)
            cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
            rows_x = np.zeros(h, np.float32)
            cols_y = np.zeros(w, np.float32)
            if shake > 0.001:
                step = math.floor(t * 30.0)
                cx += (float(_hash1(np.float32(step))) - 0.5) * shake * 0.06 * w
                cy += (float(_hash1(np.float32(step + 7.0))) - 0.5) * shake * 0.06 * h
            if wobble > 0.001:
                rows_x += np.sin(self._gy * 12.0 + motion * 8.0) * wobble * 0.03 * w
                cols_y += np.cos(self._gx * 10.0 + motion * 6.0) * wobble * 0.03 * h
            if melt > 0.001:
                drip = 0.5 + 0.5 * np.sin(self._gx * 25.0 + motion * 2.0) * np.sin(self._gx * 7.0 - motion)
                cols_y -= drip * melt * 0.2 * h
            if slices > 0.001:
                band = np.floor(self._gy * 24.0)
                tick = math.floor(t * 12.0)
                active = _hash1(band * 1.7 + tick) > 0.5
                rows_x += (_hash1(band + tick) - 0.5) * slices * 0.3 * active * w
            map_x += rows_x[:, None]
            map_x += np.float32(cx)
            map_y += cols_y[None, :]
            map_y += np.float32(cy)
            if glitch > 0.001:
                # Decide per 16x9 block, then upscale (nearest) to full resolution
                tick = math.floor(t * 20.0)
                bx = np.arange(16, dtype=np.float32)[None, :]
                by = np.arange(9, dtype=np.float32)[:, None]
                seed = bx * 1.31 + by * 7.77 + tick
                hit = (_hash1(seed) < glitch * 0.35).astype(np.float32)
                gx = (hit * (_hash1(seed + 3.1) - 0.5) * 0.1 * glitch * w).astype(np.float32)
                gy = (hit * (_hash1(seed + 5.7) - 0.5) * 0.1 * glitch * h).astype(np.float32)
                map_x += cv2.resize(gx, (w, h), interpolation=cv2.INTER_NEAREST)
                map_y += cv2.resize(gy, (w, h), interpolation=cv2.INTER_NEAREST)
            img = cv2.remap(src, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        else:
            img = src.copy()

        rgb_shift = p.get("video.rgb_shift", 0.0)
        if rgb_shift > 0.001:
            shift = int(round(rgb_shift * 0.02 * w))
            if shift:
                img[..., 0] = np.roll(img[..., 0], -shift, axis=1)
                img[..., 2] = np.roll(img[..., 2], shift, axis=1)

        # --- colour --------------------------------------------------------------------------
        hue_amount = p.get("video.hue_amount", 0.0)
        saturation = p.get("video.saturation", 0.5)
        if hue_amount > 0.001 or abs(saturation - 0.5) > 0.005:
            hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV_FULL)
            if hue_amount > 0.001:
                rotation = int(round(hue_amount * (p.get("key.hue", 0.0) + p.get("video.hue", 0.0)) * 256)) % 256
                hsv[..., 0] = (hsv[..., 0].astype(np.uint16) + rotation).astype(np.uint8)  # Wraps around
            if abs(saturation - 0.5) > 0.005:
                hsv[..., 1] = cv2.convertScaleAbs(hsv[..., 1], alpha=saturation * 2.0)
            img = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB_FULL)

        bleach = p.get("video.bleach", 0.0)
        if bleach > 0.001:
            grey = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
            washed = cv2.convertScaleAbs(grey, alpha=1.2, beta=38)
            img = cv2.addWeighted(img, 1.0 - bleach, cv2.merge([washed, washed, washed]), bleach, 0)

        glow = p.get("video.glow", 0.0)
        if glow > 0.001:
            small = cv2.resize(img, (max(1, w // 8), max(1, h // 8)), interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (0, 0), 2.0)
            bright = cv2.subtract(small, np.full_like(small, 153))  # Bright pass (> 0.6)
            img = cv2.addWeighted(img, 1.0, cv2.resize(bright, (w, h)), glow * 2.5, 0)

        posterize = p.get("video.posterize", 0.0)
        solarize = p.get("video.solarize", 0.0)
        if posterize > 0.001 or solarize > 0.001:
            c = np.arange(256, dtype=np.float32) / 255.0
            if posterize > 0.001:
                levels = 256.0 + (3.0 - 256.0) * posterize
                c = np.floor(c * levels) / (levels - 1.0)
            if solarize > 0.001:
                threshold = 1.0 - 0.8 * solarize
                c = np.where(c > threshold, 1.0 - c, c)
            img = cv2.LUT(img, (np.clip(c, 0, 1) * 255.0 + 0.5).astype(np.uint8))

        grain = p.get("video.grain", 0.0)
        if grain > 0.001:
            amount = grain * 0.35
            noise = self._noise[self._frame % len(self._noise)]
            img = cv2.addWeighted(img, 1.0, noise, amount, -128.0 * amount)  # Saturating

        flash = p.get("video.flash", 0.0)
        brightness = p.get("video.brightness", 1.0)
        if flash > 0.001 or abs(brightness - 1.0) > 0.005:
            c = np.arange(256, dtype=np.float32)
            c = (c * (1.0 - flash) + 255.0 * flash) * brightness
            img = cv2.LUT(img, np.clip(c + 0.5, 0, 255).astype(np.uint8))

        return np.ascontiguousarray(img).tobytes()

    def close(self):
        pass
