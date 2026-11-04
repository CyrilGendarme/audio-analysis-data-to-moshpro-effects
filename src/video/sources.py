"""Base image of the video layer: a picture file, or a pattern generated live."""

from pathlib import Path
from typing import Optional

import cv2
import numpy as np

GENERATED = ("plasma", "gradient")
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_image(path: str, width: int, height: int) -> np.ndarray:
    """Read an image (any OpenCV format, non-ASCII paths OK) as RGB, cover-fit to width x height."""
    file = Path(path)
    if not file.is_absolute():
        file = PROJECT_ROOT / file
    data = np.fromfile(str(file), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise FileNotFoundError(f"Cannot read image: {file}")
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    h, w = image.shape[:2]
    scale = max(width / w, height / h)  # Cover: fill the frame, crop the overflow
    resized = cv2.resize(image, (max(width, round(w * scale)), max(height, round(h * scale))), interpolation=cv2.INTER_AREA)
    y = (resized.shape[0] - height) // 2
    x = (resized.shape[1] - width) // 2
    return np.ascontiguousarray(resized[y:y + height, x:x + width])


def generated_mode(source: str) -> Optional[int]:
    """Shader/CPU mode number of a generated source name, or None for an image path."""
    name = source.strip().lower()
    return GENERATED.index(name) + 1 if name in GENERATED else None


def render_generated(mode: int, width: int, height: int, t: float) -> np.ndarray:
    """CPU version of the generated patterns (same formulas as the shader), float32 RGB 0-1."""
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    aspect = width / height
    if mode == 1:  # Plasma
        px, py = x * aspect, y
        v = np.sin(px * 6.0 + t)
        v = v + np.sin(6.0 * (px * np.sin(t * 0.5) + py * np.cos(t * 0.33)) + t)
        cx = px + 0.5 * np.sin(t * 0.2) - aspect / 2
        cy = py + 0.5 * np.cos(t * 0.3) - 0.5
        v = v + np.sin(np.sqrt(40.0 * (cx * cx + cy * cy) + 1.0) + t)
        phase = (v * 0.15)[..., None] + np.array([0.0, 0.33, 0.67], dtype=np.float32)
        return 0.5 + 0.5 * np.cos(2 * np.pi * phase)
    # Gradient: slowly rotating colour wheel
    angle = np.arctan2(y - 0.5, (x - 0.5) * aspect) / (2 * np.pi) + t * 0.05
    phase = angle[..., None] + np.array([0.0, 0.33, 0.67], dtype=np.float32)
    rgb = 0.5 + 0.5 * np.cos(2 * np.pi * phase)
    return np.broadcast_to(rgb, (height, width, 3)).astype(np.float32)
