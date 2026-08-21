"""
Tonality configuration 1 - Custom colors and shapes based on Wheel of Fifths.

Each tonality is assigned:
- name: Key name
- color: RGB tuple (0-255, 0-255, 0-255)
- shape: Visual shape (circle, triangle, square, pentagon, hexagon, star, diamond, octagon)
- wheel_position: Position on circle of fifths (0-11)

The wheel follows this pattern clockwise from C (0):
C (0) -> G (1) -> D (2) -> A (3) -> E (4) -> B (5) -> 
F# (6) -> C# (7) -> G# (8) -> D# (9) -> A# (10) -> F (11)

Continuously interpolate between adjacent tonalities for smooth transitions.
"""

TONALITIES = {
    # Major keys with warm to cool color spectrum
    "C": {
        "name": "C",
        "color": (255, 0, 0),  # Red
        "shape": "circle",
        "wheel_position": 0,
    },
    "G": {
        "name": "G",
        "color": (255, 128, 0),  # Orange
        "shape": "pentagon",
        "wheel_position": 1,
    },
    "D": {
        "name": "D",
        "color": (255, 255, 0),  # Yellow
        "shape": "square",
        "wheel_position": 2,
    },
    "A": {
        "name": "A",
        "color": (0, 255, 0),  # Green
        "shape": "triangle",
        "wheel_position": 3,
    },
    "E": {
        "name": "E",
        "color": (0, 255, 255),  # Cyan
        "shape": "hexagon",
        "wheel_position": 4,
    },
    "B": {
        "name": "B",
        "color": (0, 0, 255),  # Blue
        "shape": "star",
        "wheel_position": 5,
    },
    "F#": {
        "name": "F#",
        "color": (127, 0, 255),  # Violet
        "shape": "diamond",
        "wheel_position": 6,
    },
    "C#": {
        "name": "C#",
        "color": (255, 0, 255),  # Magenta
        "shape": "octagon",
        "wheel_position": 7,
    },
    "G#": {
        "name": "G#",
        "color": (200, 0, 128),  # Dark Magenta
        "shape": "circle",
        "wheel_position": 8,
    },
    "D#": {
        "name": "D#",
        "color": (200, 100, 0),  # Dark Orange
        "shape": "pentagon",
        "wheel_position": 9,
    },
    "A#": {
        "name": "A#",
        "color": (200, 200, 0),  # Dark Yellow
        "shape": "square",
        "wheel_position": 10,
    },
    "F": {
        "name": "F",
        "color": (100, 0, 200),  # Indigo
        "shape": "triangle",
        "wheel_position": 11,
    },
    # Minor keys - same positions, slightly desaturated
    "Cm": {
        "name": "Cm",
        "color": (200, 80, 80),  # Desaturated Red
        "shape": "circle",
        "wheel_position": 0,
    },
    "Gm": {
        "name": "Gm",
        "color": (200, 130, 80),  # Desaturated Orange
        "shape": "pentagon",
        "wheel_position": 1,
    },
    "Dm": {
        "name": "Dm",
        "color": (200, 200, 80),  # Desaturated Yellow
        "shape": "square",
        "wheel_position": 2,
    },
    "Am": {
        "name": "Am",
        "color": (80, 200, 80),  # Desaturated Green
        "shape": "triangle",
        "wheel_position": 3,
    },
    "Em": {
        "name": "Em",
        "color": (80, 200, 200),  # Desaturated Cyan
        "shape": "hexagon",
        "wheel_position": 4,
    },
    "Bm": {
        "name": "Bm",
        "color": (80, 80, 200),  # Desaturated Blue
        "shape": "star",
        "wheel_position": 5,
    },
    "F#m": {
        "name": "F#m",
        "color": (150, 80, 200),  # Desaturated Violet
        "shape": "diamond",
        "wheel_position": 6,
    },
    "C#m": {
        "name": "C#m",
        "color": (200, 80, 200),  # Desaturated Magenta
        "shape": "octagon",
        "wheel_position": 7,
    },
    "G#m": {
        "name": "G#m",
        "color": (170, 80, 130),  # Desaturated Dark Magenta
        "shape": "circle",
        "wheel_position": 8,
    },
    "D#m": {
        "name": "D#m",
        "color": (170, 120, 80),  # Desaturated Dark Orange
        "shape": "pentagon",
        "wheel_position": 9,
    },
    "A#m": {
        "name": "A#m",
        "color": (170, 170, 80),  # Desaturated Dark Yellow
        "shape": "square",
        "wheel_position": 10,
    },
    "Fm": {
        "name": "Fm",
        "color": (120, 80, 170),  # Desaturated Indigo
        "shape": "triangle",
        "wheel_position": 11,
    },
}
