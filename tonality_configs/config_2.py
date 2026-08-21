"""
Tonality configuration 2 - Monochromatic with saturation variation.

This alternative configuration uses a single hue but varies saturation
based on the circle of fifths position for a more cohesive visual theme.
"""

def _hsl_to_rgb(hue, saturation, lightness):
    """Simple HSL to RGB conversion (hue in degrees, saturation/lightness 0-1)."""
    import colorsys
    h = hue / 360.0
    s = saturation
    l = lightness
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return tuple(int(c * 255) for c in (r, g, b))


# Base hue in blue (240 degrees)
base_hue = 240

TONALITIES = {
    # Major keys - high saturation
    "C": {
        "name": "C",
        "color": _hsl_to_rgb(base_hue, 1.0, 0.5),  # Full saturation
        "shape": "circle",
        "wheel_position": 0,
    },
    "G": {
        "name": "G",
        "color": _hsl_to_rgb(base_hue, 0.95, 0.5),
        "shape": "pentagon",
        "wheel_position": 1,
    },
    "D": {
        "name": "D",
        "color": _hsl_to_rgb(base_hue, 0.9, 0.5),
        "shape": "square",
        "wheel_position": 2,
    },
    "A": {
        "name": "A",
        "color": _hsl_to_rgb(base_hue, 0.85, 0.5),
        "shape": "triangle",
        "wheel_position": 3,
    },
    "E": {
        "name": "E",
        "color": _hsl_to_rgb(base_hue, 0.8, 0.5),
        "shape": "hexagon",
        "wheel_position": 4,
    },
    "B": {
        "name": "B",
        "color": _hsl_to_rgb(base_hue, 0.75, 0.5),
        "shape": "star",
        "wheel_position": 5,
    },
    "F#": {
        "name": "F#",
        "color": _hsl_to_rgb(base_hue, 0.7, 0.5),
        "shape": "diamond",
        "wheel_position": 6,
    },
    "C#": {
        "name": "C#",
        "color": _hsl_to_rgb(base_hue, 0.75, 0.5),
        "shape": "octagon",
        "wheel_position": 7,
    },
    "G#": {
        "name": "G#",
        "color": _hsl_to_rgb(base_hue, 0.8, 0.5),
        "shape": "circle",
        "wheel_position": 8,
    },
    "D#": {
        "name": "D#",
        "color": _hsl_to_rgb(base_hue, 0.85, 0.5),
        "shape": "pentagon",
        "wheel_position": 9,
    },
    "A#": {
        "name": "A#",
        "color": _hsl_to_rgb(base_hue, 0.9, 0.5),
        "shape": "square",
        "wheel_position": 10,
    },
    "F": {
        "name": "F",
        "color": _hsl_to_rgb(base_hue, 0.95, 0.5),
        "shape": "triangle",
        "wheel_position": 11,
    },
    # Minor keys - lower saturation/brightness
    "Cm": {
        "name": "Cm",
        "color": _hsl_to_rgb(base_hue, 0.8, 0.4),
        "shape": "circle",
        "wheel_position": 0,
    },
    "Gm": {
        "name": "Gm",
        "color": _hsl_to_rgb(base_hue, 0.75, 0.4),
        "shape": "pentagon",
        "wheel_position": 1,
    },
    "Dm": {
        "name": "Dm",
        "color": _hsl_to_rgb(base_hue, 0.7, 0.4),
        "shape": "square",
        "wheel_position": 2,
    },
    "Am": {
        "name": "Am",
        "color": _hsl_to_rgb(base_hue, 0.65, 0.4),
        "shape": "triangle",
        "wheel_position": 3,
    },
    "Em": {
        "name": "Em",
        "color": _hsl_to_rgb(base_hue, 0.6, 0.4),
        "shape": "hexagon",
        "wheel_position": 4,
    },
    "Bm": {
        "name": "Bm",
        "color": _hsl_to_rgb(base_hue, 0.55, 0.4),
        "shape": "star",
        "wheel_position": 5,
    },
    "F#m": {
        "name": "F#m",
        "color": _hsl_to_rgb(base_hue, 0.5, 0.4),
        "shape": "diamond",
        "wheel_position": 6,
    },
    "C#m": {
        "name": "C#m",
        "color": _hsl_to_rgb(base_hue, 0.55, 0.4),
        "shape": "octagon",
        "wheel_position": 7,
    },
    "G#m": {
        "name": "G#m",
        "color": _hsl_to_rgb(base_hue, 0.6, 0.4),
        "shape": "circle",
        "wheel_position": 8,
    },
    "D#m": {
        "name": "D#m",
        "color": _hsl_to_rgb(base_hue, 0.65, 0.4),
        "shape": "pentagon",
        "wheel_position": 9,
    },
    "A#m": {
        "name": "A#m",
        "color": _hsl_to_rgb(base_hue, 0.7, 0.4),
        "shape": "square",
        "wheel_position": 10,
    },
    "Fm": {
        "name": "Fm",
        "color": _hsl_to_rgb(base_hue, 0.75, 0.4),
        "shape": "triangle",
        "wheel_position": 11,
    },
}
